# Cận dưới tiệm cận với ký hiệu Ω

Trong module **Computer Science Mathematical Foundations**, phân tích tăng trưởng hàm giúp mô tả tài nguyên mà thuật toán cần khi kích thước đầu vào tăng. Ký hiệu **Ω (Big-Omega)** diễn đạt một cận dưới tiệm cận: từ một kích thước đủ lớn trở đi, hàm được xét không nhỏ hơn một bội số dương cố định của hàm mốc. Ký hiệu này giúp trả lời các câu hỏi như “thời gian chạy ít nhất tăng theo mức nào?” hoặc “một bài toán có thể buộc mọi thuật toán phải thực hiện ít nhất bao nhiêu thao tác trong mô hình đã chọn?”.

## 1. Ý nghĩa của cận dưới tiệm cận

Giả sử `f(n)` mô tả số phép toán, thời gian chạy hoặc dung lượng bộ nhớ theo kích thước đầu vào `n`. Ta muốn so sánh `f(n)` với một hàm mốc `g(n)` khi `n` lớn dần.

Viết:

```text
f(n) ∈ Ω(g(n))
```

có nghĩa là `f` có cận dưới tiệm cận theo `g`: tồn tại một hằng số dương sao cho từ một ngưỡng đủ lớn, `f(n)` luôn ít nhất bằng hằng số đó nhân với `g(n)`.

Điểm quan trọng:

- Chỉ xét hành vi khi `n` đủ lớn; các giá trị đầu nhỏ có thể không tuân theo bất đẳng thức.
- Hệ số nhân phải là một hằng số dương, không phụ thuộc vào `n`.
- `Ω(g(n))` mô tả một lớp hàm có mức tăng trưởng không thấp hơn `g(n)` theo nghĩa tiệm cận.
- Cận dưới không nhất thiết là cận chặt; hàm thực tế có thể tăng nhanh hơn nhiều.

Ví dụ, `5n² + 3n + 7 ∈ Ω(n²)` vì với mọi `n ≥ 1`, ta có `5n² + 3n + 7 ≥ 5n²`. Hàm này cũng thuộc `Ω(n)`, nhưng `n²` mô tả cận dưới mạnh hơn.

## 2. Định nghĩa hình thức

Cho `f` và `g` là các hàm thực xác định trên các số nguyên đủ lớn, thường là `n ∈ ℕ`. Giả sử `g(n) > 0` từ một ngưỡng trở đi. Ta định nghĩa:

```text
f(n) ∈ Ω(g(n))
```

nếu tồn tại các hằng số `c > 0` và `n₀ ≥ 0` sao cho:

```text
f(n) ≥ c · g(n), với mọi n ≥ n₀
```

Trong phân tích thuật toán, `f` thường là hàm không âm như số phép toán hoặc bộ nhớ, nên ta thường giả sử cả `f` và `g` không âm từ một ngưỡng đủ lớn.

Ba thành phần trong định nghĩa có vai trò riêng:

- `c > 0`: hệ số tỉ lệ cố định.
- `n₀`: ngưỡng bắt đầu mà từ đó bất đẳng thức phải đúng.
- `∀n ≥ n₀`: bất đẳng thức phải đúng với mọi kích thước đầu vào đủ lớn, không chỉ với một vài giá trị.

`c` và `n₀` có thể phụ thuộc vào hai hàm `f`, `g`, nhưng không được thay đổi theo từng `n`.

## 3. Cách chứng minh một hàm thuộc Ω

Để chứng minh `f(n) ∈ Ω(g(n))`, hãy tìm hai hằng số `c > 0`, `n₀` và chứng minh bất đẳng thức:

```text
f(n) ≥ c · g(n)  với mọi n ≥ n₀
```

Một cách làm thường dùng:

1. Viết rõ `f(n)` và `g(n)`.
2. Giữ lại các thành phần giúp tạo cận dưới; với hàm không âm, có thể bỏ các số hạng không âm để có bất đẳng thức đơn giản hơn.
3. Chọn một hằng số `c > 0` phù hợp.
4. Xác định ngưỡng `n₀` để mọi điều kiện phụ đều đúng.
5. Kết luận bằng cách đối chiếu đúng định nghĩa.

Không cần tìm `c` lớn nhất hoặc `n₀` nhỏ nhất. Chỉ cần một cặp hằng số hợp lệ.

## 4. Ví dụ chứng minh cận dưới

### 4.1. Đa thức bậc hai

Xét:

```text
f(n) = 7n² + 4n + 9
g(n) = n²
```

Với mọi `n ≥ 1`, ta có `4n ≥ 0` và `9 ≥ 0`, do đó:

```text
f(n) = 7n² + 4n + 9 ≥ 7n²
```

Chọn `c = 7`, `n₀ = 1`. Theo định nghĩa:

```text
7n² + 4n + 9 ∈ Ω(n²)
```

### 4.2. Hàm tuyến tính

Xét `f(n) = 5n + 3`. Với `n ≥ 1`:

```text
5n + 3 ≥ 5n
```

Chọn `c = 5`, `n₀ = 1`, suy ra:

```text
5n + 3 ∈ Ω(n)
```

### 4.3. Một hàm bậc hai cũng có cận dưới tuyến tính

Với `f(n) = n² + 100n`, ta có `n² ≥ n` khi `n ≥ 1`. Vì thế:

```text
n² + 100n ≥ n
```

Chọn `c = 1`, `n₀ = 1`, suy ra `f(n) ∈ Ω(n)`. Tuy nhiên, `Ω(n²)` là cận dưới mạnh hơn và cũng đúng vì `f(n) ≥ n²` với mọi `n ≥ 1`.

Ví dụ này nhắc rằng một hàm có thể thuộc nhiều lớp Ω khác nhau. Khi phân tích thuật toán, ta thường muốn tìm cận dưới có cấp tăng trưởng cao nhất có thể chứng minh.

### 4.4. Hàm có logarit

Xét:

```text
f(n) = n log₂ n + 4n
g(n) = n log₂ n
```

Với `n ≥ 2`, `log₂ n > 0`, nên `4n ≥ 0` và:

```text
f(n) ≥ n log₂ n
```

Chọn `c = 1`, `n₀ = 2`. Do đó `f(n) ∈ Ω(n log n)`. Cơ số của logarit không ảnh hưởng cấp tăng trưởng vì đổi cơ số chỉ nhân thêm một hằng số dương.

## 5. Chứng minh bằng tỉ số

Khi `g(n) > 0` từ một ngưỡng trở đi, có thể xét tỉ số:

```text
f(n) / g(n)
```

Nếu tồn tại một hằng số `c > 0` sao cho tỉ số luôn không nhỏ hơn `c` từ một ngưỡng trở đi, thì `f(n) ∈ Ω(g(n))`.

Một tiêu chuẩn thuận tiện:

- Nếu `lim inf_{n→∞} f(n)/g(n) > 0`, thì `f ∈ Ω(g)`.
- Nếu `f(n)/g(n) → L` với `0 < L < ∞`, thì `f ∈ Θ(g)` và do đó cũng thuộc `Ω(g)`.
- Nếu `f(n)/g(n) → ∞`, thì `f` tăng nhanh hơn `g` theo nghĩa `f ∈ ω(g)`, nên cũng thuộc `Ω(g)`.

Ví dụ:

```text
f(n) = 3n² + 2n
g(n) = n²

f(n)/g(n) = 3 + 2/n → 3
```

Giới hạn bằng `3`, nên `f(n) ∈ Θ(n²)` và đặc biệt `f(n) ∈ Ω(n²)`.

Không nhất thiết phải dùng giới hạn để chứng minh. Bất đẳng thức trực tiếp thường ngắn và rõ hơn, nhất là với các hàm đa thức.

## 6. Phân biệt Ω, O, Θ và ω

