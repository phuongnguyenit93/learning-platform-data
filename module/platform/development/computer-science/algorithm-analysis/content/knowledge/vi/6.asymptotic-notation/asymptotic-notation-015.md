# Cận trên đúng nhưng lỏng và cách tìm cận Θ

Một thuật toán có thể có nhiều cận trên Big-O cùng đúng. Chẳng hạn, nếu thời gian chạy là `3n+2`, ta có thể nói thời gian là `O(n)`, `O(n²)` hoặc `O(n³)`. Các phát biểu sau vẫn đúng, nhưng `O(n²)` và `O(n³)` không mô tả sát tốc độ tăng trưởng của hàm chi phí. Khi muốn diễn tả đúng bậc tăng trưởng, ta tìm một **cận chặt** bằng ký pháp `Θ`.

Trong module `COMPUTER_SCIENCE_ALGORITHM_ANALYSIS`, ta dùng ký pháp tiệm cận để mô tả thời gian và bộ nhớ theo kích thước đầu vào, kết hợp phân tích vòng lặp, hệ thức truy hồi và chứng minh tính đúng đắn. Bài học này giải thích vì sao một cận trên có thể đúng nhưng lỏng, cách nhận ra cận chặt hơn và cách chứng minh cận `Θ` bằng cách ghép cận trên với cận dưới.

## 1. Cận trên đúng nhưng lỏng là gì?

Theo định nghĩa, `f(n)=O(g(n))` nếu tồn tại các hằng số `c>0` và `n₀` sao cho:

\[
0\le f(n)\le c g(n),\qquad \forall n\ge n_0.
\]

Điều kiện này chỉ yêu cầu `g(n)` chặn phía trên hàm `f(n)` từ một ngưỡng trở đi. Nó không yêu cầu `g(n)` phải có tốc độ tăng trưởng sát với `f(n)`.

Ví dụ, với `f(n)=3n+2`, khi `n≥1`:

\[
3n+2\le5n.
\]

Do đó `f(n)=O(n)`. Vì `n≤n²` với `n≥1`, ta cũng có:

\[
3n+2\le5n\le5n^2,
\]

nên `f(n)=O(n²)`. Cả hai cận đều đúng, nhưng `O(n²)` lỏng hơn vì hàm tham chiếu tăng nhanh hơn mức cần thiết.

Một cận trên thường được gọi là **lỏng** (*loose upper bound*) khi tồn tại một cận trên khác có tốc độ tăng trưởng thấp hơn và vẫn chặn được hàm. Cận càng lỏng thì càng ít thông tin về tốc độ tăng trưởng thực sự.

## 2. Vì sao Big-O có thể lỏng?

Có một số nguyên nhân thường gặp:

1. **Chọn hàm tham chiếu quá lớn:** Một hàm tuyến tính có thể bị chặn bởi hàm bậc hai, bậc ba hoặc hàm mũ, nhưng các cận đó không sát.
2. **Chỉ dùng một cận trung gian:** Khi phân tích vòng lặp, ta có thể thay số lần lặp thực tế bằng số lần tối đa quá rộng.
3. **Bỏ qua cấu trúc dữ liệu hoặc điều kiện đầu vào:** Một phân tích tổng quát có thể dùng cận an toàn cho mọi trường hợp, dù thuật toán có hành vi tốt hơn trên miền đang xét.
4. **Chỉ chứng minh cận trên:** Chứng minh `O(g(n))` không tự động cho biết có bao nhiêu công việc tối thiểu phải thực hiện.
5. **Cộng cận quá thô:** Dùng `O(a(n))+O(b(n))=O(a(n)+b(n))` vẫn đúng, nhưng nếu một số hạng luôn bị số hạng khác chi phối thì có thể rút gọn thành cận chặt hơn.

