# Các hàm không so sánh được theo một thứ tự tiệm cận duy nhất

Khi học độ phức tạp, ta thường sắp các hàm theo tốc độ tăng: `log n`, `n`, `n log n`, `n²`, `2^n`, `n!`. Với những hàm quen thuộc này, ta thường tìm được một thứ tự rõ ràng. Tuy nhiên, không phải mọi cặp hàm đều có thể xếp vào một danh sách từ chậm đến nhanh. Có những cặp mà mỗi hàm lớn hơn hàm kia trên những dãy kích thước đầu vào khác nhau, đến mức không hàm nào bị chặn bởi một hằng số nhân với hàm còn lại.

Hiện tượng đó được gọi là **không so sánh được theo Big-O**. Nó cho thấy quan hệ tăng trưởng tiệm cận không tạo thành một thứ tự toàn phần trên mọi hàm. Khi phân tích thuật toán, cần giữ lại thông tin này thay vì ép mọi hàm vào một bảng xếp hạng duy nhất.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, ta dùng ký pháp tiệm cận để đánh giá thời gian và bộ nhớ theo quy mô đầu vào. Bài này giải thích quan hệ so sánh bằng Big-O, đưa ra ví dụ hai hàm không so sánh được, làm rõ vai trò của nhiều tham số độc lập và chỉ ra cách sử dụng kết quả khi so sánh thuật toán.

## 1. Khi nào hai hàm so sánh được?

Giả sử `f(n)` và `g(n)` là hai hàm không âm, được xác định với các kích thước nguyên đủ lớn. Ta nói `f` bị chặn trên bởi `g` theo nghĩa tiệm cận nếu tồn tại hằng số `C > 0` và ngưỡng `n₀` sao cho:

\[
f(n) \le Cg(n) \quad\text{với mọi } n \ge n_0.
\]

Ta viết `f(n) = O(g(n))`. Hai hàm được gọi là **so sánh được theo Big-O** nếu ít nhất một trong hai quan hệ sau đúng:

\[
f(n) = O(g(n)) \quad\text{hoặc}\quad g(n) = O(f(n)).
\]

Nếu cả hai quan hệ đều sai, hai hàm **không so sánh được**. Điều đó có nghĩa:

- Không tồn tại hằng số `C₁` để `f(n) ≤ C₁g(n)` đúng với mọi `n` đủ lớn.
- Không tồn tại hằng số `C₂` để `g(n) ≤ C₂f(n)` đúng với mọi `n` đủ lớn.

Nói cách khác, tỷ số `f(n)/g(n)` không bị chặn trên, và tỷ số nghịch đảo `g(n)/f(n)` cũng không bị chặn trên (khi các giá trị đều dương). Mỗi hàm có thể vượt xa hàm còn lại trên một dãy kích thước đầu vào tăng không giới hạn.

## 2. Big-O không tạo thành thứ tự toàn phần

Đặt quan hệ `f \preceq g` khi `f = O(g)`. Quan hệ này có hai tính chất:

- **Phản xạ:** `f = O(f)` với mọi hàm không âm, vì có thể chọn `C = 1`.
- **Bắc cầu:** nếu `f = O(g)` và `g = O(h)`, thì `f = O(h)` bằng cách nhân hai hằng số chặn.

Nhưng quan hệ này không có tính so sánh toàn phần: không phải với mọi cặp `f`, `g` đều có `f = O(g)` hoặc `g = O(f)`. Ngoài ra, nếu cả hai chiều đều đúng thì hai hàm chỉ cần cùng bậc `Θ`, chứ không nhất thiết bằng nhau. Vì vậy, trên tập hàm ban đầu, đây chính xác là một **tiền thứ tự** (preorder).

Nếu xem hai hàm là tương đương khi `f = Θ(g)` và gộp các hàm tương đương thành từng lớp, quan hệ Big-O cảm sinh trên các lớp đó là một thứ tự bộ phận. Một thứ tự bộ phận cho phép có những cặp không so sánh được; đó là điểm khác với thứ tự toàn phần, nơi mọi cặp đều phải có thể đặt trước hoặc sau nhau.

## 3. Ví dụ một biến: hai hàm luân phiên vượt trội

Với số nguyên `n ≥ 1`, xét hai hàm:

\[
f(n) = n^{1+(-1)^n},\qquad
g(n) = n^{1-(-1)^n}.
\]

Khi `n` chẵn, `(-1)^n = 1`, nên:

\[
f(n) = n^2,\qquad g(n) = 1.
\]

Khi `n` lẻ, `(-1)^n = -1`, nên:

\[
f(n) = 1,\qquad g(n) = n^2.
\]

Ta có thể hình dung sự thay đổi như sau:

| Kích thước đầu vào | `f(n)` | `g(n)` | Hàm lớn hơn |
|---|---:|---:|---|
| `n` chẵn | `n²` | `1` | `f` |
| `n` lẻ | `1` | `n²` | `g` |

**Chứng minh `f` không thuộc `O(g)`:** giả sử tồn tại `C > 0` và `n₀` sao cho `f(n) ≤ Cg(n)` với mọi `n ≥ n₀`. Chọn `n` chẵn đủ lớn để `n ≥ n₀` và `n² > C`. Khi đó `f(n) = n²`, `g(n) = 1`, nên `f(n) > Cg(n)`, mâu thuẫn.

**Chứng minh `g` không thuộc `O(f)`:** tương tự, chọn `n` lẻ đủ lớn để `n ≥ n₀` và `n² > C`. Khi đó `g(n) = n²`, `f(n) = 1`, nên `g(n) > Cf(n)`, cũng mâu thuẫn.

Vậy:

\[
f \notin O(g) \quad\text{và}\quad g \notin O(f).
\]

Hai hàm này không thể được xếp theo một thứ tự Big-O duy nhất. Đây là ví dụ mang tính xây dựng để minh họa định nghĩa; các hàm chi phí thuật toán thực tế thường có thêm cấu trúc hoặc giả định về tính đơn điệu.

## 4. Ví dụ với nhiều tham số độc lập

Không cần dùng hàm luân phiên theo tính chẵn lẻ mới có hiện tượng không so sánh được. Xét đầu vào có hai kích thước độc lập `n` và `m`, với `n,m ≥ 1`. Đặt:

\[
f(n,m) = n,\qquad g(n,m) = m.
\]

Giả sử định nghĩa Big-O nhiều biến yêu cầu bất đẳng thức đúng với mọi `n ≥ n₀` và `m ≥ m₀`.

- `f` không thuộc `O(g)`: giữ `m = m₀` cố định rồi tăng `n` tùy ý. Không một hằng số `C` nào bảo đảm `n ≤ Cm` trong mọi trường hợp.
- `g` không thuộc `O(f)`: giữ `n = n₀` cố định rồi tăng `m` tùy ý. Không một hằng số `C` nào bảo đảm `m ≤ Cn` trong mọi trường hợp.

Do đó, `n` và `m` không so sánh được nếu chúng có thể tăng độc lập. Nhưng nếu đặc tả bổ sung quan hệ, kết luận có thể thay đổi:

| Ràng buộc giữa `n` và `m` | Quan hệ suy ra |
|---|---|
| `m = Θ(n)` | `n = Θ(m)` |
| `m ≥ n` | `n = O(m)` |
| `m ≤ n` | `m = O(n)` |
| Không có ràng buộc | Không có chiều Big-O nào được bảo đảm |

Đây là lý do phải nêu rõ quan hệ giữa các tham số khi phân tích đồ thị, ma trận, số truy vấn hoặc dữ liệu có nhiều thành phần. Một biểu thức nhiều biến có thể không rút gọn thành một thứ tự duy nhất nếu các kích thước thực sự độc lập.

## 5. Giao nhau nhiều lần chưa đủ để kết luận không so sánh được

Hai hàm có thể luân phiên lớn hơn nhau mà vẫn cùng bậc tiệm cận. Chẳng hạn, xét:

\[
f(n) = n(2 + \sin n),\qquad g(n) = 2n.
\]

Vì `-1 ≤ sin n ≤ 1`, ta có:

\[
n \le f(n) \le 3n.
\]

Mặt khác `g(n)=2n`, nên:

\[
\frac12 g(n) \le f(n) \le \frac32 g(n).
\]

Suy ra `f(n) = Θ(g(n))`. Giá trị của `sin n` làm hai đường biểu diễn thay đổi tương quan, nhưng tỷ số giữa chúng luôn bị chặn bởi các hằng số dương. Vì vậy, việc hai hàm giao nhau hoặc luân phiên lớn hơn nhau không đủ để chứng minh chúng không so sánh được.

Điều quyết định là tỷ số có bị chặn hay không. Để bác bỏ `f = O(g)`, cần cho thấy `f/g` lớn tùy ý trên các kích thước đủ lớn; để bác bỏ `g = O(f)`, cần làm điều tương tự với `g/f`.

## 6. Những hàm quen thuộc thường có thể so sánh

Trong nhiều bài toán thuật toán, ta chủ yếu gặp các họ hàm có thứ tự rõ ràng. Với các hằng số `a,b > 0`, `a < b`, và `c > 1`, một thứ tự tăng trưởng quen thuộc là:

\[
\log n \prec n^a \prec n^b \prec c^n \prec n!.
\]

Ở đây, `f \prec g` có nghĩa là `f(n) = o(g(n))`, tức `f(n)/g(n) → 0`. Thứ tự này dựa trên các giả định hằng số đã nêu; chẳng hạn, số mũ của hàm đa thức phải cố định và cơ số của hàm mũ phải lớn hơn 1.

Một số quan hệ thường dùng:

| Hai hàm | Quan hệ |
|---|---|
| `log n` và `n^a`, `a > 0` | `log n = o(n^a)` |
| `n^a` và `n^b`, `0 < a < b` | `n^a = o(n^b)` |
| `n^b` và `c^n`, `c > 1` | `n^b = o(c^n)` |
| `c^n` và `n!`, `c > 1` | `c^n = o(n!)` |

Các ví dụ này giải thích vì sao giáo trình thường trình bày một bảng tốc độ tăng trưởng từ logarit đến giai thừa. Bảng đó hữu ích cho những họ hàm phổ biến, nhưng không phải một định lý nói rằng mọi hàm có thể đặt vào cùng một danh sách.

## 7. Ý nghĩa khi so sánh thuật toán

Giả sử hai cách cài đặt có chi phí lần lượt là `T₁(n)` và `T₂(n)`. Nếu `T₁ = O(T₂)`, ta có một cận trên cho thấy `T₁` không tăng nhanh hơn `T₂` quá một hệ số cố định. Nếu đồng thời `T₂ = O(T₁)`, hai chi phí cùng bậc `Θ`.

Nếu hai hàm không so sánh được, ta không thể kết luận một thuật toán luôn có tốc độ tăng tốt hơn thuật toán kia chỉ bằng một quan hệ Big-O toàn cục. Cần xem xét thêm:

- Miền kích thước đầu vào thực tế và các ràng buộc giữa tham số.
- Trường hợp xấu nhất, trung bình hoặc phân phối đầu vào đang được xét.
- Các đoạn kích thước mà mỗi thuật toán có lợi thế.
- Hằng số chi phí, bộ nhớ, I/O và các yếu tố của môi trường chạy.

Ví dụ với hai tham số độc lập `n` và `m`, một giải pháp có chi phí `O(n)` có thể phù hợp khi `n` nhỏ, trong khi giải pháp `O(m)` có thể phù hợp khi `m` nhỏ. Nếu hệ thống bảo đảm `m = Θ(n)`, ta có thể so sánh chúng theo cùng một thang tăng trưởng. Nếu không, phải giữ cả hai tham số trong mô hình và đánh giá trên miền đầu vào được phép.

Không nên thay một quan hệ không so sánh được bằng cách chọn tùy ý một hàm lớn hơn cả hai. Chẳng hạn, luôn có thể tìm một cận trên chung như `O(f(n)+g(n))`, nhưng cận chung đó không nói rằng `f` và `g` có thể so sánh trực tiếp với nhau.

## 8. Quy trình kiểm tra hai hàm có so sánh được không

Khi được yêu cầu so sánh `f` và `g`, hãy thực hiện lần lượt:

1. **Xác định miền đầu vào:** `n` là một tham số hay có nhiều tham số độc lập? Có ràng buộc nào giữa chúng?
2. **Kiểm tra chiều thứ nhất:** tìm `C₁`, `n₀` sao cho `f ≤ C₁g` với mọi đầu vào đủ lớn.
3. **Kiểm tra chiều ngược lại:** tìm `C₂`, `n₀'` sao cho `g ≤ C₂f` với mọi đầu vào đủ lớn.
4. **Dùng tỷ số khi hàm dương:** xem `f/g` và `g/f` có bị chặn trên hay không.
5. **Tìm dãy con phản ví dụ:** nếu muốn bác bỏ một chiều, tìm các kích thước tăng không giới hạn mà tỷ số tương ứng cũng tăng không giới hạn.
6. **Kết luận đúng mức:** một chiều đúng thì có thể so sánh theo chiều đó; hai chiều đúng thì cùng bậc `Θ`; cả hai chiều sai thì không so sánh được.
7. **Nêu rõ giả định:** nếu kết luận chỉ đúng khi `m = Θ(n)` hoặc theo một phân phối đầu vào cụ thể, phải ghi điều kiện đó.

Ký hiệu tiệm cận cung cấp một ngôn ngữ chính xác để so sánh tốc độ tăng, nhưng không buộc mọi hàm phải nằm trên một trục xếp hạng duy nhất. Nhận ra các cặp không so sánh được giúp ta giữ đúng giả định của bài toán, tránh kết luận quá mức và chọn cách đánh giá phù hợp với miền đầu vào thực tế.
