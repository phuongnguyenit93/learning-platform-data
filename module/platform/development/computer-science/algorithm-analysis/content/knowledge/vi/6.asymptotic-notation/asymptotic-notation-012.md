# Ký hiệu Õ và O* cùng những thừa số bị ẩn

Khi phân tích thuật toán, có lúc ta quan tâm chủ yếu đến một phần của tốc độ tăng trưởng và muốn lược bỏ những thừa số nhỏ hơn theo một quy ước rõ ràng. Hai cách viết thường gặp là `Õ` (soft-O) và `O*` (big-O star). Ký hiệu `Õ` thường ẩn các thừa số logarit, còn `O*` thường ẩn các thừa số đa thức theo kích thước đầu vào.

Hai ký hiệu này hữu ích khi biểu thức chi phí có nhiều thừa số phụ, đặc biệt trong phân tích thuật toán đồ thị, thuật toán xấp xỉ và thuật toán thời gian mũ. Tuy nhiên, chúng làm mất một phần thông tin. Người đọc cần biết chính xác loại thừa số nào được ẩn và biến nào được dùng để đo kích thước đầu vào.

Trong bài này, ta sử dụng quy ước phổ biến: `Õ(f(n))` cho phép nhân `f(n)` với một lũy thừa logarit của `n`; `O*(f(n))` cho phép nhân `f(n)` với một đa thức của `n`. Một số tài liệu có thể dùng biến thể dựa trên `log f(n)` hoặc tổng độ dài đầu vào; khi dùng trong một chứng minh hay báo cáo, cần nêu quy ước để tránh nhập nhằng.

## 1. Ôn lại ký hiệu O

Với hai hàm không âm `T(n)` và `f(n)`, ta viết:

\[
T(n)=O(f(n))
\]

nếu tồn tại các hằng số `c > 0` và `n₀` sao cho:

\[
T(n)\le c f(n)\quad\text{với mọi }n\ge n_0.
\]

Ký hiệu `O` cho phép bỏ qua hệ số hằng số, nhưng không tự động bỏ qua các thừa số phụ thuộc `n`. Ví dụ:

\[
T(n)=O(n^2\log n)
\]

vẫn giữ thừa số `log n` trong cận. Nếu muốn lược bỏ các thừa số logarit theo một quy ước có kiểm soát, ta có thể dùng `Õ`.

## 2. Ký hiệu Õ: ẩn các thừa số logarit

Ký hiệu soft-O thường được định nghĩa như sau:

\[
\boxed{T(n)=\widetilde O(f(n))}
\]

nếu tồn tại một hằng số `k ≥ 0` sao cho:

\[
T(n)=O\!\left(f(n)(\log n)^k\right).
\]

Nói cách khác, `Õ(f(n))` là cách viết gọn cho một cận trên có thể chứa một lũy thừa logarit của kích thước đầu vào. Số mũ `k` phải là hằng số, không tăng theo `n`.

Ta cũng có thể dùng ký hiệu `polylog(n)` để chỉ một hàm bị chặn bởi một lũy thừa logarit:

\[
\operatorname{polylog}(n)=(\log n)^{O(1)}.
\]

Khi đó, có thể đọc `Õ(f(n))` là `O(f(n) · polylog(n))`. Cơ số của logarit không ảnh hưởng đến bậc tiệm cận vì các cơ số cố định chỉ khác nhau bởi hệ số hằng số.

### Ví dụ

Nếu:

\[
T(n)=O(n^2\log^3 n+n\log n),
\]

thì với `n` đủ lớn, hạng `n log n` được chặn bởi hạng `n² log³ n`. Do đó:

\[
T(n)=O(n^2\log^3 n)=\widetilde O(n^2).
\]

Ta đã ẩn thừa số `log³ n`, nhưng vẫn giữ phần tăng trưởng đa thức `n²`.

Một ví dụ khác:

\[
O(n\log^2 n)=\widetilde O(n),
\qquad
O(n^3\log n)=\widetilde O(n^3).
\]

Trong cả hai trường hợp, số mũ của `n` vẫn được thể hiện.

## 3. Ký hiệu O*: ẩn các thừa số đa thức

Ký hiệu `O*` (cũng thường được viết `O^*`) được dùng để bỏ qua các thừa số đa thức theo kích thước đầu vào. Theo quy ước một tham số:

\[
\boxed{T(n)=O^*(f(n))}
\]