Một cận lỏng không phải là một chứng minh sai. Nó chỉ trả lời một câu hỏi yếu hơn. Nếu mục tiêu là bảo đảm an toàn, một cận trên rộng đôi khi vẫn hữu ích; nếu mục tiêu là mô tả tốc độ tăng trưởng, ta nên tìm cận chặt hơn.

## 3. Cận chặt Θ kết hợp hai phía

Theo định nghĩa, `f(n)=Θ(g(n))` nếu tồn tại các hằng số `c₁,c₂>0` và `n₀` sao cho:

\[
0\le c_1g(n)\le f(n)\le c_2g(n),
\qquad \forall n\ge n_0.
\]

Vì vậy, để chứng minh `Θ(g(n))`, cần chứng minh đồng thời:

- `f(n)=O(g(n))`: cận trên.
- `f(n)=Ω(g(n))`: cận dưới.

Nếu cả hai cùng đúng, `g(n)` mô tả đúng bậc tăng trưởng của `f(n)`. Các hằng số và ngưỡng trong hai chứng minh có thể khác nhau; ta chọn ngưỡng chung bằng giá trị lớn hơn.

### 3.1. Ví dụ: từ cận trên lỏng đến cận chặt

Xét:

\[
f(n)=3n+2.
\]

Ta đã biết `f(n)=O(n)`, và cũng có thể chứng minh `f(n)=O(n²)`. Để tìm cận chặt, ta chứng minh thêm cận dưới. Với `n≥1`:

\[
3n\le3n+2\le5n.
\]

Chọn `c₁=3`, `c₂=5`, `n₀=1`. Suy ra:

\[
3n+2=\Theta(n).
\]

Vậy `O(n²)` là một cận trên đúng nhưng lỏng; `Θ(n)` là cận chặt.

### 3.2. Quan hệ giữa các ký pháp

Nếu `f(n)=Θ(g(n))`, thì đồng thời `f(n)=O(g(n))` và `f(n)=Ω(g(n))`. Chiều ngược lại cũng đúng: nếu hai cận cùng bậc đều được chứng minh, ta có `Θ`.

Không nên hiểu `Θ` là “một giá trị thời gian chính xác”. `Θ(n²)` vẫn cho phép nhiều hàm cụ thể khác nhau, chẳng hạn `2n²+3n`, `100n²+7` hoặc `n²/4+n`. Chúng khác nhau về hằng số và các số hạng thấp, nhưng cùng bậc tăng trưởng.

## 4. Quy trình tìm cận Θ

Khi đã có một cận trên nhưng nghi ngờ nó lỏng, có thể làm theo quy trình:

1. **Viết rõ hàm chi phí:** Xác định `T(n)` đang đếm số phép so sánh, phép gán, lần truy cập hay tổng thời gian theo mô hình nào.
2. **Tìm cận trên sát hơn:** Giữ lại cấu trúc của vòng lặp hoặc phép chia bài toán; tránh thay mọi giới hạn bằng `n` nếu giới hạn thực tế nhỏ hơn.
3. **Tìm cận dưới:** Chỉ ra một lượng công việc tối thiểu mà thuật toán phải thực hiện với mọi đầu vào trong phạm vi đang xét, hoặc với một họ đầu vào dùng cho cận xấu nhất.
4. **Chọn cùng hàm tham chiếu:** Tìm `g(n)` sao cho cả hai phía đều là bội hằng số của `g(n)`.
5. **Nêu hằng số và ngưỡng:** Chứng minh các bất đẳng thức từ một `n₀` cụ thể trở đi.
6. **Kiểm tra phạm vi:** Xác nhận kết luận nói về trường hợp tốt nhất, xấu nhất, trung bình hay một họ đầu vào cụ thể.

Một cận dưới cần được chứng minh riêng. Không thể suy ra `Ω(g(n))` chỉ vì ta đã đếm được nhiều thao tác trong một ví dụ nhỏ, hoặc vì thuật toán có một vòng lặp chạy `g(n)` lần trong một số trường hợp không đại diện cho phạm vi đang phân tích.

## 5. Tìm cận Θ từ vòng lặp

