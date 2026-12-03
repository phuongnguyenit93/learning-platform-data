# Vì sao Big Ω không đồng nghĩa với trường hợp tốt nhất

Khi đọc tài liệu phân tích thuật toán, ta thường gặp cách nói “độ phức tạp `Ω(n)` là trường hợp tốt nhất”. Cách hiểu này không chính xác. Ký hiệu Big Omega (`Ω`) mô tả một cận dưới tiệm cận của một hàm chi phí. Nó không tự xác định hàm đó là chi phí trong trường hợp tốt nhất, xấu nhất hay trung bình.

Trường hợp tốt nhất, xấu nhất và trung bình là những cách xác định hàm chi phí từ các đầu vào có cùng kích thước. Còn `O`, `Ω` và `Θ` mô tả quan hệ tăng trưởng giữa các hàm. Hai nhóm khái niệm trả lời hai câu hỏi khác nhau: ta đang xét loại đầu vào nào, và hàm chi phí tăng ít nhất, nhiều nhất hay đúng cùng bậc với hàm tham chiếu ra sao.

Trong mô-đun `COMPUTER_SCIENCE_ALGORITHM_ANALYSIS`, người học dùng ký pháp tiệm cận để đánh giá thời gian và bộ nhớ theo quy mô đầu vào. Hiểu đúng sự khác biệt này giúp phát biểu cận dưới chính xác, tránh nhầm lẫn khi so sánh thuật toán và khi đọc các kết quả phân tích độ phức tạp.

## 1. Hai câu hỏi độc lập

Khi phân tích một thuật toán, cần tách hai bước.

**Bước thứ nhất: xác định hàm chi phí đang xét.** Với mỗi kích thước `n`, ta có thể lấy chi phí nhỏ nhất trên mọi đầu vào kích thước `n` (trường hợp tốt nhất), lớn nhất (trường hợp xấu nhất), hoặc kỳ vọng theo một phân phối đầu vào (trường hợp trung bình). Kết quả là các hàm khác nhau.

**Bước thứ hai: mô tả tốc độ tăng của hàm đó.** Ta dùng `O` cho cận trên, `Ω` cho cận dưới và `Θ` cho cận chặt. Các ký hiệu này có thể áp dụng cho bất kỳ hàm chi phí nào vừa xác định.

| Câu hỏi | Khái niệm trả lời |
|---|---|
| Đầu vào nào được dùng để xác định chi phí? | Trường hợp tốt nhất, xấu nhất hoặc trung bình |
| Hàm chi phí tăng trưởng ra sao? | `O`, `Ω` hoặc `Θ` |

Do đó, `Ω` không phải tên gọi khác của trường hợp tốt nhất. Ta có thể nói về cận `Ω` của thời gian tốt nhất, cận `Ω` của thời gian xấu nhất, hoặc cận `Ω` của thời gian trung bình. Cần nêu rõ hàm chi phí đi cùng ký hiệu.

## 2. Định nghĩa Big Omega

Cho hai hàm không âm `f(n)` và `g(n)`, trong đó `g(n)` dương khi `n` đủ lớn. Ta nói:

\[
f(n) \in \Omega(g(n))
\]

nếu tồn tại hằng số `c > 0` và số nguyên `n₀` sao cho:

\[
f(n) \geq c\,g(n) \quad \text{với mọi } n \geq n_0
\]

Nghĩa là từ một kích thước đủ lớn trở đi, `f(n)` không nhỏ hơn một hằng số dương nhân với `g(n)`. Định nghĩa này chỉ nói về quan hệ giữa hai hàm. Nó không đề cập đầu vào nào thuận lợi hay bất lợi.

Ví dụ, nếu `f(n) = 5n + 3`, thì với mọi `n ≥ 1`:

\[
5n + 3 \geq 5n
\]

Chọn `c = 5`, `n₀ = 1`, ta có `f(n) ∈ Ω(n)`. Đây là kết luận về hàm `f`, không phải kết luận rằng `f` là trường hợp tốt nhất hay xấu nhất.

## 3. Trường hợp tốt nhất, xấu nhất và trung bình tạo ra các hàm nào?

Gọi `C_A(x)` là chi phí khi thuật toán `A` chạy trên đầu vào cụ thể `x`. Xét tất cả đầu vào hợp lệ có kích thước `n`:

- **Chi phí tốt nhất:**

  \[
  T_{best}(n) = \min_{|x|=n} C_A(x)
  \]

- **Chi phí xấu nhất:**

  \[
  T_{worst}(n) = \max_{|x|=n} C_A(x)
  \]

- **Chi phí trung bình:** là kỳ vọng của `C_A(x)` theo một phân phối xác suất đã xác định trên các đầu vào kích thước `n`:

  \[
  T_{avg}(n) = \mathbb{E}[C_A(X)]
  \]

Ba hàm này có thể có tốc độ tăng khác nhau. Sau khi xác định hàm nào cần phân tích, ta mới phát biểu nó thuộc `O`, `Ω` hay `Θ` của một hàm tham chiếu.

