# Lỗi kết luận bậc hai chỉ vì nhìn thấy hai vòng lặp lồng nhau

Khi đọc mã nguồn, ta thường thấy hai vòng lặp lồng nhau và lập tức kết luận thời gian chạy là `O(n²)`. Kết luận đó chỉ đúng khi tổng số lần thực hiện thân vòng lặp trong thực sự có bậc hai theo kích thước đầu vào. Hình thức lồng nhau cho biết vòng trong được kiểm tra hoặc thực thi trong ngữ cảnh của vòng ngoài; nó chưa cho biết vòng trong chạy bao nhiêu lần ở mỗi lượt, biến điều khiển có được đặt lại hay không, hoặc các lần lặp có phụ thuộc vào dữ liệu như thế nào.

Trong module `COMPUTER_SCIENCE_ALGORITHM_ANALYSIS`, ta đánh giá thời gian bằng cách đếm thao tác theo kích thước đầu vào, xác định rõ trường hợp tốt nhất, xấu nhất hoặc trung bình. Bài học này chỉ ra vì sao không thể suy ra bậc hai chỉ từ hai mức thụt lề; hướng dẫn lập tổng số lần lặp thực tế; và phân tích những mẫu vòng lặp lồng nhau có chi phí `Θ(n)`, `Θ(n log n)`, `Θ(n²)` hoặc bậc khác.

## 1. Hình thức lồng nhau không quyết định số lần lặp

Xét hai đoạn mã:

```text
// Đoạn A
for i = 1 to n:
    for j = 1 to n:
        process(i, j)

// Đoạn B
for i = 1 to n:
    for j = 1 to 3:
        process(i, j)
```

Đoạn A có `n` lượt của vòng ngoài và `n` lượt vòng trong ở mỗi lượt ngoài. Thân trong chạy `n×n=n²` lần, nên thời gian là `Θ(n²)` nếu mỗi lần xử lý có chi phí hằng.

Đoạn B cũng có hai vòng lặp lồng nhau, nhưng vòng trong chỉ chạy ba lần ở mỗi lượt ngoài. Tổng số lần xử lý là `3n`, nên thời gian là `Θ(n)`. Số `3` là hằng số, không tăng theo `n`.

Vì vậy, câu hỏi cần trả lời không phải “có bao nhiêu vòng lặp được viết lồng nhau?”, mà là “thân vòng lặp thực hiện tổng cộng bao nhiêu lần, với mỗi kích thước đầu vào hợp lệ?”.

## 2. Mô hình đếm tổng số lần thực hiện

Với hai vòng lặp lồng nhau, giả sử vòng ngoài chạy `n` lần. Gọi `L(i)` là số lần vòng trong chạy ở lượt ngoài thứ `i`. Nếu thân vòng trong có chi phí `Θ(1)`, tổng số lần thực hiện phần thân là:

\[
N(n)=\sum_{i=1}^{n}L(i).
\]

Nếu mỗi lần thân có chi phí `c(i,j)`, mô hình tổng quát hơn là:

\[
T(n)=\sum_{i=1}^{n}\sum_{j=1}^{L(i)}c(i,j)
+T_{overhead}(n).
\]

Ta cần xác định `L(i)` từ điều kiện khởi tạo, điều kiện tiếp tục, bước cập nhật và mọi thay đổi trạng thái trong vòng lặp. Chỉ sau khi lập được tổng này mới rút gọn về ký hiệu tiệm cận.

Một số mẫu thường gặp:

| Số lượt vòng trong ở lượt ngoài thứ `i` | Tổng số lần thân | Bậc |
|---|---|---|
| `3` | `3n` | `Θ(n)` |
| `√n` | `n√n` | `Θ(n^{3/2})` |
| `log n` | `n log n` | `Θ(n log n)` |
| `i` | `1+2+...+n` | `Θ(n²)` |
| `n-i+1` | `n+(n-1)+...+1` | `Θ(n²)` |

## 3. Hai vòng lặp lồng nhau thật sự cho `Θ(n²)` khi nào?

Một mẫu phổ biến là cả hai vòng đều chạy `n` lần cho mỗi đầu vào:

```text
for i = 1 to n:
    for j = 1 to n:
        compare(A[i], B[j])
```

Vòng trong được khởi tạo lại từ `1` mỗi khi vòng ngoài chuyển sang giá trị `i` mới. Vì vậy:

\[
N(n)=\sum_{i=1}^{n}n=n^2.
\]

Nếu mỗi lần so sánh có chi phí `Θ(1)`, tổng thời gian là `Θ(n²)`.

