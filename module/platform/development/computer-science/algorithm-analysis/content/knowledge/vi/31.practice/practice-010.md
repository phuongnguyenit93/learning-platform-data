# Dựng phản ví dụ cho một kết luận cận trên hoặc cận dưới sai

Phản ví dụ là một cách kiểm tra xem một phát biểu về độ phức tạp có thực sự đúng hay không. Tuy nhiên, trong phân tích tiệm cận, một đầu vào nhỏ chạy chậm hoặc nhanh bất thường thường chưa đủ để bác bỏ một cận. Các hằng số và ngưỡng `n₀` có thể hấp thụ mọi ngoại lệ hữu hạn; muốn bác bỏ một phát biểu `O` hoặc `Ω`, ta cần một họ kích thước tăng không giới hạn và một lập luận về tỷ số giữa hàm chi phí với hàm được nêu.

Phản ví dụ cũng phải khớp đúng loại bảo đảm. Một đầu vào dễ không bác bỏ cận dưới worst-case; một lần chạy ngẫu nhiên rất chậm không bác bỏ cận thời gian kỳ vọng; một thuật toán nhanh ngoài mô hình so sánh không bác bỏ cận dưới dành riêng cho comparison sort.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, bài thực hành này giúp kiểm tra phát biểu cận trên và cận dưới bằng định nghĩa hình thức, họ đầu vào và mô hình tính toán. Ta sẽ xây dựng phản ví dụ cho các phát biểu sai, phân biệt worst-case với best/average/expected-case, và kiểm tra các lỗi thường gặp khi dùng ký hiệu tiệm cận.

## 1. Định nghĩa hình thức của O và Ω

Với hai hàm không âm `f(n)` và `g(n)`, phát biểu `f(n)=O(g(n))` có nghĩa là tồn tại các hằng số `c>0` và `n₀` sao cho:

`f(n) ≤ c·g(n)` với mọi `n ≥ n₀`.

Điều kiện quan trọng là bất đẳng thức phải đúng từ một ngưỡng trở đi. Không cần đúng với mọi `n` nhỏ.

Tương tự, `f(n)=Ω(g(n))` có nghĩa là tồn tại `c>0` và `n₀` sao cho:

`f(n) ≥ c·g(n)` với mọi `n ≥ n₀`.

`O` là cận trên tiệm cận; `Ω` là cận dưới tiệm cận. `Θ(g(n))` đúng khi cả hai phát biểu đều đúng.

## 2. Điều kiện để bác bỏ một cận trên

Phủ định của `f(n)=O(g(n))` là: với mọi hằng số `c>0` và mọi ngưỡng `n₀`, tồn tại một `n≥n₀` sao cho:

`f(n) > c·g(n)`.

Nói cách khác, không có một hằng số cố định nào chặn được tỷ số `f(n)/g(n)` từ phía trên trên toàn bộ miền đủ lớn. Một cách thường dùng là tìm một dãy kích thước `n_k` tăng không giới hạn sao cho:

`f(n_k)/g(n_k) → ∞`.

Ví dụ, để bác bỏ phát biểu `n² = O(n log n)`, xét tỷ số:

`n²/(n log n) = n/log n`.

Tỷ số này tăng không giới hạn khi `n` tăng. Vì vậy không tồn tại hằng số `c` và ngưỡng `n₀` thỏa định nghĩa `O(n log n)`.

Chỉ tìm một giá trị `n` mà `f(n)>g(n)` không đủ. Một hằng số `c` lớn hơn có thể vẫn chặn được tỷ số ở mọi kích thước đủ lớn.

## 3. Điều kiện để bác bỏ một cận dưới

Phủ định của `f(n)=Ω(g(n))` là: với mọi hằng số `c>0` và mọi ngưỡng `n₀`, tồn tại một `n≥n₀` sao cho:

`f(n) < c·g(n)`.

Ta thường chứng minh điều này bằng một dãy kích thước `n_k` tăng không giới hạn mà:

`f(n_k)/g(n_k) → 0`.

Ví dụ, để bác bỏ phát biểu `n log n = Ω(n²)`, xét:

`(n log n)/n² = log n/n`.

Tỷ số tiến về 0 khi `n` tăng, nên không thể tồn tại một hằng số dương `c` làm cho `n log n ≥ c n²` với mọi `n` đủ lớn.

Ngược lại, phát biểu `n² = Ω(n)` là đúng. Việc `n²` tăng nhanh hơn `n` không làm mất cận dưới `Ω(n)`; một cận dưới có thể lỏng nhưng vẫn đúng.