nếu tồn tại một hằng số `c ≥ 0` sao cho:

\[
T(n)=O\!\left(f(n)n^c\right).
\]

Tương đương, ta có thể viết:

\[
T(n)=O(f(n)\cdot\operatorname{poly}(n)),
\]

trong đó `poly(n)` là một đa thức có bậc cố định. Ký hiệu này thường hữu ích khi `f(n)` là hàm mũ hoặc hàm tăng nhanh hơn đa thức và ta muốn tập trung vào phần tăng trưởng chính.

### Ví dụ

Nếu một thuật toán có thời gian:

\[
T(n)=O(2^n n^4+2^n n^2),
\]

thì:

\[
T(n)=O(2^n n^4)=O^*(2^n).
\]

Thừa số `n⁴` được ẩn vì là đa thức theo `n`. Tương tự:

\[
O(1.7^n n^6)=O^*(1.7^n).
\]

Ký hiệu `O*` thường xuất hiện khi phân tích thuật toán vét cạn có cải tiến, thuật toán quay lui, quy hoạch động trên tập con hoặc thuật toán tham số hóa theo số lượng phần tử.

## 4. Phân biệt thừa số polylog và đa thức

`polylog(n)` và `poly(n)` đều là thừa số phụ, nhưng chúng khác nhau rất lớn về tốc độ tăng trưởng:

\[
(\log n)^k=o(n^\varepsilon)
\quad\text{với mọi }k\text{ cố định và }\varepsilon>0.
\]

Vì vậy, lũy thừa logarit nhỏ hơn mọi lũy thừa dương cố định của `n`. Một đa thức `n^c` có thể tăng nhanh hơn nhiều so với bất kỳ thừa số logarit cố định nào.

| Ký hiệu | Loại thừa số được ẩn | Dạng cận đầy đủ theo quy ước bài này |
| --- | --- | --- |
| `Õ(f(n))` | Một lũy thừa logarit | `O(f(n) log^k n)` với `k` cố định |
| `O*(f(n))` | Một đa thức | `O(f(n) n^c)` với `c` cố định |

Ví dụ:

- `Õ(n²)` có thể đại diện cho `O(n² log n)`, `O(n² log⁴ n)` hoặc một cận tương tự với số mũ logarit cố định.
- `O*(2ⁿ)` có thể đại diện cho `O(2ⁿ n)`, `O(2ⁿ n⁵)` hoặc một cận tương tự với bậc đa thức cố định.
- `Õ(n²)` không có nghĩa là được phép ẩn `n`, `n²` hoặc một thừa số đa thức bất kỳ.
- `O*(2ⁿ)` không có nghĩa là được phép ẩn một hàm mũ khác như `3ⁿ`.

## 5. Quan hệ với O thông thường

Theo các định nghĩa trên:

\[
\widetilde O(f(n))\subseteq O^*(f(n))
\]

với `n` đủ lớn, vì mọi lũy thừa logarit cố định đều bị chặn bởi một đa thức. Đồng thời, cả hai đều là cách viết rút gọn của một cận `O` thông thường sau khi khôi phục thừa số bị ẩn.

Ta có thể đọc các biểu thức theo chiều khai triển:

\[
\widetilde O(n^2)\;\Rightarrow\;
O(n^2\log^k n),
\]

\[
O^*(2^n)\;\Rightarrow\;
O(2^n n^c),
\]

với các số mũ cố định thích hợp. Chiều khai triển cho biết loại thừa số bị lược bỏ, nhưng không xác định duy nhất số mũ `k` hoặc `c`.

Không nên hiểu các ký hiệu này như một phép đẳng thức đại số. Chúng mô tả lớp cận trên và cho phép bỏ qua một số loại thừa số theo quy ước. Khi cần biết chính xác số mũ logarit hoặc đa thức, hãy quay lại biểu thức `O` đầy đủ.

## 6. So sánh thuật toán bằng Õ

Ký hiệu `Õ` giúp so sánh các thuật toán có cùng phần tăng trưởng đa thức nhưng khác số thừa số logarit.

Ví dụ, giả sử:

\[
T_A(n)=O(n^2\log n),
\qquad
T_B(n)=O(n^2\log^3 n).
\]

Ta có thể ghi cả hai là `Õ(n²)`. Cách ghi gọn này phù hợp khi mục tiêu là so sánh bậc đa thức và không quan tâm đến số mũ logarit cụ thể.