Một dạng tương đương là:

```text
for i = 1 to n:
    for j = i + 1 to n:
        compare(A[i], A[j])
```

Lượt ngoài thứ `i` có `n-i` lần ở vòng trong. Tổng số lần so sánh:

\[
\begin{aligned}
N(n)&=\sum_{i=1}^{n}(n-i)\\
&=(n-1)+(n-2)+\cdots+1+0\\
&=\frac{n(n-1)}2\\
&=\Theta(n^2).
\end{aligned}
\]

Giới hạn vòng trong thay đổi theo `i`, nhưng tổng vẫn là bậc hai vì có một lượng công việc tỷ lệ với `n²`.

## 4. Vòng lặp lồng nhau có thể chỉ tốn `Θ(n)`

### 4.1. Vòng trong chạy số lần cố định

```text
for i = 1 to n:
    for j = 1 to 5:
        process(i, j)
```

Vòng trong chạy năm lần ở mỗi lượt ngoài:

\[
N(n)=\sum_{i=1}^{n}5=5n=\Theta(n).
\]

Có hai vòng lặp nhưng chỉ có một yếu tố tăng theo `n`.

### 4.2. Vòng trong dùng chung biến điều khiển và không được đặt lại

```text
j = n
for i = 1 to n:
    while j > 1:
        j = floor(j / 2)
        process(i, j)
```

Ở lượt ngoài đầu tiên, vòng `while` giảm `j` từ `n` xuống `1`, mất `Θ(log n)` bước. Sau đó `j` đã bằng `1`, nên ở các lượt ngoài còn lại điều kiện `j>1` sai ngay. Tổng thời gian gồm `n` lần kiểm tra vòng ngoài và `Θ(log n)` bước của vòng trong:

\[
T(n)=\Theta(n)+\Theta(\log n)=\Theta(n).
\]

Điểm quyết định là `j` được khởi tạo một lần trước vòng ngoài. Nếu chuyển dòng `j=n` vào bên trong vòng `for`, vòng `while` sẽ chạy lại ở mọi lượt và tổng thời gian trở thành `Θ(n log n)`.

### 4.3. Vòng trong chỉ chạy khi còn một điều kiện toàn cục

```text
remaining = 1
for i = 1 to n:
    while remaining > 0:
        process(i)
        remaining = remaining - 1
```

Vòng `while` chỉ chạy một lần trong toàn bộ chương trình. Tổng số lần thực hiện thân là `1`, còn vòng ngoài vẫn chạy `n` lần. Do đó thời gian là `Θ(n)`, không phải `Θ(n²)`.

Các ví dụ này cho thấy việc đặt một vòng `while` bên trong vòng `for` không bảo đảm vòng `while` chạy lại từ đầu ở mọi lượt. Phải kiểm tra trạng thái của biến điều khiển và nơi biến đó được khởi tạo.

## 5. Vòng lặp lồng nhau thường cho `Θ(n log n)`

### 5.1. Vòng trong giảm một nửa và được đặt lại ở mỗi lượt ngoài

```text
for i = 1 to n:
    j = n
    while j > 1:
        process(i, j)
        j = floor(j / 2)
```

Ở mỗi lượt `i`, biến `j` được đặt lại thành `n`. Sau mỗi bước, `j` giảm một nửa, nên vòng trong chạy `Θ(log n)` lần. Có `n` lượt ngoài:

\[
N(n)=\sum_{i=1}^{n}\Theta(\log n)
=\Theta(n\log n).
\]

Đây là trường hợp hai vòng lặp lồng nhau nhưng không phải `Θ(n²)`.

### 5.2. Vòng trong nhân đôi biến điều khiển

```text
for i = 1 to n:
    j = 1
    while j <= n:
        process(i, j)
        j = 2 * j
```

Các giá trị của `j` là `1, 2, 4, 8, ...` cho đến khi vượt `n`. Số lần lặp trong là `⌊log₂ n⌋+1=Θ(log n)`. Do đó tổng là `Θ(n log n)`.

### 5.3. Cơ số thay đổi nhưng vẫn là hằng số

Nếu vòng trong cập nhật `j = 3*j` hoặc `j = floor(j/3)`, số bước vẫn là `Θ(log n)`, vì mỗi bước thay đổi kích thước theo một tỷ lệ cố định lớn hơn `1` hoặc nhỏ hơn `1`. Cơ số logarit chỉ làm thay đổi hệ số hằng.

## 6. Trường hợp dễ bỏ sót: tổng có vẻ là `n log n` nhưng thực ra `Θ(n)`

Xét đoạn mã:

```text
for i = 1 to n:
    j = i
    while j <= n:
        process(i, j)
        j = 2 * j
```

Một cách ước lượng thô là cho rằng vòng trong luôn chạy tối đa `log₂ n` lần, rồi nhân với `n` lượt ngoài để được `O(n log n)`. Đây là một cận trên đúng, nhưng lỏng. Vòng trong không chạy `log n` lần ở mọi lượt: khi `i` lớn, số lần nhân đôi còn lại ít hơn.

Ở lượt `i`, số lần lặp là:

\[
L(i)=\left\lfloor\log_2\frac ni\right\rfloor+1.
\]

Tổng số lần thực hiện:

\[
N(n)=\sum_{i=1}^{n}\left(\left\lfloor\log_2\frac ni\right\rfloor+1\right).
\]

Để đánh giá tổng, đếm theo số lần nhân đôi `k`. Một cặp `(i,k)` được tính khi `i·2^k≤n`. Với mỗi `k`, có `⌊n/2^k⌋` giá trị `i` thỏa mãn. Do đó:

\[
\begin{aligned}
N(n)&=\sum_{k=0}^{\lfloor\log_2 n\rfloor}\left\lfloor\frac n{2^k}\right\rfloor\\
&\le n+\frac n2+\frac n4+\cdots+1\\
&<2n.
\end{aligned}
\]

Mặt khác, mỗi `i` có ít nhất một lần lặp vì `j=i≤n`, nên `N(n)≥n`. Kết hợp hai cận:

\[
\boxed{N(n)=\Theta(n)}.
\]

Đây là ví dụ quan trọng: hai vòng lặp lồng nhau có thể có một cận trên thô `O(n log n)`, nhưng tổng thực tế chỉ là `Θ(n)`.

## 7. Vòng trong có giới hạn phụ thuộc chỉ số vòng ngoài

Khi số lần lặp trong phụ thuộc vào `i`, hãy viết tổng theo `i` thay vì lấy ngay giới hạn lớn nhất rồi nhân với `n`.

### 7.1. Giới hạn tăng theo `i`

```text
for i = 1 to n:
    for j = 1 to i:
        process(i, j)
```

Ta có:

\[
N(n)=\sum_{i=1}^{n}i=\frac{n(n+1)}2=\Theta(n^2).
\]

### 7.2. Giới hạn giảm theo `i`

```text
for i = 1 to n:
    for j = 1 to n - i + 1:
        process(i, j)
```

Tổng số lần lặp là:

\[
N(n)=\sum_{i=1}^{n}(n-i+1)
=\frac{n(n+1)}2
=\Theta(n^2).
\]

### 7.3. Số lần lặp theo thương `n/i`

```text
for i = 1 to n:
    for j = 1 to floor(n / i):
        process(i, j)
```

Số lần lặp là tổng điều hòa:

\[
N(n)=\sum_{i=1}^{n}\left\lfloor\frac ni\right\rfloor.
\]

Ta có cận trên:

\[
N(n)\le n\sum_{i=1}^{n}\frac1i=O(n\log n).
\]

Và vì `⌊n/i⌋≥n/i-1`, tổng cũng có cận dưới cùng bậc `Ω(n log n)` sau khi bỏ số hạng tuyến tính. Do đó:

\[
N(n)=\Theta(n\log n).
\]

Mặc dù giới hạn vòng trong không cố định, tổng vẫn có thể được giải bằng một tổng quen thuộc.

## 8. Vòng lặp lồng nhau có ba mức hoặc nhiều hơn

Không thể suy ra `Θ(n³)` chỉ vì nhìn thấy ba vòng lặp. Cần đếm số lần lặp ở từng mức.

```text
for i = 1 to n:
    for j = 1 to 4:
        for k = 1 to n:
            process(i, j, k)
```

Vòng `j` chỉ chạy bốn lần, còn `i` và `k` chạy `n` lần. Tổng là:

\[
N(n)=n\cdot4\cdot n=\Theta(n^2).
\]

Một ví dụ khác:

```text
for i = 1 to n:
    for j = 1 to n:
        for k = 1 to n:
            process(i, j, k)
```

Ở đây cả ba vòng đều chạy `n` lần cho mỗi tổ hợp chỉ số trước, nên:

\[
N(n)=n^3=\Theta(n^3).
\]

Số mức lồng nhau không đủ để xác định số mũ; số lần lặp thực tế ở mỗi mức mới quyết định tổng.

## 9. Điều kiện `break`, `continue` và nhánh điều kiện

Các lệnh điều khiển luồng có thể làm thay đổi số lần thực hiện thân vòng trong. Phải xác định đang phân tích trường hợp nào.