## 4. Vì sao phải dùng một họ kích thước tăng không giới hạn?

Giả sử một thuật toán mất 100 giây ở `n=10` dù một mô hình đơn giản dự đoán chỉ 1 giây. Điều này không bác bỏ cận `O(n)` hoặc `O(n log n)`: hằng số ẩn có thể lớn, và ngưỡng `n₀` có thể nằm xa hơn.

Phản ví dụ tiệm cận phải tồn tại ở kích thước lớn tùy ý. Ta thường định nghĩa một họ đầu vào `x_n` sao cho `|x_n|=n` và phân tích `T(x_n)` khi `n` tăng.

Để bác bỏ cận trên worst-case, cần họ đầu vào khiến chi phí lớn hơn mọi bội hằng số của hàm được tuyên bố. Để bác bỏ cận dưới worst-case, cần chứng minh cận trên nhỏ hơn cho mọi đầu vào đủ lớn, chứ không chỉ đưa ra một họ đầu vào dễ.

## 5. Phản ví dụ cho phát biểu cận trên sai

Xét phát biểu: thuật toán dùng hai vòng lặp lồng nhau nhưng có thời gian `O(n)`.

```python
def count_pairs(n):
    count = 0
    for i in range(n):
        for j in range(i + 1, n):
            count += 1
    return count
```

Số lần thực hiện thân vòng lặp là:

`(n-1) + (n-2) + ... + 1 = n(n-1)/2`.

Do đó `T(n)=Θ(n²)`. Tỷ số `T(n)/n` tăng theo `n`, nên không thể có `T(n)=O(n)`. Họ đầu vào ở đây là mọi giá trị `n` tăng không giới hạn; số phép toán được đếm trực tiếp.

## 6. Phản ví dụ cho phát biểu cận dưới sai

Xét phát biểu: mọi thuật toán sắp xếp đều cần `Ω(n²)` phép so sánh.

Merge sort là một thuật toán sắp xếp dựa trên so sánh có thời gian `O(n log n)` trong trường hợp xấu nhất. Vì:

`(n log n)/n² = log n/n → 0`,

nên merge sort không thể có cận dưới `Ω(n²)`. Một thuật toán cụ thể có cận trên `o(n²)` là phản ví dụ cho tuyên bố rằng mọi thuật toán trong lớp đều phải tốn ít nhất bậc hai.


## 7. Cận dưới phụ thuộc mô hình tính toán

Một phát biểu cận dưới chỉ đúng trong mô hình mà nó được chứng minh. Ví dụ, cận `Ω(n log n)` cho sắp xếp dựa trên so sánh không áp dụng cho mọi thuật toán sắp xếp.

Với khóa số nguyên có độ rộng cố định, Radix sort có thể xử lý mỗi chữ số trong một lượt và dùng số lượt cố định theo độ rộng khóa. Trong word-RAM với độ rộng từ máy cố định, thuật toán có thể đạt thời gian `O(n)`.

Đây là phản ví dụ cho phát biểu rộng rằng mọi thuật toán sắp xếp đều cần `Ω(n log n)`. Nó không bác bỏ cận dưới trong mô hình comparison sort, vì Radix sort khai thác biểu diễn chữ số thay vì chỉ hỏi kết quả so sánh hai khóa.

## 8. Phân biệt worst-case, best-case, average-case và expected-case

Trước khi dựng phản ví dụ, phải xác định `T(n)` đang đại diện cho đại lượng nào:

- **Worst-case:** chi phí lớn nhất trên mọi đầu vào kích thước `n`.
- **Best-case:** chi phí nhỏ nhất trên các đầu vào kích thước `n`.
- **Average-case:** chi phí trung bình theo một phân phối đầu vào đã nêu.
- **Expected-case của thuật toán ngẫu nhiên:** kỳ vọng theo các lựa chọn ngẫu nhiên của thuật toán; có thể giữ đầu vào cố định hoặc lấy kỳ vọng đồng thời trên đầu vào.

Một đầu vào dễ chỉ chứng minh rằng best-case có thể nhỏ. Nó không bác bỏ cận dưới worst-case. Tương tự, một đầu vào xấu không bác bỏ cận thời gian kỳ vọng nếu nó chỉ xảy ra với xác suất rất nhỏ.

