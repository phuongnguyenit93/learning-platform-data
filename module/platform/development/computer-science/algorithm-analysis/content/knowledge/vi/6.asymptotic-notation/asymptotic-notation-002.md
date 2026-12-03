# Định nghĩa Ω và ý nghĩa của một cận dưới cho hàm chi phí

Khi phân tích thuật toán, ta thường muốn biết chi phí tăng nhanh đến mức nào khi kích thước đầu vào tăng. Ký hiệu `O` mô tả một cận trên tiệm cận; ký hiệu `Ω` mô tả một cận dưới tiệm cận. Cận dưới cho biết từ một kích thước đầu vào đủ lớn trở đi, chi phí không thể nhỏ hơn một mức tăng trưởng nhất định, đến sai khác một hằng số nhân.

Ý nghĩa này giúp trả lời những câu hỏi như: một thuật toán có bắt buộc phải xem xét ít nhất bao nhiêu phần tử? Một bài toán có thể được giải nhanh hơn một mức nào đó hay không? Nếu một thuật toán có cận dưới `Ω(n log n)`, việc tối ưu một vài hằng số không thể biến nó thành thuật toán tuyến tính khi `n` tăng rất lớn trong cùng mô hình phân tích.

Trong mô-đun `COMPUTER_SCIENCE_ALGORITHM_ANALYSIS`, người học phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, khấu hao và xác suất. Ký hiệu `Ω` là công cụ để diễn đạt các giới hạn dưới này. Bài học tập trung vào định nghĩa, cách chứng minh và cách diễn giải cận dưới đúng với hàm chi phí và giả định đang xét.

## 1. Định nghĩa hình thức của Ω

Cho hai hàm `f(n)` và `g(n)` không âm từ một kích thước đủ lớn trở đi, với `g(n)` dương từ một kích thước đủ lớn trở đi. Ta nói:

\[
f(n) \in \Omega(g(n))
\]

nếu tồn tại hai hằng số `c > 0` và `n₀` sao cho:

\[
f(n) \geq c\,g(n) \quad \text{với mọi } n \geq n_0
\]

Nói bằng lời, từ một kích thước đầu vào `n₀` trở đi, giá trị `f(n)` luôn ít nhất bằng một hằng số dương nhân với `g(n)`. Hằng số `c` và ngưỡng `n₀` không cần có giá trị tối ưu; chỉ cần chứng minh chúng tồn tại.

Ví dụ, xét:

\[
f(n) = 3n^2 + 5n + 2
\]

Với mọi `n ≥ 1`, ta có:

\[
3n^2 + 5n + 2 \geq 3n^2
\]

Chọn `c = 3` và `n₀ = 1`, suy ra `f(n) ∈ Ω(n²)`. Ta cũng có thể kết luận `f(n) ∈ Ω(n)` hoặc `f(n) ∈ Ω(1)`, vì các hàm này tăng chậm hơn. Tuy nhiên, `Ω(n²)` là cận dưới chặt hơn trong các lựa chọn trên.

## 2. Đọc và hiểu một cận dưới

Khi viết `T(n) ∈ Ω(g(n))`, ta đang nói rằng chi phí `T(n)` ít nhất tăng theo tốc độ của `g(n)` khi `n` đủ lớn, bỏ qua hệ số hằng số. Một vài ví dụ:

| Cận dưới | Ý nghĩa |
|---|---|
| `Ω(1)` | Chi phí ít nhất ở mức hằng số |
| `Ω(log n)` | Chi phí ít nhất tăng theo logarit |
| `Ω(n)` | Chi phí ít nhất tăng tuyến tính |
| `Ω(n log n)` | Chi phí ít nhất tăng theo `n log n` |
| `Ω(n²)` | Chi phí ít nhất tăng theo bình phương kích thước |

Một cận dưới không nhất thiết mô tả chính xác toàn bộ chi phí. Chẳng hạn, `T(n) = n²` thuộc `Ω(n)`, nhưng nói `Ω(n)` không cho biết rằng chi phí thực sự có bậc hai. Cận dưới càng lớn thường càng cung cấp nhiều thông tin, miễn là nó vẫn đúng.

Ký hiệu `Ω` cũng không có nghĩa là “trường hợp tốt nhất”. Nó chỉ mô tả quan hệ cận dưới giữa các hàm. Ta có thể chứng minh cận dưới cho thời gian xấu nhất, thời gian trung bình, thời gian tốt nhất, bộ nhớ hoặc một đại lượng khác. Khi nêu kết quả, cần ghi rõ hàm chi phí đang được xét.