Ví dụ, phát biểu `T_best(n) ∈ Ω(1)` là một cận dưới cho chi phí tốt nhất. Phát biểu `T_worst(n) ∈ Ω(n)` là một cận dưới cho chi phí xấu nhất. Cả hai đều dùng Big Omega, nhưng mô tả hai hàm khác nhau.

## 4. Ví dụ: tìm kiếm tuyến tính

Xét thuật toán tìm một giá trị `x` trong danh sách `A` gồm `n` phần tử. Thuật toán kiểm tra lần lượt từ đầu danh sách và dừng khi tìm thấy giá trị hoặc đã kiểm tra hết.

```python
def linear_search(A, x):
    for i, value in enumerate(A):
        if value == x:
            return i
    return -1
```

Chọn số phép so sánh `value == x` làm đơn vị chi phí. Tùy vị trí của `x`, số phép so sánh thay đổi:

| Tình huống | Số phép so sánh | Hàm chi phí | Ký hiệu chặt |
|---|---:|---|---|
| `x` ở phần tử đầu tiên | 1 | `T_best(n) = 1` | `Θ(1)` |
| `x` ở phần tử cuối hoặc không xuất hiện | `n` | `T_worst(n) = n` | `Θ(n)` |
| `x` chắc chắn xuất hiện, vị trí đều nhau | Trung bình `(n+1)/2` | `T_avg(n) = (n+1)/2` | `Θ(n)` |

Từ bảng này, ta có các phát biểu:

\[
T_{best}(n) \in \Omega(1)
\]

\[
T_{worst}(n) \in \Omega(n)
\]

\[
T_{avg}(n) \in \Omega(n)
\]

Như vậy, `Ω(1)` mô tả cận dưới của hàm chi phí tốt nhất trong ví dụ này, còn `Ω(n)` có thể mô tả cận dưới của hàm chi phí xấu nhất hoặc trung bình. Big Omega không quyết định trường hợp phân tích; tên hàm `T_best`, `T_worst` hay `T_avg` mới cho biết điều đó.

Lưu ý rằng `T_worst(n) ∈ Ω(1)` cũng đúng, nhưng rất yếu vì cận `Ω(n)` cung cấp nhiều thông tin hơn. Một hàm có thể thuộc nhiều lớp `Ω` cùng lúc; khi phân tích, ta thường muốn tìm cận dưới hữu ích nhất có thể chứng minh.

## 5. Vì sao gọi Ω là “trường hợp tốt nhất” gây sai lệch?

Nếu hiểu `Ω(n)` là trường hợp tốt nhất, ta có thể đọc sai phát biểu “thời gian xấu nhất là `Ω(n log n)`” thành “thời gian tốt nhất là `n log n`”. Hai điều đó không tương đương.

Ví dụ, với một thuật toán có:

\[
T_{best}(n) = n
\qquad\text{và}\qquad
T_{worst}(n) = n^2
\]

ta có:

\[
T_{best}(n) \in \Theta(n), \quad
T_{worst}(n) \in \Theta(n^2)
\]

Do đó, `T_worst(n) ∈ Ω(n²)` là phát biểu về hàm chi phí xấu nhất. Nó không cho biết chi phí tốt nhất là bao nhiêu. Muốn biết trường hợp tốt nhất, cần xác định và phân tích riêng `T_best(n)`.

Ngược lại, nếu một thuật toán cần quét toàn bộ dữ liệu trong mọi đầu vào hợp lệ, ta có thể chứng minh `T_best(n) ∈ Ω(n)`. Khi đó ngay cả đầu vào thuận lợi nhất cũng cần ít nhất tuyến tính thao tác. Đây vẫn là cận dưới, nhưng lần này nó được áp dụng cho hàm chi phí tốt nhất.

## 6. Big O cũng không đồng nghĩa với trường hợp xấu nhất

Một nhầm lẫn tương tự là cho rằng `O` luôn chỉ trường hợp xấu nhất. Thực tế, `O` cũng là một ký hiệu cận trên có thể áp dụng cho bất kỳ hàm chi phí nào.

Với tìm kiếm tuyến tính:

- `T_best(n) ∈ O(1)` là cận trên cho trường hợp tốt nhất.
- `T_worst(n) ∈ O(n)` là cận trên cho trường hợp xấu nhất.
- `T_avg(n) ∈ O(n)` là cận trên cho trường hợp trung bình theo phân phối đã nêu.

Tương tự, `Θ` cũng không chỉ dành cho trường hợp trung bình hoặc một loại trường hợp cụ thể. `Θ` cho biết cận trên và cận dưới cùng bậc của hàm được phân tích.

| Ký hiệu | Ý nghĩa | Không tự cho biết |
|---|---|---|
| `O(g(n))` | Cận trên tiệm cận | Trường hợp xấu nhất |
| `Ω(g(n))` | Cận dưới tiệm cận | Trường hợp tốt nhất |
| `Θ(g(n))` | Cận chặt tiệm cận | Trường hợp trung bình |

Muốn biết trường hợp phân tích, phải đọc tên hàm chi phí hoặc phần giả định đi kèm phát biểu.