Ví dụ, QuickSort có thể chạy `Θ(n²)` trên một chuỗi lựa chọn pivot bất lợi, nhưng thời gian kỳ vọng khi chọn pivot đều ngẫu nhiên là `Θ(n log n)` với đầu vào cố định có khóa phân biệt. Một lần chạy xấu không bác bỏ cận kỳ vọng.

## 9. Bài tập kiểm tra phát biểu bằng tỷ số

Với mỗi cặp hàm, hãy tính tỷ số và xác định phát biểu nào đúng:

| Phát biểu | Tỷ số | Kết luận |
|---|---|---|
| `n = O(n²)` | `n/n² = 1/n → 0` | Đúng |
| `n² = O(n)` | `n²/n = n → ∞` | Sai |
| `n log n = Ω(n)` | `(n log n)/n = log n → ∞` | Đúng |
| `n log n = Ω(n²)` | `(n log n)/n² = log n/n → 0` | Sai |
| `n² = Ω(n log n)` | `n²/(n log n) = n/log n → ∞` | Đúng |

Bảng này cũng cho thấy một hàm có thể đồng thời thỏa nhiều cận lỏng. Ví dụ `n²=Ω(n)` và `n²=Ω(n log n)` đều đúng; việc có một cận dưới chặt hơn không làm cận dưới yếu hơn trở thành sai.

## 10. Các lỗi thường gặp khi dựng phản ví dụ

**Dùng một kích thước hữu hạn.** Ngoại lệ ở một số giá trị nhỏ có thể được hấp thụ bởi hằng số và ngưỡng `n₀`.

**Không xác định hàm chi phí.** Cần nói rõ đang đếm phép so sánh, truy cập RAM, bit operations, I/O hay thời gian thực.

**Nhầm cận trên lỏng với cận trên sai.** `n=O(n²)` là đúng dù `n²` không phải cận chặt.

**Dùng một đầu vào dễ để bác bỏ cận dưới worst-case.** Worst-case lấy cực đại trên mọi đầu vào kích thước `n`; một trường hợp dễ không làm giảm cực đại đó.

**Dùng một lần chạy ngẫu nhiên để bác bỏ kỳ vọng.** Expected-case là kỳ vọng trên phân phối, không phải chi phí của một lần chạy riêng lẻ.

**Bỏ qua mô hình.** Cận trong comparison model không tự động áp dụng cho word-RAM, bit model hoặc external-memory model.

**Không giữ cùng tham số đầu vào.** Khi so sánh hai hàm, cần dùng cùng định nghĩa `n` và cùng miền kích thước.

## 11. Quy trình dựng và kiểm tra phản ví dụ

Khi gặp một phát biểu cận trên hoặc cận dưới đáng nghi, hãy thực hiện:

1. **Viết lại phát biểu bằng lượng từ:** xác định hằng số, ngưỡng `n₀` và điều kiện phải đúng với mọi `n` đủ lớn.
2. **Xác định hàm chi phí:** worst-case, best-case, average-case hay expected-case; đếm loại tài nguyên nào.
3. **Xác định mô hình:** comparison, RAM, bit, I/O hoặc mô hình khác.
4. **Tìm tỷ số:** xét `T(n)/g(n)` hoặc hai hàm được so sánh.
5. **Chọn hướng phản ví dụ:** để bác bỏ `O`, tìm dãy tỷ số tăng không giới hạn; để bác bỏ `Ω`, tìm dãy tỷ số tiến về 0.
6. **Dựng họ đầu vào:** mô tả `x_n` cho mọi kích thước tăng không giới hạn và chứng minh chi phí tương ứng.
7. **Kiểm tra lượng từ:** bảo đảm phản ví dụ hoạt động với mọi hằng số và mọi ngưỡng được giả định.
8. **Kiểm tra trường hợp ngẫu nhiên:** nếu có ngẫu nhiên, tính kỳ vọng hoặc xác suất theo đúng mô hình thay vì chọn một lần chạy thuận tiện.
9. **Phát biểu kết luận chính xác:** nói rõ cận nào sai, cận nào vẫn đúng và trong mô hình nào.

Phản ví dụ tiệm cận phải bác bỏ được lượng từ của định nghĩa, không chỉ cho thấy một trường hợp hữu hạn bất thường. Với cận trên, cần một họ kích thước làm tỷ số chi phí trên hàm đề xuất không bị chặn; với cận dưới, cần một họ làm tỷ số đó tiến về 0. Luôn xác định đúng worst-case, average-case, expected-case và mô hình tính toán trước khi kết luận.