## 3. Quan hệ giữa O, Ω và Θ

Ba ký hiệu thường được dùng cùng nhau:

- `O(g(n))` là cận trên tiệm cận: chi phí không tăng nhanh hơn một hằng số nhân với `g(n)` từ một kích thước đủ lớn.
- `Ω(g(n))` là cận dưới tiệm cận: chi phí không nhỏ hơn một hằng số nhân với `g(n)` từ một kích thước đủ lớn.
- `Θ(g(n))` là cận chặt tiệm cận: vừa có cận trên `O(g(n))`, vừa có cận dưới `Ω(g(n))`.

Quan hệ giữa chúng được biểu diễn như sau:

\[
f(n) \in \Theta(g(n))
\quad \Longleftrightarrow \quad
f(n) \in O(g(n)) \text{ và } f(n) \in \Omega(g(n))
\]

Ví dụ, nếu `T(n) = 4n + 7`, thì với `n ≥ 1`:

\[
4n \leq 4n + 7 \leq 11n
\]

Do đó `T(n) ∈ Ω(n)` và `T(n) ∈ O(n)`, suy ra `T(n) ∈ Θ(n)`. Khi chỉ chứng minh được `Ω(n)`, ta mới biết một cận dưới; chưa thể kết luận chi phí là `Θ(n)` nếu chưa có cận trên tương ứng.

## 4. Cách chứng minh một cận dưới Ω

Một cách chứng minh trực tiếp là tìm một hằng số `c > 0` và ngưỡng `n₀` để bất đẳng thức định nghĩa đúng. Trong phân tích thuật toán, ta thường đếm một phần công việc bắt buộc mà thuật toán phải thực hiện.

### Bước 1: xác định hàm chi phí

Chọn đại lượng cần phân tích, chẳng hạn số phép so sánh, số phép truy cập, số phép toán số học hoặc số byte bộ nhớ. Đồng thời xác định kích thước đầu vào `n` và trường hợp đang xét.

### Bước 2: tìm phần công việc tối thiểu bắt buộc

Tìm một tập con các thao tác mà thuật toán chắc chắn phải thực hiện. Có thể đó là một vòng lặp có số lần lặp tăng theo `n`, việc đọc toàn bộ đầu vào hoặc số phép so sánh cần thiết để phân biệt các kết quả.

### Bước 3: lập bất đẳng thức

Nếu số thao tác bắt buộc ít nhất là `h(n)`, ta có `T(n) ≥ h(n)`. Sau đó chứng minh `h(n) ≥ c g(n)` khi `n ≥ n₀`.

### Bước 4: kết luận đúng phạm vi

Nêu rõ cận dưới áp dụng cho thuật toán nào, trường hợp đầu vào nào, loại chi phí nào và mô hình tính toán nào. Một chứng minh cận dưới trong mô hình so sánh không tự động áp dụng cho thuật toán được phép khai thác thêm cấu trúc hoặc thông tin của đầu vào.

## 5. Ví dụ: chứng minh cận dưới từ vòng lặp

Xét đoạn mã:

```python
count = 0
for i in range(n):
    for j in range(n):
        count += 1
```

Phép cộng `count += 1` được thực hiện đúng `n` lần ở vòng lặp trong cho mỗi lần lặp của vòng ngoài. Tổng số lần thực hiện là:

\[
T(n) = n \cdot n = n^2
\]

Vì `T(n) = n² ≥ 1 · n²` với mọi `n ≥ 1`, ta có `T(n) ∈ Ω(n²)`. Đồng thời `T(n) ∈ O(n²)`, do đó `T(n) ∈ Θ(n²)`.

Một ví dụ khác là hai vòng lặp có giới hạn tam giác:

```python
count = 0
for i in range(1, n + 1):
    for j in range(1, i + 1):
        count += 1
```

Số lần thực hiện câu lệnh bên trong là:

\[
T(n) = 1 + 2 + \cdots + n = \frac{n(n+1)}{2}
\]

Với `n ≥ 1`, ta có:

\[
\frac{n(n+1)}{2} \geq \frac{n^2}{2}
\]

Chọn `c = 1/2` và `n₀ = 1`, suy ra `T(n) ∈ Ω(n²)`. Bất đẳng thức phía trên cũng cho thấy `T(n) ∈ O(n²)`, nên tổng số thao tác là `Θ(n²)`.

