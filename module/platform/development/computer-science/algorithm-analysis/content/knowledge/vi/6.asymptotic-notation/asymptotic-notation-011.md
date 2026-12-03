# Ý nghĩa của các biểu thức có O trong số mũ

Trong phân tích thuật toán, ta thường gặp những biểu thức như `2^{O(n)}`, `2^{O(log n)}` hoặc `2^{O(n log n)}`. Chúng có vẻ đặt ký hiệu tiệm cận vào vị trí của một số mũ, nhưng đây là cách viết tắt có ý nghĩa chính xác: ta đang mô tả tốc độ tăng của hàm mũ thông qua tốc độ tăng của chính số mũ.

Điểm cần phân biệt là `2^{O(n)}` và `O(2^n)` không có cùng ý nghĩa. Biểu thức thứ nhất giới hạn số mũ ở mức tuyến tính theo `n`; biểu thức thứ hai giới hạn toàn bộ hàm bởi một hằng số nhân với `2^n`. Phân biệt đúng hai cách viết này giúp đọc chính xác các cận thời gian của thuật toán vét cạn, thuật toán tổ hợp và các lớp độ phức tạp.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, ký hiệu tiệm cận dùng để mô tả chi phí theo kích thước đầu vào. Bài này giải thích cách đọc các biểu thức có `O`, `Ω`, `Θ` và `o` trong số mũ, cách chuyển đổi chúng bằng logarit, và cách nhận biết tăng trưởng đa thức, giả đa thức, dưới mũ và mũ.

## 1. Ý nghĩa của `2^{O(g(n))}`

Giả sử `f(n) ≥ 1` từ một ngưỡng đủ lớn trở đi, `g(n)` cũng dương từ một ngưỡng nào đó, và cơ số `a > 1` là hằng số. Cách viết:

\[
f(n) = a^{O(g(n))}
\]

là cách viết tắt để nói rằng số mũ của `f` có cận trên tiệm cận `O(g(n))`. Cụ thể, tồn tại hằng số `c > 0` và ngưỡng `n₀` sao cho:

\[
f(n) \le a^{c g(n)} \quad\text{với mọi } n \ge n_0.
\]

Tương đương, lấy logarit cơ số `a` ở hai vế:

\[
\log_a f(n) = O(g(n)).
\]

Ký hiệu `O(g(n))` ở số mũ không phải là một số cụ thể để thay vào phép tính. Nó biểu diễn một lớp các hàm có tốc độ tăng không vượt quá bậc `g(n)`, sai khác bởi hằng số và ngưỡng đủ lớn. Khi cần tránh nhầm lẫn, hãy chuyển biểu thức về dạng logarit để thấy rõ đại lượng đang được chặn.

Tương tự, với các hàm dương đủ lớn:

| Cách viết | Ý nghĩa qua logarit | Điều kiện trực quan |
|---|---|---|
| `f(n) = a^{O(g(n))}` | `log_a f(n) = O(g(n))` | Số mũ có cận trên theo `g(n)` |
| `f(n) = a^{Ω(g(n))}` | `log_a f(n) = Ω(g(n))` | Số mũ có cận dưới theo `g(n)` |
| `f(n) = a^{Θ(g(n))}` | `log_a f(n) = Θ(g(n))` | Số mũ có cận chặt theo `g(n)` |
| `f(n) = a^{o(g(n))}` | `log_a f(n) = o(g(n))` | Số mũ nhỏ hơn `g(n)` theo nghĩa tiệm cận |

Với ký hiệu `o`, điều kiện `h(n)=o(g(n))` nghĩa là `h(n)/g(n) → 0` khi `n → ∞`. Do đó, `a^{o(g(n))}` nói rằng logarit của hàm nhỏ hơn `g(n)` theo tỷ lệ tiến về 0.

## 2. Phân biệt `2^{O(n)}` với `O(2^n)`

Hai biểu thức này thường bị nhầm vì chúng chứa cùng ký hiệu và cùng cơ số 2, nhưng vị trí của `O` làm thay đổi ý nghĩa.

- `f(n) = 2^{O(n)}`: tồn tại `c > 0` sao cho `f(n) ≤ 2^{cn}` khi `n` đủ lớn. Cận được đặt lên **số mũ**.
- `f(n) = O(2^n)`: tồn tại `C > 0` sao cho `f(n) ≤ C·2^n` khi `n` đủ lớn. Cận được đặt lên **toàn bộ hàm**.

Ví dụ `3^n` thỏa:

\[
3^n = 2^{n\log_2 3} = 2^{O(n)}.
\]

Nhưng `3^n` không thuộc `O(2^n)`, bởi:

\[
\frac{3^n}{2^n} = \left(\frac32\right)^n
\]

tăng không bị chặn. Không tồn tại một hằng số `C` cố định để `3^n ≤ C·2^n` đúng với mọi `n` đủ lớn.