Ba ký hiệu thường được dùng cùng nhau:

| Ký hiệu | Ý nghĩa | Định nghĩa trực quan |
|---|---|---|
| `O(g(n))` | Cận trên tiệm cận | `f(n)` không vượt quá một bội số cố định của `g(n)` khi `n` đủ lớn |
| `Ω(g(n))` | Cận dưới tiệm cận | `f(n)` không nhỏ hơn một bội số dương cố định của `g(n)` khi `n` đủ lớn |
| `Θ(g(n))` | Cận chặt tiệm cận | Vừa có cận trên `O(g)` vừa có cận dưới `Ω(g)` |
| `ω(g(n))` | Cận dưới chặt | `f(n)` lớn hơn mọi bội số cố định của `g(n)` khi `n` đủ lớn |

Với các hàm không âm từ một ngưỡng trở đi:

```text
f ∈ Θ(g)  ⇔  f ∈ O(g) và f ∈ Ω(g)
```

`Ω` không có nghĩa là “tăng nhanh hơn hẳn”. Nó chỉ nói rằng hàm không thấp hơn một cận theo cấp đã nêu. Ký hiệu `ω` mới diễn tả mức tăng trưởng nghiêm ngặt hơn theo nghĩa tỉ số tiến tới vô hạn.

Ví dụ:

- `3n² + 2n ∈ Ω(n²)` và cũng thuộc `O(n²)`, nên thuộc `Θ(n²)`.
- `n² ∈ Ω(n)`, nhưng không thuộc `Θ(n)`.
- `n ∈ Ω(n)` và `n ∈ O(n)`, nên `n ∈ Θ(n)`.
- `n log n ∈ ω(n)` vì `(n log n)/n = log n → ∞`.

## 7. So sánh các cấp tăng trưởng

Với `n` đủ lớn và các số mũ cố định `0 < a < b`, ta có:

```text
n^b ∈ Ω(n^a)
```

Vì `n^b / n^a = n^(b-a) ≥ 1` khi `n ≥ 1`.

Một thứ tự tăng trưởng thường gặp:

```text
1  ≺  log n  ≺  n^a  ≺  n^b  ≺  c^n  ≺  n!  ≺  n^n
```

với `0 < a < b` và `c > 1` cố định; ký hiệu `≺` ở đây chỉ mức tăng trưởng nhỏ hơn nghiêm ngặt theo tiệm cận.

Ví dụ, `2^n ∈ Ω(n^k)` với mọi số nguyên cố định `k ≥ 0`. Điều này không có nghĩa `2^n` là vô hạn tại một đầu vào cụ thể; với mỗi `n` hữu hạn, giá trị `2^n` vẫn hữu hạn.

Đối với các hàm mốc dương, nếu `g ∈ O(f)` thì tương đương `f ∈ Ω(g)`. Có thể dùng quan hệ này để chuyển một chứng minh cận trên đã biết thành cách phát biểu cận dưới theo chiều ngược lại.

## 8. Một số quy tắc biến đổi Ω

Các quy tắc sau áp dụng thuận tiện khi các hàm liên quan không âm từ một ngưỡng đủ lớn và các hàm mốc dương:

### 8.1. Nhân với hằng số dương

Nếu `f ∈ Ω(g)` và `a > 0` là hằng số, thì:

```text
a f ∈ Ω(g)  và  f ∈ Ω(a g)
```

Nhân một hàm với hằng số dương không làm thay đổi cấp tăng trưởng.

### 8.2. Cộng thêm một hàm không âm

Nếu `f ∈ Ω(g)` và `h(n) ≥ 0` từ một ngưỡng trở đi, thì:

```text
f + h ∈ Ω(g)
```

Vì `f+h ≥ f ≥ c g` khi `n` đủ lớn.

### 8.3. Tổng của hai cận dưới

Nếu `f ∈ Ω(g)` và `h ∈ Ω(k)`, với `f,h,g,k` không âm cuối cùng, thì:

```text
f + h ∈ Ω(g + k)
```

Thật vậy, tồn tại `c₁,c₂ > 0` sao cho `f ≥ c₁g`, `h ≥ c₂k`. Chọn `c = min(c₁,c₂)`, ta có:

```text
f + h ≥ c₁g + c₂k ≥ c(g + k)
```

### 8.4. Tích của hai cận dưới

Nếu `f ∈ Ω(g)` và `h ∈ Ω(k)`, đồng thời các hàm không âm cuối cùng, thì:

```text
f · h ∈ Ω(g · k)
```

Vì từ một ngưỡng đủ lớn, `f ≥ c₁g` và `h ≥ c₂k`; nhân hai bất đẳng thức không âm cho ta `fh ≥ c₁c₂gk`.

### 8.5. Hàm lớn nhất

Với hai hàm không âm cuối cùng:

```text
max(f, g) ∈ Ω(f)
max(f, g) ∈ Ω(g)
```

Do `max(f,g)` luôn không nhỏ hơn từng hàm thành phần.

Không được áp dụng các quy tắc này khi bỏ qua điều kiện dấu. Nhân bất đẳng thức với một đại lượng âm có thể đảo chiều; vì vậy giả thiết không âm cuối cùng rất quan trọng.

## 9. Chứng minh một mệnh đề không thuộc Ω

Để bác bỏ `f ∈ Ω(g)`, cần chỉ ra rằng không tồn tại cặp hằng số `c > 0`, `n₀` thỏa định nghĩa.

Một cách thường dùng là chứng minh:

```text
f(n) / g(n) → 0
```

nếu `g(n) > 0` cuối cùng. Khi tỉ số tiến về `0`, với mọi `c > 0`, sẽ có những `n` đủ lớn mà `f(n) < c g(n)`, nên không thể có một cận dưới dương cố định.

Ví dụ, `n ∉ Ω(n²)` vì:

```text
n / n² = 1/n → 0
```

Ta cũng có thể chứng minh trực tiếp bằng phản chứng. Giả sử tồn tại `c > 0`, `n₀` sao cho `n ≥ c n²` với mọi `n ≥ n₀`. Với `n > 1/c`, bất đẳng thức này tương đương `1 ≥ cn`, điều không thể đúng khi `n` tăng tùy ý.

Ví dụ khác: `log n ∉ Ω(n)` vì `(log n)/n → 0`.

## 10. Cận dưới của thuật toán

Giả sử `T_A(n)` là số phép toán của thuật toán `A` trên đầu vào kích thước `n`. Nếu:

```text
T_A(n) ∈ Ω(g(n))
```

thì chi phí của thuật toán đó có cận dưới tiệm cận theo `g(n)` trong trường hợp đang đo (tốt nhất, xấu nhất hoặc trung bình). Cần ghi rõ loại trường hợp và mô hình chi phí.

Ví dụ, nếu thuật toán duyệt toàn bộ `n` phần tử và thực hiện ít nhất một thao tác kiểm tra cho mỗi phần tử, thì số thao tác là ít nhất `n`. Vì vậy thời gian chạy thuộc `Ω(n)` trong mô hình đếm thao tác đó.

### 10.1. Cận dưới cho một thuật toán và cận dưới cho bài toán

Đây là hai phát biểu khác nhau:

- **Cận dưới của một thuật toán:** chứng minh thuật toán cụ thể cần ít nhất `Ω(g(n))` thao tác theo cách phân tích đã chọn.
- **Cận dưới của bài toán:** chứng minh mọi thuật toán giải bài toán trong một mô hình tính toán xác định đều cần ít nhất `Ω(g(n))` thao tác.

Chứng minh một thuật toán đang có cần `Ω(n²)` không có nghĩa bài toán đó bắt buộc cần `Ω(n²)`; có thể tồn tại thuật toán khác nhanh hơn. Để chứng minh cận dưới cho bài toán, phải lập luận về mọi thuật toán trong mô hình đã nêu.