## 6. Ví dụ: cận dưới cho tìm kiếm trong danh sách chưa sắp xếp

Giả sử đầu vào là danh sách gồm `n` phần tử không có thứ tự và thuật toán cần xác định một giá trị `x` có xuất hiện hay không. Ta xét mô hình mà thuật toán chỉ có thể kiểm tra các phần tử bằng phép so sánh và không có chỉ mục hay thông tin chuẩn bị trước.

Trong trường hợp `x` không xuất hiện, một thuật toán chính xác phải loại trừ khả năng `x` nằm ở từng vị trí. Nếu thuật toán chưa kiểm tra một phần tử nào đó, phần tử chưa kiểm tra đó có thể chính là `x`, trong khi mọi phần tử đã kiểm tra đều khác `x`. Vì vậy, trong trường hợp này thuật toán phải kiểm tra đủ `n` phần tử.

Suy ra cận dưới cho số phép kiểm tra trong trường hợp xấu nhất là:

\[
T_{worst}(n) \in \Omega(n)
\]

Tìm kiếm tuyến tính kiểm tra tối đa `n` phần tử, nên có cận trên `O(n)`. Kết hợp hai kết quả:

\[
T_{worst}(n) \in \Theta(n)
\]

Điều kiện đầu vào và mô hình rất quan trọng. Nếu danh sách đã được sắp xếp, nếu có bảng băm được xây dựng trước hoặc nếu được phép dùng cấu trúc dữ liệu phụ, cận dưới vừa chứng minh không nhất thiết còn áp dụng cho toàn bộ tác vụ. Khi đó phải tính chi phí chuẩn bị cấu trúc và xác định lại mô hình truy vấn.

## 7. Cận dưới của thuật toán và cận dưới của bài toán

Hai khái niệm có liên quan nhưng khác nhau:

**Cận dưới của một thuật toán** nói về chi phí mà một thuật toán cụ thể phải chịu trong một trường hợp phân tích. Ví dụ, một thuật toán sắp xếp cụ thể có thể cần `Ω(n log n)` phép so sánh trong trường hợp xấu nhất.

**Cận dưới của bài toán** nói rằng mọi thuật toán trong một mô hình tính toán xác định đều cần ít nhất một lượng tài nguyên nhất định để giải bài toán trong điều kiện đang xét. Đây là kết quả mạnh hơn, vì nó không chỉ giới hạn một cách cài đặt cụ thể.

Khi chứng minh cận dưới bài toán, cần xác định rõ mô hình. Một giới hạn trong mô hình so sánh có thể không còn đúng nếu thuật toán được phép khai thác miền giá trị nhỏ, phép toán đặc biệt hoặc giả định bổ sung. Cận dưới luôn đi kèm phạm vi mà chứng minh đã thiết lập.

## 8. Ví dụ: cận dưới cho sắp xếp bằng so sánh

Xét bài toán sắp xếp `n` phần tử phân biệt bằng cách chỉ sử dụng phép so sánh giữa hai phần tử. Có `n!` thứ tự đầu vào khác nhau. Một thuật toán sắp xếp chính xác phải phân biệt được tất cả các thứ tự này để đưa ra kết quả đúng.

Có thể mô hình hóa quá trình so sánh bằng một cây quyết định nhị phân: mỗi nút trong là một phép so sánh, mỗi nhánh biểu diễn một kết quả của phép so sánh, và mỗi lá tương ứng với một kết luận về thứ tự. Một cây nhị phân có chiều cao `h` có nhiều nhất `2^h` lá. Để phân biệt `n!` thứ tự, cần:

\[
2^h \geq n!
\]

Lấy logarit cơ số 2:

\[
h \geq \log_2(n!)
\]

Theo xấp xỉ Stirling, `log₂(n!) = Θ(n log n)`. Vì vậy, trong mô hình sắp xếp dựa trên so sánh, số phép so sánh trong trường hợp xấu nhất phải là:

\[
T_{worst}(n) \in \Omega(n\log n)
\]

Cận dưới này giải thích vì sao không thể có thuật toán sắp xếp dựa hoàn toàn trên so sánh đạt `O(n)` trong trường hợp xấu nhất cho mọi đầu vào phân biệt. Các thuật toán như counting sort hoặc radix sort có thể đạt thời gian tuyến tính theo những tham số khác, vì chúng khai thác cấu trúc miền giá trị và không tuân theo mô hình so sánh thuần túy.