Ngược lại, `n^4` thuộc `O(2^n)` và cũng có thể viết `n^4 = 2^{O(log n)}`. Vì vậy, `O(2^n)` là một cận cụ thể cho hàm; `2^{O(n)}` là cách mô tả cận tăng trưởng của số mũ và thường rộng hơn nhiều.

## 3. Chuyển đổi giữa hàm mũ và hàm đa thức

Một ứng dụng quan trọng của logarit là nhận ra rằng hàm mũ có số mũ logarithm tương đương với hàm đa thức.

Với logarit cơ số 2:

\[
2^{c\log_2 n} = n^c.
\]

Do đó:

\[
\boxed{2^{O(\log n)} = n^{O(1)}.}
\]

`n^{O(1)}` có nghĩa là bị chặn bởi một đa thức `n^c` với một số mũ hằng số `c`. Đây là cách viết thường dùng để mô tả tăng trưởng đa thức. Cơ số logarit không ảnh hưởng đến kết luận này vì đổi cơ số chỉ nhân logarit với một hằng số.

Ví dụ:

\[
2^{O(\log n)} \text{ là cận trên đa thức},\qquad
2^{\Theta(\sqrt n)} \text{ lớn hơn mọi đa thức cố định nhưng dưới mũ } 2^{cn}.
\]

Ở vế thứ hai, với mọi hằng số `d > 0`, ta có `d log n = o(√n)`. Vì thế `2^{√n}` cuối cùng lớn hơn `n^d`; đồng thời `√n = o(n)`, nên nó nhỏ hơn `2^{cn}` về mặt tiệm cận với mọi `c > 0` cố định.

## 4. Các mức tăng trưởng thường gặp

Những biểu thức có `O` trong số mũ giúp mô tả các vùng tăng trưởng khác nhau:

| Dạng | Cách diễn giải | Nhận xét |
|---|---|---|
| `2^{O(log n)}` | `n^{O(1)}` | Cận trên đa thức |
| `2^{O(log² n)}` | `n^{O(log n)}` | Cận trên giả đa thức (quasi-polynomial) |
| `2^{o(n)}` | Số mũ là `o(n)` | Tăng trưởng dưới mũ theo `n` |
| `2^{O(n)}` | Số mũ là `O(n)` | Cận trên mũ |
| `2^{Θ(n)}` | Số mũ là `Θ(n)` | Tăng trưởng mũ chặt |
| `2^{Θ(n log n)}` | Số mũ là `Θ(n log n)` | Tăng trưởng cùng bậc với `n!` |

Một số lưu ý khi đọc bảng:

- `2^{O(n)}` chỉ là cận trên mũ. Nó vẫn bao gồm các hàm đa thức như `n^5`, vì `n^5 ≤ 2^{cn}` với một `c` thích hợp khi `n` đủ lớn.
- `2^{Θ(n)}` mạnh hơn: hàm vừa bị chặn trên vừa bị chặn dưới bởi các hàm mũ có số mũ tuyến tính.
- `2^{o(n)}` là dưới mũ, nhưng không nhất thiết là đa thức. Ví dụ `2^{√n}` tăng nhanh hơn mọi đa thức cố định nhưng vẫn là dưới mũ.
- `2^{O(log² n)}` là cận trên giả đa thức. Nếu số mũ thực sự có bậc `Θ(log² n)`, hàm tăng nhanh hơn mọi đa thức cố định nhưng chậm hơn `2^{cn}` với mọi `c > 0` cố định; chỉ riêng cận `O` không bảo đảm hàm phải tăng nhanh hơn đa thức.

## 5. Ví dụ đổi cơ số và chuẩn hóa số mũ

### 5.1. Cơ số hằng số có thể đổi sang cơ số 2

Với hằng số `a > 1`:

\[
a^{g(n)} = 2^{g(n)\log_2 a}.
\]

Vì `log₂ a` là hằng số, `a^{O(g(n))}` và `2^{O(g(n))}` mô tả cùng bậc tăng trưởng. Ví dụ:

\[
3^n = 2^{(\log_2 3)n} = 2^{Θ(n)}.
\]

Điều này cho phép so sánh các thuật toán có cơ số khác nhau bằng một cơ số chung.

### 5.2. Tổ hợp và hoán vị

Số tập con của tập có `n` phần tử là `2^n`, nên việc liệt kê tất cả tập con cần ít nhất `2^n` kết quả. Đây là tăng trưởng mũ `2^{Θ(n)}`.

Số hoán vị của `n` phần tử là `n!`. Theo công thức Stirling:

\[
n! = \sqrt{2\pi n}\left(\frac{n}{e}\right)^n(1+o(1)).
\]

Lấy logarit:

\[
\log_2(n!) = Θ(n\log n),
\]

nên:

\[
n! = 2^{Θ(n\log n)}.
\]

Do `n log n` tăng nhanh hơn `n`, số hoán vị tăng nhanh hơn `c^n` với mọi cơ số hằng `c > 1` khi `n` đủ lớn. Vì vậy, không nên gom `n!` vào cùng mức `2^{Θ(n)}`.