### 9.1. `break` thoát vòng trong

```text
for i = 1 to n:
    for j = 1 to n:
        if found(A[i], B[j]):
            break
```

Trong trường hợp tốt nhất, điều kiện đúng ngay ở `j=1` cho mọi `i`, nên mỗi lượt ngoài chỉ kiểm tra một lần và thời gian là `Θ(n)`. Trong trường hợp xấu nhất, không tìm thấy phần tử phù hợp và vòng trong chạy đủ `n` lần ở mỗi lượt ngoài, nên thời gian là `Θ(n²)`.

Nếu cần cận xấu nhất, không được lấy số lần lặp tốt nhất để đại diện cho mọi đầu vào. Nếu cần thời gian trung bình, phải nêu phân phối dữ liệu và xác suất dừng ở từng vị trí.

### 9.2. Điều kiện bên trong không tự làm giảm số lần lặp

```text
for i = 1 to n:
    for j = 1 to n:
        if A[i] == B[j]:
            record_match(i, j)
```

Ngay cả khi rất ít cặp thỏa điều kiện, chương trình vẫn kiểm tra `A[i] == B[j]` cho mọi cặp `(i,j)`. Số phép kiểm tra vẫn là `n²`, nên thời gian là `Θ(n²)` nếu mỗi phép so sánh có chi phí hằng.

Chỉ khi điều kiện làm vòng lặp dừng sớm, bỏ qua một phần miền lặp hoặc thay đổi trạng thái điều khiển thì số lần lặp mới giảm. Việc thân `if` hiếm khi chạy không có nghĩa vòng trong hiếm khi được thực hiện.

### 9.3. `continue` thường không giảm số lần kiểm tra điều kiện vòng

`continue` bỏ qua phần còn lại của thân ở lượt hiện tại và chuyển sang lượt tiếp theo. Nếu vòng trong vẫn đi hết miền chỉ số, số lần kiểm tra và số lượt lặp không đổi. Nó có thể giảm số thao tác trong thân, nhưng không tự động làm số lần lặp giảm từ `n` xuống một bậc thấp hơn.

## 10. Chi phí thân vòng lặp cũng phải được tính

Đếm số lần lặp là chưa đủ nếu thân vòng lặp có chi phí phụ thuộc chỉ số hoặc kích thước dữ liệu.

Ví dụ:

```text
for i = 1 to n:
    for j = 1 to n:
        search_in_list(L[i], j)  // chi phí O(j)
```

Số lần gọi `search_in_list` là `n²`, nhưng mỗi lần gọi có chi phí tối đa `O(j)`. Tổng cận trên là:

\[
\begin{aligned}
T(n)&=\sum_{i=1}^{n}\sum_{j=1}^{n}O(j)\\
&=n\cdot O\left(\sum_{j=1}^{n}j\right)\\
&=O(n^3).
\end{aligned}
\]

Nếu mỗi lần tìm kiếm thực sự phải duyệt đủ `j` phần tử, ta có cận chặt `Θ(n³)`. Nếu có thể dừng sớm, cần phân tích theo trường hợp.

Ngược lại, nếu một thao tác bên trong có chi phí `Θ(1)` nhưng chỉ chạy sau điều kiện hiếm gặp, vẫn phải tính riêng chi phí kiểm tra điều kiện và chi phí nhánh. Tổng thời gian không chỉ bằng số lần thân `if` chạy.

## 11. Bảng nhận diện nhanh các mẫu lồng nhau

Giả sử mọi thao tác trong thân có chi phí `Θ(1)` và vòng ngoài chạy `n` lần:

| Mẫu vòng trong | Số lần ở lượt ngoài thứ `i` | Tổng thời gian |
|---|---:|---:|
| `j=1..5` | `5` | `Θ(n)` |
| `j=1..√n` | `Θ(√n)` | `Θ(n^{3/2})` |
| `j=1..log n` | `Θ(log n)` | `Θ(n log n)` |
| `j=1..n` | `n` | `Θ(n²)` |
| `j=1..i` | `i` | `Θ(n²)` |
| `j=i..n` | `n-i+1` | `Θ(n²)` |
| `j=i; j<=n; j*=2` | `Θ(log(n/i)+1)` | `Θ(n)` |
| `j=n; j>1; j/=2`, nhưng không đặt lại `j` | Tổng chỉ `Θ(log n)` bước | `Θ(n)` |
| `j=1; j<=n; j*=2`, đặt lại mỗi lượt | `Θ(log n)` | `Θ(n log n)` |
| `j=1..⌊n/i⌋` | `⌊n/i⌋` | `Θ(n log n)` |