Phân tích vòng lặp là nơi dễ thấy nhất sự khác biệt giữa cận trên lỏng và cận chặt.

### 5.1. Vòng lặp tuyến tính

```text
for i = 1 to n:
    process(i)
```

Nếu `process(i)` tốn `Θ(1)` cho mỗi lần gọi, phần thân được thực hiện đúng `n` lần. Do đó:

\[
T(n)=a n+b=\Theta(n),
\]

với các hằng số `a>0` và `b≥0` theo mô hình đếm đã chọn.

Ta cũng có thể phát biểu `T(n)=O(n²)` vì `n≤n²` với `n≥1`, nhưng đó là cận trên lỏng. Cận `Θ(n)` diễn tả chính xác bậc tăng trưởng.

### 5.2. Hai vòng lặp lồng nhau độc lập

```text
for i = 1 to n:
    for j = 1 to n:
        process(i, j)
```

Phần thân chạy đúng `n²` lần. Nếu mỗi lần tốn `Θ(1)` thì:

\[
T(n)=\Theta(n^2).
\]

Cận `O(n³)` vẫn đúng nhưng lỏng. Để chứng minh cận dưới `Ω(n²)`, chỉ cần nhận ra mọi cặp `(i,j)` trong miền `1≤i,j≤n` đều được xử lý; có chính xác `n²` cặp.

### 5.3. Vòng lặp tam giác

```text
for i = 1 to n:
    for j = 1 to i:
        process(i, j)
```

Số lần gọi là:

\[
T(n)=\sum_{i=1}^{n}i=\frac{n(n+1)}{2}.
\]

Với `n≥1`:

\[
\frac12n^2\le\frac{n(n+1)}2\le n^2.
\]

Do đó `T(n)=Θ(n²)`. Nếu chỉ chặn vòng lặp ngoài bằng `n` và vòng lặp trong cũng bằng `n`, ta vẫn có thể kết luận `O(n²)`, nhưng phải dùng tổng để thấy cận chặt và số lần thực hiện chính xác.

### 5.4. Vòng lặp giảm một nửa

```text
i = n
while i > 1:
    process(i)
    i = floor(i / 2)
```

Sau `k` lần lặp, giá trị của `i` xấp xỉ `n/2^k`. Vòng lặp dừng khi `n/2^k` không còn lớn hơn `1`, tức `k` có bậc `log₂ n`. Số lần lặp là `Θ(log n)`, không phải `Θ(n)`.

Một cận `O(n)` là đúng nhưng lỏng. Để chứng minh cận dưới, ta có thể xét số lần chia đôi cần thiết để giảm từ `n` xuống `1`: cần ít nhất một hằng số nhân với `log n` bước trong mô hình này.

## 6. Tìm cận Θ từ hàm chi phí đại số

Với biểu thức đã biết, việc tìm `Θ` thường là xác định số hạng chi phối và chứng minh nó chặn được toàn bộ biểu thức từ cả hai phía.

### 6.1. Đa thức có hệ số dương

Xét:

\[
T(n)=4n^3+7n^2+2n+9.
\]

Với `n≥1`, mọi số hạng đều không âm nên:

\[
4n^3\le T(n).
\]

Mặt khác, `n²≤n³`, `n≤n³` và `1≤n³`, do đó:

\[
T(n)\le(4+7+2+9)n^3=22n^3.
\]

Kết hợp:

\[
4n^3\le T(n)\le22n^3,
\]

nên `T(n)=Θ(n³)`. Có thể phát biểu `O(n⁴)` hoặc `O(2^n)` với miền `n` đủ lớn, nhưng đó là các cận trên lỏng hơn.

### 6.2. Biểu thức có số hạng âm

Xét:

\[
T(n)=n^2-100n+20.
\]

Không thể dùng ngay `T(n)≥n²` vì số hạng `-100n` làm biểu thức nhỏ hơn `n²`. Với `n≥200`, ta có `100n≤n²/2`; đồng thời `20≥0`. Vì vậy:

\[
T(n)=n^2-100n+20\ge\frac12n^2.
\]

Đối với cận trên, khi `n≥1`:

\[
T(n)\le n^2+20n^2=21n^2.
\]

Chọn ngưỡng chung `n₀=200`, suy ra `T(n)=Θ(n²)` trên miền đủ lớn. Ví dụ này cho thấy việc chọn ngưỡng là một phần của chứng minh cận chặt.

## 7. Tìm cận Θ từ hệ thức truy hồi

Với thuật toán đệ quy, ta thường tìm cận trên bằng cách giải hoặc chặn hệ thức truy hồi. Để có `Θ`, cần thêm cận dưới tương ứng.

### 7.1. Merge sort

Giả sử `n` là lũy thừa của `2`. Một mô hình thời gian của merge sort là:

\[
T(n)=2T(n/2)+cn,
\]

với `T(1)=d` và `c,d>0`.

Ở mỗi mức của cây đệ quy, tổng chi phí trộn là `cn`, vì có nhiều đoạn nhỏ nhưng tổng số phần tử được trộn ở mức đó vẫn là `n`. Cây có `log₂ n` mức trước khi đạt các bài toán kích thước `1`. Do đó, tổng chi phí ở các mức trong là `cn log₂ n`; chi phí lá là `dn`.

Vì vậy:

\[
T(n)=cn\log_2 n+dn=\Theta(n\log n).
\]

Một cận `O(n²)` vẫn đúng vì `n log n=O(n²)`, nhưng không phản ánh sát tốc độ tăng trưởng. Cận dưới đến từ việc mỗi mức cần tổng cộng `Θ(n)` công việc và có `Θ(log n)` mức trộn.

### 7.2. Đệ quy giảm một đơn vị

Xét:

\[
T(n)=T(n-1)+\Theta(1),\qquad T(1)=\Theta(1).
\]

Khai triển cho thấy có `n-1` bước giảm kích thước, mỗi bước thêm một lượng chi phí hằng số:

\[
T(n)=T(1)+\sum_{k=2}^{n}\Theta(1)=\Theta(n).
\]

Nếu chỉ biết `T(n)=O(n²)`, đó là cận trên hợp lệ nhưng có thể thu hẹp xuống `Θ(n)` bằng cách khai triển tổng và chứng minh cả hai phía.

## 8. Cận chặt phụ thuộc vào trường hợp phân tích

Một thuật toán không nhất thiết có cùng cận `Θ` cho mọi cách đo. Cần ghi rõ đang phân tích hàm nào.

Ví dụ, tìm kiếm tuyến tính trên mảng `n` phần tử:

| Trường hợp | Số phép so sánh | Cận chặt |
|---|---:|---|
| Tốt nhất, khóa ở đầu mảng | `1` | `Θ(1)` |
| Xấu nhất, khóa ở cuối hoặc không có | `n` | `Θ(n)` |
| Trung bình, vị trí xuất hiện phân bố đều và chắc chắn có khóa | `(n+1)/2` | `Θ(n)` |

Không có một đáp án `Θ` duy nhất nếu chưa xác định hàm chi phí. Phát biểu “tìm kiếm tuyến tính là `Θ(n)`” thường nói về thời gian xấu nhất hoặc trung bình theo phân phối đã nêu, không phải mọi lần chạy.

Tương tự, một thuật toán sắp xếp có thể có trường hợp tốt nhất `Θ(n)` nhưng trường hợp xấu nhất `Θ(n²)`. Việc tìm cận chặt phải gắn với đúng trường hợp đang phân tích.

## 9. Không phải lúc nào cũng tìm được Θ từ thông tin hiện có

Nếu ta chỉ biết `T(n)=O(n²)`, chưa thể kết luận `T(n)=Θ(n²)`. Hàm có thể là `n`, `n log n`, `n²` hoặc nhỏ hơn nữa. Cận trên không cung cấp đủ thông tin để xác định tốc độ tăng trưởng chính xác.