## 7. Cận dưới của một hàm khác với cận dưới của bài toán

Phát biểu `T_A(n) ∈ Ω(g(n))` có thể chỉ nói về chi phí của thuật toán `A`. Nó không tự động chứng minh rằng mọi thuật toán giải bài toán đều cần ít nhất `g(n)` tài nguyên.

**Cận dưới của thuật toán**: giới hạn chi phí của một thuật toán cụ thể. Ví dụ, thuật toán duyệt tuần tự danh sách có thể cần `Ω(n)` phép kiểm tra trong trường hợp xấu nhất.

**Cận dưới của bài toán**: giới hạn áp dụng cho mọi thuật toán trong một mô hình tính toán xác định. Ví dụ, trong mô hình so sánh, mọi thuật toán sắp xếp `n` phần tử phân biệt đều cần `Ω(n log n)` phép so sánh trong trường hợp xấu nhất.

Để chứng minh cận dưới của bài toán, cần lập luận rằng bất kỳ thuật toán hợp lệ nào trong mô hình cũng phải thực hiện ít nhất lượng công việc đó. Chỉ phân tích một thuật toán cụ thể là chưa đủ.

## 8. Cận dưới phải gắn với mô hình và giả định

Một cận dưới có thể đúng trong mô hình này nhưng không đúng trong mô hình khác. Cận `Ω(n log n)` cho sắp xếp dựa trên so sánh xuất phát từ việc thuật toán phải phân biệt `n!` thứ tự đầu vào. Nếu thuật toán được phép khai thác miền khóa nguyên nhỏ, nó có thể dùng counting sort và đạt thời gian tuyến tính theo `n + R`, trong đó `R` là kích thước miền giá trị.

Khi phát biểu một cận dưới, cần ghi rõ:

1. **Đại lượng:** số phép so sánh, thời gian, bộ nhớ, số lần đọc ghi hay số bit.
2. **Hàm chi phí:** tốt nhất, xấu nhất, trung bình hay kỳ vọng theo ngẫu nhiên nội bộ.
3. **Mô hình tính toán:** so sánh, RAM, bit, I/O hoặc mô hình khác.
4. **Điều kiện đầu vào:** dữ liệu đã sắp xếp, miền giá trị bị giới hạn, phân phối xác suất hay cấu trúc bổ sung.
5. **Đối tượng được giới hạn:** một thuật toán cụ thể hay mọi thuật toán giải bài toán.

Nếu thiếu các thông tin này, phát biểu có thể đúng về mặt ký hiệu nhưng dễ bị hiểu rộng hơn phạm vi mà chứng minh cho phép.

## 9. Cách đọc một phát biểu độ phức tạp

Khi gặp câu như “thuật toán có cận dưới `Ω(n)`”, hãy kiểm tra lần lượt:

- `T(n)` trong câu đang được hiểu là hàm nào?
- `n` đo kích thước đầu vào nào?
- Đây là cận dưới cho một thuật toán hay cho toàn bộ bài toán?
- Cận dưới đang nói về trường hợp nào và theo mô hình gì?
- Có cận trên đi kèm để kết luận `Θ(n)` hay không?

Ví dụ, câu “thời gian xấu nhất của thuật toán là `Ω(n)`” có nghĩa hàm thời gian xấu nhất thuộc lớp `Ω(n)`. Câu “thời gian tốt nhất là `Θ(1)`” có nghĩa hàm thời gian tốt nhất có cận trên và cận dưới hằng số. Cả hai phát biểu đều dùng ký hiệu tiệm cận chính xác với hàm được nêu.

## 10. Những lỗi thường gặp

- **Đồng nhất `Ω` với best case:** `Ω` chỉ là cận dưới; nó có thể mô tả best, worst hoặc average case.
- **Đồng nhất `O` với worst case:** `O` cũng chỉ là cận trên và có thể áp dụng cho mọi hàm chi phí.
- **Bỏ tên hàm chi phí:** viết `Ω(n)` mà không nói đang xét `T_best`, `T_worst` hay `T_avg` dễ gây hiểu nhầm.
- **Dùng cận của một thuật toán để kết luận cho cả bài toán:** cận dưới bài toán cần áp dụng cho mọi thuật toán trong mô hình đã nêu.
- **Quên phân phối xác suất:** cận trung bình cần giả định về cách chọn đầu vào; kỳ vọng của thuật toán ngẫu nhiên còn cần xác định nguồn ngẫu nhiên.
- **Kết luận `Θ` chỉ từ `Ω`:** muốn có cận chặt cần chứng minh thêm cận trên cùng bậc.

Hãy nhớ tách câu hỏi “đang xét loại đầu vào nào?” khỏi câu hỏi “hàm chi phí có cận trên hay cận dưới nào?”. Trường hợp tốt nhất, xấu nhất và trung bình xác định hàm cần phân tích; `O`, `Ω` và `Θ` mô tả tốc độ tăng của hàm đó. Khi giữ hai bước này riêng biệt, các phát biểu về độ phức tạp sẽ rõ ràng và chính xác hơn.