Bảng này là gợi ý nhận dạng, không thay thế việc kiểm tra cách khởi tạo và cập nhật biến trong mã thực tế.

## 12. Quy trình phân tích để tránh kết luận vội

Khi gặp các vòng lặp lồng nhau, hãy làm theo trình tự:

1. **Xác định kích thước đầu vào:** `n` biểu diễn số phần tử, số đỉnh, số ký tự hay một đại lượng khác?
2. **Đọc từng biến điều khiển:** Biến được khởi tạo ở đâu, cập nhật thế nào và có bị thay đổi bởi vòng ngoài không?
3. **Xác định số lần vòng trong chạy ở mỗi lượt ngoài:** Viết thành `L(i)` thay vì lấy ngay cận tối đa.
4. **Kiểm tra biến có được đặt lại không:** Một vòng `while` có thể chỉ chạy ở lượt đầu nếu trạng thái được giữ lại.
5. **Xem điều kiện dừng và nhánh:** `break`, `continue`, `return` và điều kiện dữ liệu ảnh hưởng số thao tác ra sao?
6. **Tính chi phí thân:** Một lần gọi hàm hoặc thao tác dữ liệu có thực sự là `Θ(1)` không?
7. **Lập tổng:** Dùng `Σ L(i)` hoặc tổng hai lớp khi chi phí thân phụ thuộc cả `i` và `j`.
8. **Giải tổng:** Nhận diện tổng số học, hình học, điều hòa hoặc dùng cách đếm cặp.
9. **Nêu trường hợp phân tích:** Phân biệt best-case, worst-case và average-case khi dữ liệu quyết định thời điểm dừng.
10. **Chọn ký hiệu đúng:** Chỉ kết luận `Θ` khi có cả cận trên và cận dưới; nếu mới chứng minh được một phía, dùng `O` hoặc `Ω` tương ứng.

## 13. Những sai lầm thường gặp

- **Thấy hai vòng lặp là kết luận `O(n²)`:** Vòng trong có thể chỉ chạy số lần cố định, `log n` lần hoặc tổng cộng chỉ chạy một lần.
- **Lấy số lần lặp lớn nhất của vòng trong rồi nhân với `n`:** Đây có thể là cận trên lỏng khi số lượt thực tế giảm theo `i`.
- **Không kiểm tra nơi khởi tạo biến:** Đặt `j=n` bên trong hay bên ngoài vòng ngoài có thể làm thay đổi tổng từ `Θ(n log n)` sang `Θ(n)`.
- **Nhầm điều kiện trong thân với điều kiện vòng lặp:** Một `if` hiếm khi đúng không làm giảm số lần kiểm tra cặp chỉ số.
- **Bỏ qua `break` hoặc `return`:** Cần phân tích thời điểm dừng theo trường hợp.
- **Chỉ đếm số lần gọi mà không tính chi phí mỗi lần:** Thân có thể chứa tìm kiếm hoặc thao tác không hằng.
- **Dùng cận trên làm kết luận chặt:** `O(n log n)` không chứng minh thời gian là `Θ(n log n)`.
- **Bỏ qua tham số khác `n`:** Nếu hai vòng phụ thuộc vào `n` và `m`, giữ biểu thức theo cả hai cho đến khi biết quan hệ.
- **Coi số mức thụt lề là số mũ:** Số mũ đến từ tích hoặc tổng số lần thực thi thực tế, không đến từ định dạng mã.

## 14. Kết luận

Hai vòng lặp lồng nhau không tự động tạo ra thời gian `Θ(n²)`. Bậc thời gian phụ thuộc số lần vòng trong thực sự chạy ở mỗi lượt vòng ngoài, vị trí khởi tạo và cập nhật biến, điều kiện dừng, cùng chi phí của phần thân. Có thể gặp `Θ(n)` khi vòng trong có giới hạn cố định hoặc dùng chung trạng thái; `Θ(n log n)` khi vòng trong giảm theo tỷ lệ và được đặt lại ở mỗi lượt; `Θ(n²)` khi tổng số cặp chỉ số có bậc hai; và những bậc khác khi giới hạn phụ thuộc vào chỉ số.

Muốn phân tích chắc chắn, hãy mô tả số lần lặp bằng một tổng, giải tổng đó và phân biệt rõ trường hợp tốt nhất, xấu nhất hoặc trung bình. Cấu trúc lồng nhau là manh mối để lập mô hình; phép đếm thao tác mới là cơ sở cho kết luận độ phức tạp.