### 10.2. Cận dưới cho tìm phần tử lớn nhất

Trong mô hình so sánh, muốn tìm phần tử lớn nhất của một mảng gồm `n` phần tử phân biệt, thuật toán phải xác định phần tử nào lớn hơn mọi phần tử còn lại.

Mỗi phần tử trừ phần tử lớn nhất phải thua ít nhất một phép so sánh. Một phép so sánh chỉ có thể chứng minh một phần tử không phải lớn nhất, nên cần ít nhất `n−1` phép so sánh.

Do đó số phép so sánh trong trường hợp xấu nhất có cận dưới:

```text
T(n) ≥ n - 1
```

Với `n ≥ 2`, `n−1 ≥ n/2`, nên `T(n) ∈ Ω(n)`. Cận này là cận dưới cho bài toán tìm cực đại trong mô hình so sánh.

### 10.3. Cận dưới cho sắp xếp bằng so sánh

Xét bài toán sắp xếp `n` khóa phân biệt chỉ bằng các phép so sánh. Có `n!` thứ tự đầu vào có thể xảy ra. Một thuật toán đúng phải phân biệt được tất cả các thứ tự này, nên cây quyết định so sánh phải có ít nhất `n!` lá.

Vì mỗi phép so sánh giữa hai khóa phân biệt có hai kết quả (`<` hoặc `>`), cây quyết định nhị phân có chiều cao `h` nhiều nhất `2^h` lá. Do đó:

```text
2^h ≥ n!
h ≥ log₂(n!)
```

Ta có:

```text
log₂(n!) = Σ_{k=1}^{n} log₂ k
```

Và vì `log₂ x` tăng trên `x ≥ 1`:

```text
Σ_{k=1}^{n} log₂ k ≥ ∫₁ⁿ log₂ x dx
```

Tích phân ở vế phải có cấp tăng trưởng `n log n`, nên `log₂(n!) ∈ Ω(n log n)`. Suy ra mọi thuật toán sắp xếp dựa trên so sánh có trường hợp xấu nhất cần:

```text
Ω(n log n)
```

Đây là cận dưới trong mô hình so sánh; nó không khẳng định mọi thuật toán sắp xếp ở mọi mô hình đều phải có cận đó. Chẳng hạn, thuật toán khai thác miền khóa nguyên bị giới hạn có thể dùng thông tin ngoài phép so sánh để đạt thời gian khác.

## 11. Cận dưới không nhất thiết là cận chặt

Giả sử một thuật toán có thời gian `T(n) = 4n² + 2n + 1`. Ta có:

```text
T(n) ∈ Ω(n)
T(n) ∈ Ω(n²)
T(n) ∈ Ω(1)
```

Trong các cận trên, `Ω(n²)` mạnh hơn vì mô tả mức tăng trưởng cao hơn. Nhưng để mô tả chính xác cấp tăng trưởng của `T`, ta cần cả cận trên:

```text
T(n) ∈ Θ(n²)
```

Vì vậy, khi báo cáo kết quả phân tích, cần phân biệt phát biểu “ít nhất Ω” với phát biểu “chính xác Θ”.

## 12. Những lỗi thường gặp