## 9. Cận dưới theo kích thước đầu ra

Một nguồn cận dưới đơn giản khác là kích thước đầu ra. Nếu bài toán yêu cầu xuất ra `n` phần tử, chỉ riêng việc ghi các phần tử đó đã cần ít nhất `n` thao tác ghi trong mô hình mỗi lần ghi một phần tử có chi phí hằng số.

Do đó, mọi thuật toán xuất đầy đủ một danh sách gồm `n` phần tử có cận dưới thời gian `Ω(n)` theo mô hình này. Nếu mỗi phần tử đầu ra có `b` bit và cần ghi toàn bộ biểu diễn, cận dưới theo số bit đầu ra có thể là `Ω(nb)` bit được ghi.

Cận dưới theo đầu ra hữu ích vì không cần phân tích chi tiết cách thuật toán tìm ra kết quả. Tuy nhiên, phải xác định chính xác đầu ra bắt buộc: nếu bài toán chỉ yêu cầu trả về một chỉ số hoặc một tham chiếu đến dữ liệu đã lưu, lập luận dựa trên việc xuất toàn bộ `n` phần tử không áp dụng.

## 10. Cận dưới có phụ thuộc trường hợp phân tích không?

Có. Một thuật toán có thể có các hàm chi phí khác nhau cho trường hợp tốt nhất, xấu nhất và trung bình. Cận dưới phải gắn với đúng hàm đang xét.

Ví dụ, tìm kiếm tuyến tính trong danh sách:

- Trường hợp tốt nhất: nếu `x` ở vị trí đầu tiên, chỉ cần một phép so sánh, nên chi phí là `Θ(1)`.
- Trường hợp xấu nhất: nếu `x` ở cuối hoặc không có trong danh sách, cần tối đa `n` phép so sánh, nên chi phí là `Θ(n)`.
- Trường hợp trung bình: nếu `x` chắc chắn có mặt và vị trí của nó phân bố đều, số phép so sánh kỳ vọng là `(n+1)/2`, nên chi phí là `Θ(n)`.

Không được dùng cận dưới của trường hợp xấu nhất để kết luận rằng mọi lần chạy đều tốn ít nhất `Ω(n)`. Một đầu vào thuận lợi có thể làm thuật toán kết thúc sớm. Tương tự, một cận dưới trung bình cần nêu rõ phân phối xác suất hoặc cách chọn đầu vào.

Với thuật toán ngẫu nhiên, cần xác định đang xét chi phí kỳ vọng theo ngẫu nhiên nội bộ, cận với xác suất cao hay cận trong trường hợp xấu nhất trên mọi kết quả ngẫu nhiên. Các phát biểu này không thể thay thế cho nhau.

## 11. Những lỗi thường gặp khi dùng Ω

- **Coi Ω là ký hiệu của trường hợp tốt nhất:** `Ω` biểu thị cận dưới của một hàm đã chọn; hàm đó có thể là thời gian xấu nhất, trung bình hoặc tốt nhất.
- **Cho rằng Ω phải là cận chặt:** `n²` thuộc `Ω(n)` nhưng cận này không chặt. Muốn kết luận `Θ(n)`, cần cả cận trên `O(n)`.
- **Bỏ qua hằng số và ngưỡng:** chứng minh cần tồn tại `c > 0` và `n₀`, sao cho bất đẳng thức đúng với mọi `n ≥ n₀`.
- **Không nêu mô hình tính toán:** cận dưới cho sắp xếp so sánh không tự động áp dụng cho thuật toán khai thác miền giá trị.
- **Nhầm cận dưới thuật toán với cận dưới bài toán:** một thuật toán cụ thể chậm không chứng minh rằng mọi thuật toán đều phải chậm như vậy.
- **Không nêu phân phối đầu vào:** cận dưới trung bình hoặc kỳ vọng chỉ có ý nghĩa khi giả định xác suất được xác định.

Khi phát biểu một cận dưới, hãy ghi rõ hàm chi phí, tham số kích thước, trường hợp phân tích và mô hình tính toán. Sau đó chỉ ra phần công việc bắt buộc hoặc lập luận toán học bảo đảm bất đẳng thức. Một cận dưới được chứng minh đúng giúp nhận biết giới hạn không thể vượt qua trong phạm vi giả định, từ đó tập trung tối ưu vào những phần còn có thể cải thiện.