## 6. Đọc cận thời gian của thuật toán

Giả sử một thuật toán vét cạn thử mọi chuỗi nhị phân độ dài `n`. Có `2^n` chuỗi, và nếu mỗi lần kiểm tra tốn thời gian đa thức `n^k` với `k` là hằng số, tổng thời gian có cận:

\[
T(n) = O(2^n n^k).
\]

Vì `n^k = 2^{k\log_2 n}`, ta có:

\[
2^n n^k = 2^{n + k\log_2 n},\qquad T(n) = 2^{O(n)}.
\]

Ở đây, số mũ chính là `n + k log n`, thuộc `O(n)`. Phần đa thức `n^k` không làm thay đổi việc thuật toán có cận thời gian mũ theo `n`.

Ngược lại, nếu thuật toán thử mọi hoán vị và mỗi lần kiểm tra tốn thời gian đa thức, tổng thời gian có dạng `n!·n^{O(1)}`. Vì `n! = 2^{Θ(n log n)}`, chi phí tổng thể vẫn là `2^{Θ(n log n)}`. Đây là mức tăng nhanh hơn `2^{O(n)}`.

Khi phân tích một thuật toán, hãy xác định rõ:

1. Có bao nhiêu ứng viên hoặc trạng thái cần duyệt?
2. Chi phí xử lý mỗi ứng viên là bao nhiêu?
3. Tổng chi phí là tích của số ứng viên với chi phí mỗi ứng viên, hay có thêm các giai đoạn tiền xử lý?
4. Sau khi có biểu thức, lấy logarit để đọc bậc tăng trưởng của số mũ.

## 7. Những nhầm lẫn thường gặp

**Đọc `2^{O(n)}` thành `O(2^n)`.** Ký hiệu `O` ở hai vị trí khác nhau đang chặn hai đại lượng khác nhau. Ví dụ `3^n` thuộc `2^{O(n)}` nhưng không thuộc `O(2^n)`.

**Cho rằng `2^{O(n)}` luôn là tăng trưởng mũ chặt.** Đây chỉ là cận trên. Một hàm đa thức cũng thuộc `2^{O(n)}`. Muốn nói tăng trưởng mũ chặt theo `n`, dùng `2^{Θ(n)}`.

**Cho rằng mọi hàm dưới mũ đều là đa thức.** `2^{√n}` là dưới mũ nhưng lớn hơn mọi đa thức cố định khi `n` đủ lớn.

**Bỏ qua cơ số.** Có thể đổi giữa các cơ số hằng số lớn hơn 1 khi xét bậc tiệm cận, nhưng không thể tùy ý đổi sang cơ số phụ thuộc vào `n` mà không phân tích lại số mũ.

**Nhầm `n^{O(1)}` với `O(n)`.** `n^{O(1)}` là cận trên bởi một đa thức có bậc hằng số; nó có thể là `O(n)`, `O(n²)`, `O(n^{100})` hoặc một bậc đa thức khác.

**Bỏ mất chi phí bên ngoài số mũ.** Nếu thời gian là `n^k 2^{O(n)}`, cần kiểm tra cách viết lại số hạng đa thức vào số mũ. Với `k` cố định, `n^k = 2^{O(log n)}` nên tổng vẫn có cận `2^{O(n)}`; nếu `k` thay đổi theo đầu vào, cần phân tích lại.

## 8. Quy trình đọc và biến đổi biểu thức có O trong số mũ

Khi gặp biểu thức mới, có thể làm theo trình tự:

1. **Xác định cơ số:** kiểm tra cơ số có phải hằng số lớn hơn 1 hay không.
2. **Tách số mũ:** gọi phần nằm trong số mũ là `h(n)`.
3. **Đọc ký hiệu tiệm cận:** `O`, `Ω`, `Θ` hoặc `o` đang mô tả `h(n)` theo hàm nào?
4. **Lấy logarit:** chuyển `f(n) = a^{O(g(n))}` thành `log_a f(n) = O(g(n))` để kiểm tra ý nghĩa.
5. **Đổi về dạng quen thuộc:** dùng `2^{O(log n)} = n^{O(1)}`, `2^{O(log² n)} = n^{O(log n)}` hoặc Stirling cho giai thừa khi phù hợp.
6. **Phân biệt cận trên và cận chặt:** `2^{O(n)}` không tự động có nghĩa `2^{Θ(n)}`.
7. **So sánh với biểu thức có O bên ngoài:** xác định `O(2^n)` đang chặn toàn bộ hàm và không đồng nhất với `2^{O(n)}`.

Các biểu thức có `O` trong số mũ là một cách viết ngắn gọn để nói về tốc độ tăng của logarit hàm. Khi chuyển được chúng về bất đẳng thức hoặc logarit, ta có thể phân biệt rõ đa thức, giả đa thức, dưới mũ và mũ; đồng thời đọc chính xác chi phí của các thuật toán duyệt tập con, hoán vị và các không gian tìm kiếm tổ hợp.