Để chứng minh `Θ(g(n))`, cần có một cận dưới `Ω(g(n))` cho cùng hàm và cùng miền phân tích. Nếu không tìm được cận dưới, hãy giữ kết luận ở mức `O(g(n))` hoặc tìm một cận trên tốt hơn dựa trên cấu trúc thuật toán.

Trong một số bài toán, có thể chứng minh cận dưới cho mọi thuật toán giải bài toán (cận dưới của bài toán), nhưng đó là phát biểu khác với cận dưới thời gian của một thuật toán cụ thể. Không được dùng cận dưới của một thuật toán để khẳng định mọi thuật toán đều cần lượng công việc đó, hoặc ngược lại.

## 10. Những sai lầm thường gặp

- **Cho rằng một cận Big-O là cận chặt:** `O(n³)` có thể đúng với thuật toán `Θ(n)`.
- **Suy ra `Ω` từ `O`:** Hai ký pháp mô tả hai phía khác nhau; phải có chứng minh riêng.
- **Bỏ qua số hạng chi phối:** Một cận trung gian có thể quá rộng nếu không rút gọn biểu thức.
- **Dùng cận của một trường hợp cho trường hợp khác:** Cận tốt nhất, xấu nhất và trung bình không thể hoán đổi tùy ý.
- **Chứng minh cận dưới bằng một ví dụ đơn lẻ:** Một đầu vào có nhiều thao tác không chứng minh cận dưới cho mọi đầu vào trong một hàm trường hợp.
- **Quên chi phí phần thân:** Đếm số lần lặp chỉ đủ khi biết chi phí mỗi lần lặp.
- **Bỏ số hạng âm mà không chọn ngưỡng:** Cần xác định từ khi nào bất đẳng thức mong muốn đúng.
- **Nhầm cận thuật toán với cận bài toán:** Một cận dưới cho một thuật toán không tự động là cận dưới cho mọi cách giải.

## 11. Quy trình tự kiểm tra

Trước khi công bố một kết luận `Θ`, hãy tự hỏi:

1. Hàm `T(n)` đang đo đại lượng gì và theo mô hình chi phí nào?
2. `n` biểu diễn kích thước đầu vào nào?
3. Đang xét trường hợp tốt nhất, xấu nhất, trung bình hay một họ đầu vào cụ thể?
4. Cận trên đã được chứng minh với hằng số và ngưỡng chưa?
5. Có lập luận độc lập cho cận dưới cùng bậc không?
6. Cả hai bất đẳng thức có đúng từ một ngưỡng chung trở đi không?
7. Nếu thuật toán đệ quy, hệ thức truy hồi đã tính đủ chi phí ở các mức và lá chưa?
8. Nếu dùng vòng lặp, số lần lặp và chi phí mỗi lần đã được tính riêng chưa?

## 12. Kết luận

Một cận `O(g(n))` chỉ khẳng định hàm chi phí không tăng nhanh hơn một bội hằng số của `g(n)` từ một ngưỡng trở đi. Cận đó có thể đúng nhưng lỏng nếu tồn tại một hàm tăng trưởng thấp hơn vẫn chặn được chi phí. Cận `Θ(g(n))` chặt hơn vì yêu cầu cả cận trên `O(g(n))` và cận dưới `Ω(g(n))` cùng đúng.

Để tìm `Θ`, hãy xác định chính xác hàm chi phí và trường hợp phân tích, đếm hoặc giải chi phí đủ sát, rồi chứng minh hai bất đẳng thức bằng hằng số và ngưỡng cụ thể. Với vòng lặp, hãy đếm số lần thực hiện thực tế; với đệ quy, hãy phân tích hệ thức truy hồi và các mức của cây. Nếu chưa có cận dưới, chỉ nên kết luận cận trên đã chứng minh, không tự nâng nó thành cận chặt.