Tuy nhiên, hai cận đầy đủ vẫn khác nhau. Nếu số mũ logarit ảnh hưởng đến thời gian thực tế hoặc mục tiêu chứng minh, không nên xóa khác biệt đó. `Õ(n²)` không cho biết thuật toán nào nhanh hơn giữa hai thuật toán trên.

Mặt khác:

\[
\widetilde O(n^2)\quad\text{và}\quad\widetilde O(n^3)
\]

vẫn giữ được khác biệt giữa bậc đa thức `2` và `3`. Thừa số logarit bị ẩn không thể che lấp chênh lệch một lũy thừa dương của `n`.

## 7. So sánh thuật toán bằng O*

Ký hiệu `O*` thường được dùng để so sánh phần tăng trưởng không đa thức của thuật toán.

Giả sử hai thuật toán có cận:

\[
T_A(n)=O(1.5^n n^3),
\qquad
T_B(n)=O(1.8^n n^2).
\]

Ta viết gọn:

\[
T_A(n)=O^*(1.5^n),
\qquad
T_B(n)=O^*(1.8^n).
\]

Phần cơ số mũ vẫn được giữ lại. **Nếu các biểu thức trên là cận chặt hoặc mô tả đúng tốc độ tăng trưởng của hai thuật toán**, cơ số cố định `1.5 < 1.8` cho thấy thuật toán A tăng chậm hơn về mặt tiệm cận; một thừa số đa thức không thể bù lại chênh lệch cơ số mũ khi `n` đủ lớn. Nếu đây chỉ là hai cận trên `O`, ta chưa thể kết luận thời gian chạy thực tế của A nhỏ hơn B: một cận trên không cho biết cận dưới hay thời gian chạy chính xác.

Ngược lại, nếu chỉ xét hai thời gian đa thức:

\[
T_A(n)=O(n^2),\qquad T_B(n)=O(n^8),
\]

thì cả hai đều có thể bị viết thành `O*(1)`. Cách viết đó đã che mất khác biệt quan trọng giữa hai thuật toán. Vì vậy, `O*` thường không thích hợp khi mục tiêu là so sánh các thuật toán đa thức.

## 8. Ví dụ chuyển đổi biểu thức

| Cận đầy đủ | Cách viết rút gọn | Thừa số bị ẩn |
| --- | --- | --- |
| `O(n log² n)` | `Õ(n)` | `log² n` |
| `O(n³ log n)` | `Õ(n³)` | `log n` |
| `O(2ⁿ n⁴)` | `O*(2ⁿ)` | `n⁴` |
| `O(3ⁿ n² log n)` | `O*(3ⁿ)` | `n² log n` |
| `O(1.4ⁿ n⁷)` | `O*(1.4ⁿ)` | `n⁷` |

Một cận có thể được viết bằng cả hai ký hiệu ở mức độ khác nhau. Ví dụ, `O(n² log³ n)` cũng thuộc `O*(n²)`, vì `log³ n` được chặn bởi một đa thức. Nhưng `Õ(n²)` giữ lại nhiều thông tin hơn `O*(n²)`.

## 9. Kích thước đầu vào và các biến thể quy ước

Khi bài toán có nhiều tham số, cần nói rõ thừa số bị ẩn được tính theo tham số nào. Ví dụ, thuật toán nhận đồ thị có `n` đỉnh và `m` cạnh có thể có cận phụ thuộc cả `n` và `m`. Một tài liệu có thể dùng `Õ(f(n,m))` để ẩn tích các lũy thừa logarit của `n`, `m` hoặc tổng độ dài đầu vào; tài liệu khác có thể quy về `N`, là tổng kích thước mã hóa.

Tương tự, `O*` thường ẩn đa thức theo tổng kích thước đầu vào. Trong thuật toán tham số hóa, một số tài liệu có thể chỉ muốn ẩn đa thức theo kích thước dữ liệu `n`, trong khi giữ riêng tham số `k`. Chẳng hạn, cận `O(2^k n^3)` có thể được ghi `O*(2^k)` nếu quy ước cho phép ẩn đa thức theo `n`, nhưng phải giữ rõ `k` là tham số mũ.

Do đó, trước khi dùng hoặc đọc một kết quả có `Õ` hay `O*`, hãy xác định:

- Tham số nào đo kích thước đầu vào?
- Logarit được lấy theo biến nào?
- Đa thức bị ẩn theo tổng kích thước đầu vào hay chỉ theo một tham số?
- Các tham số quan trọng như `k`, `n`, `m` có được giữ tường minh không?

Không nên tự suy ra quy ước từ ký hiệu nếu tài liệu chưa định nghĩa.

## 10. Những giới hạn khi dùng ký hiệu rút gọn

- **Mất thông tin về thừa số:** `Õ(n²)` không cho biết số mũ logarit cụ thể; `O*(2ⁿ)` không cho biết bậc đa thức bị ẩn.
- **Không so sánh được mọi chi tiết thực nghiệm:** các thừa số bị ẩn có thể ảnh hưởng lớn với kích thước đầu vào thực tế.
- **Không được ẩn tùy ý:** `Õ` chỉ ẩn thừa số polylog theo quy ước; `O*` chỉ ẩn thừa số đa thức. Không thể dùng chúng để bỏ qua một cơ số mũ lớn hơn.
- **Không thay thế chứng minh:** cần chứng minh cận đầy đủ trước rồi mới rút gọn ký hiệu.
- **Cần thống nhất quy ước:** nếu không nói rõ biến đầu vào hoặc loại thừa số bị ẩn, hai kết quả dùng cùng ký hiệu có thể không so sánh được.
- **Không phù hợp với mọi mục tiêu:** khi phân tích thuật toán đa thức và cần so sánh bậc đa thức, `O*` có thể che mất gần như toàn bộ thông tin quan trọng.

## 11. Quy trình sử dụng Õ và O*

Khi rút gọn một biểu thức độ phức tạp, có thể làm theo các bước:

1. Viết cận thời gian hoặc bộ nhớ đầy đủ bằng `O` thông thường.
2. Gom các hạng tử và xác định hạng chi phối.
3. Phân loại thừa số phụ: hằng số, logarit, đa thức hay hàm mũ.
4. Nếu chỉ muốn ẩn lũy thừa logarit, dùng `Õ` và giữ lại phần tăng trưởng đa thức hoặc mũ cần so sánh.
5. Nếu muốn ẩn toàn bộ thừa số đa thức, dùng `O*` và giữ lại phần tăng trưởng chính như `cⁿ` hoặc `2^k`.
6. Ghi rõ quy ước về biến kích thước đầu vào và số mũ bị ẩn nếu kết quả được dùng trong chứng minh hoặc báo cáo.
7. Khôi phục cận đầy đủ khi cần so sánh hằng số, số mũ logarit hoặc bậc đa thức.

```mermaid
flowchart TD
    A[Phân tích và thu được cận O đầy đủ] --> B[Xác định các thừa số phụ]
    B --> C{Muốn ẩn loại nào?}
    C -->|Chỉ lũy thừa logarit| D[Dùng Õ]
    C -->|Thừa số đa thức| E[Dùng O*]
    C -->|Không lược bỏ| F[Giữ O đầy đủ]
    D --> G[Ghi rõ biến và quy ước]
    E --> G
    F --> H[So sánh hoặc báo cáo cận]
    G --> H
```

## 12. Danh sách kiểm tra

Trước khi viết hoặc diễn giải `Õ` và `O*`, hãy tự hỏi:

- Cận `O` đầy đủ ban đầu là gì?
- `Õ` đang ẩn một lũy thừa logarit theo biến nào?
- `O*` đang ẩn đa thức theo kích thước đầu vào nào?
- Số mũ logarit hoặc bậc đa thức bị ẩn có phải hằng số không?
- Phần tăng trưởng quan trọng như `n²`, `cⁿ` hoặc `2^k` còn được giữ lại không?
- Ký hiệu rút gọn có làm mất khác biệt mà bài toán cần so sánh không?
- Tài liệu hoặc bài báo có định nghĩa một quy ước khác không?
- Có cần trình bày lại cận đầy đủ để người đọc đánh giá kết quả không?

`Õ` và `O*` là hai cách viết tắt có chủ đích: `Õ` ẩn các thừa số logarit, còn `O*` ẩn các thừa số đa thức. Chúng làm biểu thức gọn hơn khi phần bị ẩn không phải trọng tâm so sánh, nhưng người phân tích phải giữ rõ quy ước và biết khôi phục cận đầy đủ khi cần đánh giá chính xác hơn.