1. **Đọc Ω như một cận trên:** `O` là cận trên, còn `Ω` là cận dưới.
2. **Cho rằng Ω luôn là cận chặt:** một hàm có thể thuộc `Ω(n)` dù thực tế tăng theo `n²`.
3. **Chọn hằng số phụ thuộc `n`:** `c` phải là một hằng số dương cố định.
4. **Chỉ kiểm tra một số giá trị đầu:** định nghĩa yêu cầu bất đẳng thức đúng với mọi `n ≥ n₀`.
5. **Bỏ qua ngưỡng `n₀`:** cận tiệm cận không cần đúng với mọi đầu vào nhỏ.
6. **Quên điều kiện dương của hàm mốc:** định nghĩa so sánh thông thường giả sử `g(n)>0` từ một ngưỡng trở đi.
7. **Dùng quy tắc nhân khi hàm có thể âm:** nhân bất đẳng thức chỉ giữ chiều khi các thừa số có dấu phù hợp.
8. **Nhầm cận dưới thuật toán với cận dưới bài toán:** phân tích một thuật toán không chứng minh mọi thuật toán đều có cùng giới hạn.
9. **Không nêu mô hình tính toán:** cận dưới cho sắp xếp bằng so sánh không tự động áp dụng cho thuật toán có thể khai thác cấu trúc khóa.
10. **Nhầm Ω với ω:** `Ω` cho phép cùng cấp tăng trưởng; `ω` yêu cầu tỉ số tăng vô hạn.

## 13. Quy trình giải bài tập về Ω

Khi cần chứng minh hoặc sử dụng cận dưới tiệm cận, hãy:

1. Xác định hàm `f(n)` cần phân tích và hàm mốc `g(n)`.
2. Kiểm tra `g(n)` dương từ một ngưỡng đủ lớn; nếu dùng quy tắc đại số, kiểm tra cả dấu của các hàm liên quan.
3. Tìm cách so sánh trực tiếp `f(n)` với `c g(n)` hoặc xét tỉ số `f(n)/g(n)`.
4. Chọn `c > 0` và `n₀` cụ thể.
5. Chứng minh bất đẳng thức cho mọi `n ≥ n₀`.
6. Nếu chứng minh không thuộc Ω, dùng phản chứng hoặc chỉ ra tỉ số tiến về `0`.
7. Nếu bài toán nói về thuật toán, ghi rõ trường hợp phân tích và mô hình chi phí.
8. Nếu kết luận về độ phức tạp của bài toán, bảo đảm lập luận áp dụng cho mọi thuật toán trong mô hình đó.

## 14. Tự kiểm tra

1. Định nghĩa `f(n) ∈ Ω(g(n))` cần những hằng số nào? Đáp án: tồn tại `c>0`, `n₀` sao cho `f(n) ≥ c g(n)` với mọi `n ≥ n₀`.
2. `4n² + 3n + 1` có thuộc `Ω(n²)` không? Có; với `n≥1`, hàm không nhỏ hơn `4n²`.
3. `n` có thuộc `Ω(n²)` không? Không; tỉ số `n/n²` tiến về `0`.
4. Nếu `f ∈ Ω(g)` và `f ∈ O(g)`, ta kết luận gì? `f ∈ Θ(g)`.
5. `Ω(g)` có yêu cầu hàm phải tăng nhanh hơn `g` không? Không; cùng cấp cũng đủ, và cận dưới có thể không chặt.
6. Vì sao cận dưới sắp xếp bằng so sánh là `Ω(n log n)`? Cây quyết định cần ít nhất `n!` lá, nên chiều cao ít nhất `log₂(n!) = Ω(n log n)`.
7. Chứng minh một thuật toán cụ thể là `Ω(n²)` có chứng minh bài toán bắt buộc `Ω(n²)` không? Không; cần cận dưới áp dụng cho mọi thuật toán trong mô hình.
8. Điều gì phân biệt `Ω(g)` và `ω(g)`? `Ω` cho phép tỉ số bị chặn dưới bởi một hằng số dương; `ω` yêu cầu tỉ số tiến tới vô hạn.

Ký hiệu Ω cung cấp ngôn ngữ chính xác để nói về mức chi phí tối thiểu theo tiệm cận. Khi dùng nó, hãy chỉ rõ hàm được đo, hàm mốc, hằng số và ngưỡng; trong phân tích thuật toán, hãy nêu cả trường hợp đo lẫn mô hình tính toán. Nhờ vậy, một cận dưới trở thành lập luận có thể kiểm chứng thay vì chỉ là nhận xét rằng thuật toán “ít nhất phải tốn nhiều thời gian”.
