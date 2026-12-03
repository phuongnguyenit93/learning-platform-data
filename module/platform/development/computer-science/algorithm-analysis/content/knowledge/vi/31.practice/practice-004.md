# Lập truy hồi từ mã thay vì đoán theo tên thuật toán

Muốn phân tích thời gian chạy, hãy đọc các câu lệnh và xác định chúng được thực hiện bao nhiêu lần. Tên thuật toán có thể gợi ý cách giải, nhưng không thay thế được phép đếm. Hai chương trình cùng mang tên “tìm kiếm”, “sắp xếp” hoặc “đệ quy” có thể có cấu trúc vòng lặp, lời gọi hàm và chi phí khác nhau.

Quy trình đáng tin cậy là bắt đầu từ mô hình chi phí, đếm số lần thực thi các khối lệnh theo kích thước đầu vào, viết tổng hoặc truy hồi, rồi giải biểu thức đó. Với vòng lặp, ta thường lập tổng; với lời gọi đệ quy, ta lập truy hồi từ số lời gọi con, kích thước bài toán con và công việc ngoài đệ quy.

Bài thực hành này hướng dẫn cách chuyển mã giả thành công thức. Ta sẽ phân tích vòng lặp đơn, vòng lặp lồng nhau, vòng lặp phụ thuộc biến đếm, vòng lặp nhân đôi/giảm một nửa, nhánh điều kiện và các hàm đệ quy. Cuối cùng, ta kết hợp các khối mã và phân biệt worst-case, best-case, average-case trước khi kết luận độ phức tạp.

## 1. Bắt đầu bằng mô hình chi phí

Trước khi đếm, xác định đầu vào và đơn vị công việc.

Ví dụ, với mảng `A` có `n` phần tử, một mô hình RAM đơn giản có thể xem các thao tác sau có chi phí hằng số:

- Gán một biến.
- Cộng, trừ hoặc so sánh hai số máy có độ dài cố định.
- Truy cập một phần tử mảng theo chỉ số.
- Kiểm tra một điều kiện.

Gọi `T(n)` là tổng số thao tác cơ bản trên đầu vào kích thước `n`. Ta không nhất thiết phải đếm chính xác mọi phép gán nếu mục tiêu chỉ là bậc tiệm cận; nhưng phải đếm đúng số lần các khối lệnh được thực hiện.

Nếu các số nguyên có độ dài tùy ý, một phép cộng hoặc nhân có thể không còn là `Θ(1)`; khi đó cần dùng mô hình bit và đưa chi phí theo độ dài biểu diễn vào phép đếm.

## 2. Vòng lặp đơn

Xét:

```text
for i = 1 to n:
    do_constant_work()
```

Thân vòng lặp chạy đúng `n` lần. Nếu mỗi lần tốn `Θ(1)`:

\[
T(n)=\sum_{i=1}^{n}\Theta(1)=\Theta(n).
\]

Nếu vòng lặp có một số câu lệnh hằng số:

```text
for i = 1 to n:
    x = x + 1
    y = 2 * y
    if x > 10:
        z = z + 1
```

thì mỗi lượt vẫn có số thao tác bị chặn bởi hằng số. Điều kiện `if` không làm thay đổi bậc thời gian, miễn thân nhánh cũng có chi phí hằng số.

### 2.1. Vòng lặp chạy đến một giới hạn tuyến tính

```text
for i = 0 to n - 1:
    process(A[i])
```

Có `n` lượt, nên thời gian `Θ(n)`.

Nếu bắt đầu từ `1` và kết thúc tại `n`, số lượt cũng là `n`; thay đổi chỉ số biên một lượng hằng số không làm thay đổi bậc tiệm cận.

## 3. Vòng lặp lồng nhau

Xét hai vòng lặp độc lập:

```text
for i = 1 to n:
    for j = 1 to n:
        do_constant_work()
```

Với mỗi giá trị `i`, vòng trong chạy `n` lần. Vòng ngoài có `n` giá trị:

\[
T(n)=\sum_{i=1}^{n}\sum_{j=1}^{n}\Theta(1)
=\Theta(n^2).
\]

Điều quan trọng là hai giới hạn đều là `n`. Không nên áp dụng máy móc quy tắc “hai vòng lặp thì `O(n²)`” nếu giới hạn vòng trong thay đổi theo `i` hoặc theo dữ liệu.

### 3.1. Vòng lặp tam giác

```text
for i = 1 to n:
    for j = 1 to i:
        do_constant_work()
```

Vòng trong chạy `i` lần ở lượt ngoài thứ `i`. Tổng số lần thực hiện thân trong là:

\[
\begin{aligned}
T(n)
&=\sum_{i=1}^{n}i\\
&=\frac{n(n+1)}2\\
&=\Theta(n^2).
\end{aligned}
\]

Mặc dù vòng trong không chạy đủ `n` lần ở mọi lượt, tổng vẫn có bậc bậc hai.

### 3.2. Ba vòng lặp phụ thuộc nhau

```text
for i = 1 to n:
    for j = 1 to i:
        for k = 1 to j:
            do_constant_work()
```

Tổng số lượt là:

\[
T(n)=\sum_{i=1}^{n}\sum_{j=1}^{i}\sum_{k=1}^{j}1.
\]

Tính tổng trong cùng:

\[
\sum_{k=1}^{j}1=j.
\]

Do đó:

\[
T(n)=\sum_{i=1}^{n}\sum_{j=1}^{i}j
=\sum_{i=1}^{n}\frac{i(i+1)}2
=\Theta(n^3).
\]

Số vòng lặp lồng nhau không đủ để xác định bậc; cần tính giới hạn và tổng số lượt thực sự.

## 4. Vòng lặp tăng theo cấp số nhân

Xét:

```text
i = 1
while i < n:
    do_constant_work()
    i = 2 * i
```

Sau `k` lượt, `i=2^k`. Vòng lặp dừng khi:

\[
2^k\ge n.
\]

Số lượt nhỏ nhất thỏa điều kiện là:

\[
k=\lceil\log_2 n\rceil.
\]

Vì thân vòng lặp có chi phí hằng số:

\[
\boxed{T(n)=\Theta(\log n).}
\]

### 4.1. Vòng lặp giảm một nửa

```text
i = n
while i > 1:
    do_constant_work()
    i = floor(i / 2)
```

Sau `k` lượt, `i` xấp xỉ `n/2^k`. Điều kiện dừng xuất hiện khi `n/2^k≤1`, nên `k=Θ(log n)`.

### 4.2. Vòng lặp nhân với một hằng số khác

Nếu `i` được nhân với `c>1` ở mỗi lượt:

\[
i_k=i_0c^k.
\]

Điều kiện `i_k≥n` cho:

\[
k\ge\log_c(n/i_0).
\]

Vì `c` là hằng số lớn hơn `1`, số lượt là `Θ(log n)`. Cơ số logarit chỉ thay đổi hệ số hằng số.

## 5. Vòng lặp có bước tăng không đều

Không phải vòng lặp nào cũng có bước tăng cố định hoặc nhân đôi. Hãy viết giá trị biến đếm sau `k` lượt.

Ví dụ:

```text
i = 1
while i <= n:
    do_constant_work()
    i = i + 3
```

Giá trị sau `k` lượt là `i=1+3k`. Điều kiện dừng xảy ra khi `1+3k>n`, nên số lượt `Θ(n)`.

Ví dụ khác:

```text
i = 1
while i <= n:
    do_constant_work()
    i = i + i
```

Đây là tăng gấp đôi, nên số lượt `Θ(log n)`. Đừng nhầm `i=i+3` với `i=i+i`; hai cập nhật tạo ra hai tốc độ tăng khác nhau.

## 6. Vòng lặp lồng nhau với một vòng logarit

```text
for i = 1 to n:
    j = 1
    while j < n:
        do_constant_work()
        j = 2 * j
```

Vòng ngoài chạy `n` lần. Với mỗi `i`, vòng trong chạy `Θ(log n)` lần:

\[
T(n)=\sum_{i=1}^{n}\Theta(\log n)
=\boxed{\Theta(n\log n)}.
\]

Nếu vòng trong chỉ chạy `Θ(log i)` lần:

\[
T(n)=\sum_{i=1}^{n}\Theta(\log i)
=\Theta(n\log n).
\]

Kết quả cuối vẫn là `Θ(n log n)`, nhưng phép lập tổng phải phản ánh giới hạn thực tế.

## 7. Các khối lệnh tuần tự và nhánh điều kiện

Nếu hai đoạn mã chạy lần lượt:

```text
for i = 1 to n:
    work_A()

for j = 1 to n * n:
    work_B()
```

Tổng thời gian là:

\[
T(n)=\Theta(n)+\Theta(n^2)=\Theta(n^2).
\]

Với các khối tuần tự, cộng chi phí rồi rút gọn theo hạng tăng nhanh nhất.

Với nhánh:

```text
if condition:
    block_A()
else:
    block_B()
```

Worst-case là chi phí lớn hơn trong hai nhánh cộng chi phí kiểm tra điều kiện:

\[
T_{worst}(n)=\Theta(1)+\max(T_A(n),T_B(n)).
\]

Best-case chọn nhánh rẻ hơn nếu nhánh đó có thể xảy ra. Average-case cần một phân phối đầu vào hoặc xác suất nhánh; không được tự lấy trung bình cộng hai nhánh khi chưa có giả định xác suất.

## 8. Vòng lặp dừng sớm và phụ thuộc dữ liệu

Xét tìm kiếm tuyến tính:

```text
LINEAR-SEARCH(A, n, key):
    for i = 1 to n:
        if A[i] == key:
            return i
    return NOT_FOUND
```

Số lượt phụ thuộc vị trí của khóa:

- Best-case: khóa ở vị trí đầu, `Θ(1)`.
- Worst-case: khóa ở cuối hoặc không tồn tại, `Θ(n)`.
- Average-case: nếu khóa xuất hiện đều ở một vị trí và luôn tồn tại, số phép so sánh kỳ vọng khoảng `(n+1)/2`, tức `Θ(n)`.

Độ phức tạp phải gắn với trường hợp đang phân tích. Không thể chỉ viết `T(n)` mà bỏ qua dữ liệu nếu số lượt phụ thuộc nội dung đầu vào.

## 9. Lập truy hồi từ một hàm đệ quy

Với hàm đệ quy, hãy trả lời ba câu hỏi:

1. Có bao nhiêu lời gọi đệ quy được tạo ra?
2. Kích thước mỗi bài toán con là bao nhiêu?
3. Ngoài các lời gọi con, hàm làm bao nhiêu công việc?

Từ đó viết truy hồi:

\[
T(n)=\sum_i T(n_i)+f(n),
\]

trong đó `n_i` là kích thước bài toán con và `f(n)` là công việc tại lời gọi hiện tại ngoài các lời gọi đệ quy.

Điều kiện cơ sở phải được nêu rõ. Nếu không có điều kiện cơ sở, truy hồi chưa mô tả đầy đủ chương trình.

## 10. Đệ quy tuyến tính: giảm kích thước một đơn vị

Xét:

```text
SUM-PREFIX(A, n):
    if n == 0:
        return 0
    return SUM-PREFIX(A, n - 1) + A[n]
```

Mỗi lời gọi tạo một lời gọi con với kích thước `n-1` và làm công việc hằng số ngoài lời gọi đó. Truy hồi:

\[
T(n)=T(n-1)+\Theta(1),
\qquad T(0)=\Theta(1).
\]

Khai triển:

\[
T(n)=T(0)+\sum_{i=1}^{n}\Theta(1)=\Theta(n).
\]

Độ sâu ngăn xếp cũng là `Θ(n)`, nên bộ nhớ phụ cho stack là `Θ(n)` nếu không tối ưu đệ quy đuôi hoặc chuyển sang vòng lặp.

## 11. Đệ quy chia đôi: tìm kiếm nhị phân

```text
BINARY-SEARCH(A, left, right, key):
    if left > right:
        return NOT_FOUND

    mid = floor((left + right) / 2)
    if A[mid] == key:
        return mid
    if key < A[mid]:
        return BINARY-SEARCH(A, left, mid - 1, key)
    return BINARY-SEARCH(A, mid + 1, right, key)
```

Mỗi lời gọi chỉ đi vào một nửa mảng và làm `Θ(1)` công việc ngoài lời gọi con:

\[
T(n)=T(n/2)+\Theta(1),
\qquad T(1)=\Theta(1).
\]

Sau `k` mức, kích thước là `n/2^k`. Dừng khi kích thước còn hằng số:

\[
\frac n{2^k}=O(1)
\Rightarrow k=\Theta(\log n).
\]

Vậy:

\[
\boxed{T(n)=\Theta(\log n).}
\]

Độ sâu đệ quy cũng là `Θ(log n)`, nên stack dùng `Θ(log n)` bộ nhớ phụ.

## 12. Hai lời gọi con và công việc tuyến tính: Merge Sort

```text
MERGE-SORT(A):
    if length(A) <= 1:
        return A

    split A into left and right halves
    L = MERGE-SORT(left)
    R = MERGE-SORT(right)
    return MERGE(L, R)
```

Mỗi lời gọi tạo hai bài toán con kích thước xấp xỉ `n/2`. Phép trộn đọc và ghi tổng cộng `Θ(n)` phần tử:

\[
T(n)=2T(n/2)+\Theta(n),
\qquad T(1)=\Theta(1).
\]

Theo định lý Master:

\[
T(n)=\Theta(n\log n).
\]

Không phải chỉ vì tên hàm có chữ “Merge Sort” mà ta kết luận `n log n`; kết luận đến từ hai lời gọi con kích thước nửa và chi phí trộn tuyến tính.

## 13. Đệ quy lệch: trường hợp xấu của Quicksort

Quicksort phân hoạch mảng quanh pivot rồi đệ quy trên hai phía. Nếu pivot luôn là phần tử nhỏ nhất hoặc lớn nhất, một phía rỗng và phía kia có `n-1` phần tử.

Truy hồi worst-case:

\[
T(n)=T(n-1)+\Theta(n).
\]

Khai triển:

\[
\begin{aligned}
T(n)
&=T(1)+\Theta(2+3+\cdots+n)\\
&=\Theta(n^2).
\end{aligned}
\]

Nếu phân hoạch cân bằng, truy hồi gần:

\[
T(n)=2T(n/2)+\Theta(n)=\Theta(n\log n).
\]

Vì vậy, cùng một mã Quicksort có thể có truy hồi và chi phí khác nhau theo kết quả phân hoạch. Muốn nêu average-case hoặc expected-time, cần mô hình phân phối đầu vào hoặc quy tắc chọn pivot ngẫu nhiên.

## 14. Đệ quy có nhiều nhánh khác kích thước

Xét hàm Fibonacci đệ quy trực tiếp:

```text
FIB(n):
    if n <= 1:
        return n
    return FIB(n - 1) + FIB(n - 2)
```

Mỗi lời gọi không cơ sở tạo hai lời gọi con với kích thước `n-1` và `n-2`, cộng một phép cộng hằng số:

\[
T(n)=T(n-1)+T(n-2)+\Theta(1).
\]

Số lời gọi tăng theo cấp số nhân; nghiệm có bậc:

\[
T(n)=\Theta(\varphi^n),
\qquad
\varphi=\frac{1+\sqrt5}{2}.
\]

Đệ quy trực tiếp tính lại nhiều giá trị con. Memoization hoặc lập bảng quy hoạch động thay đổi số lần tính mỗi trạng thái và đưa thời gian xuống `Θ(n)`.

## 15. Đếm công việc ngoài lời gọi đệ quy

Một lỗi phổ biến là chỉ đếm lời gọi con và quên công việc ở lời gọi hiện tại.

Ví dụ:

```text
SOLVE(A, n):
    if n <= 1:
        return
    scan all n elements
    SOLVE(first half)
    SOLVE(second half)
```

Mỗi lời gọi có hai lời gọi con kích thước `n/2` và một lượt quét `Θ(n)`. Truy hồi là:

\[
T(n)=2T(n/2)+\Theta(n),
\]

không phải chỉ `2T(n/2)`. Hạng `Θ(n)` có thể quyết định nghiệm cuối cùng.

Tương tự, nếu một hàm tạo bản sao mảng trước khi gọi đệ quy, chi phí sao chép phải được tính vào `f(n)`.

## 16. Kết hợp vòng lặp và đệ quy

Một hàm có thể vừa lặp vừa gọi đệ quy:

```text
PROCESS(A, n):
    if n <= 1:
        return

    for i = 1 to n:
        do_constant_work()

    PROCESS(first half)
    PROCESS(second half)
```

Vòng lặp tốn `Θ(n)`, hai lời gọi con có kích thước `n/2`:

\[
T(n)=2T(n/2)+\Theta(n)=\Theta(n\log n).
\]

Nếu vòng lặp chỉ chạy `log n` lần, truy hồi sẽ là:

\[
T(n)=2T(n/2)+\Theta(\log n),
\]

và cần giải lại; không được giữ kết quả cũ chỉ vì số lời gọi con giống nhau.

## 17. Bảng mẫu chuyển mã thành công thức

| Cấu trúc mã | Số lượt hoặc truy hồi | Kết quả điển hình |
|---|---|---|
| Một vòng `i=1..n` | `n` | `Θ(n)` |
| Hai vòng độc lập `1..n` | `n²` | `Θ(n²)` |
| Vòng trong `1..i` | `Σ i` | `Θ(n²)` |
| `i` nhân đôi đến `n` | `log₂ n` | `Θ(log n)` |
| `n` lượt, mỗi lượt có vòng logarit | `n log n` | `Θ(n log n)` |
| Một lời gọi con `n-1`, việc ngoài `Θ(1)` | `T(n)=T(n-1)+Θ(1)` | `Θ(n)` |
| Một lời gọi con `n/2`, việc ngoài `Θ(1)` | `T(n)=T(n/2)+Θ(1)` | `Θ(log n)` |
| Hai lời gọi `n/2`, việc ngoài `Θ(n)` | `T(n)=2T(n/2)+Θ(n)` | `Θ(n log n)` |
| Một lời gọi `n-1`, việc ngoài `Θ(n)` | `T(n)=T(n-1)+Θ(n)` | `Θ(n²)` |

Bảng chỉ là mẫu nhận diện. Khi mã có điều kiện, kích thước con không đều hoặc dữ liệu ảnh hưởng số lượt, hãy tự lập tổng/truy hồi từ cấu trúc thật.

## 18. Một quy trình đọc mã có hệ thống

Với mỗi đoạn mã, thực hiện:

1. Xác định tham số đầu vào và kích thước `n`.
2. Chọn mô hình chi phí và đơn vị thao tác.
3. Đánh dấu các vòng lặp và xác định số lượt của từng vòng.
4. Với vòng lặp lồng nhau, viết tổng có giới hạn đúng theo biến đếm.
5. Với `while`, viết giá trị biến sau `k` lượt và giải điều kiện dừng.
6. Với `if`, xác định worst-case, best-case hoặc phân phối cần cho average-case.
7. Với đệ quy, đếm số lời gọi con, kích thước từng con và công việc ngoài đệ quy.
8. Viết điều kiện cơ sở và truy hồi đầy đủ.
9. Giải tổng hoặc truy hồi bằng công thức, cây đệ quy hoặc định lý Master.
10. Kiểm tra bộ nhớ phụ, đặc biệt là độ sâu stack và dữ liệu tạm.
11. Đối chiếu kết quả với các trường hợp nhỏ để phát hiện đếm sai.
12. Chỉ sau đó mới rút gọn thành `O`, `Ω` hoặc `Θ` theo trường hợp đang xét.

## 19. Những lỗi thường gặp

- **Đoán theo tên thuật toán:** Phải đọc mã và đếm công việc thực tế.
- **Cho rằng hai vòng lặp luôn là `Θ(n²)`:** Giới hạn vòng trong có thể phụ thuộc `i` hoặc tăng theo logarit.
- **Không giải điều kiện dừng của `while`:** Hãy biểu diễn biến sau `k` lượt.
- **Bỏ qua nhánh dừng sớm:** Số lượt có thể phụ thuộc vị trí dữ liệu hoặc điều kiện.
- **Lập truy hồi thiếu công việc ngoài đệ quy:** Cần tính cả quét, chia, trộn, sao chép hoặc kiểm tra.
- **Quên kích thước bài toán con:** Hai lời gọi đệ quy không nhất thiết có kích thước bằng nhau.
- **Quên điều kiện cơ sở:** Truy hồi không hoàn chỉnh nếu không có điểm dừng.
- **Dùng average-case khi chưa có phân phối:** Trung bình cần giả định xác suất cụ thể.
- **Chỉ phân tích thời gian:** Đệ quy sâu có thể dùng nhiều stack; mảng tạm có thể chi phối bộ nhớ.
- **Rút gọn quá sớm:** Hãy giữ tổng/truy hồi trước khi áp dụng quy tắc tiệm cận để tránh mất hệ số hoặc giới hạn.

## 20. Kết luận

Để phân tích độ phức tạp từ mã, hãy đếm số lần thực thi thay vì suy đoán theo tên thuật toán. Vòng lặp chuyển thành tổng; vòng lặp phụ thuộc biến đếm cần tổng nhiều lớp; vòng lặp nhân đôi hoặc chia đôi thường có `Θ(log n)` lượt. Lời gọi đệ quy chuyển thành truy hồi dựa trên số nhánh, kích thước bài toán con và công việc ngoài đệ quy.

Các ví dụ cho thấy cùng một cấu trúc đệ quy có thể dẫn đến `Θ(n)`, `Θ(log n)`, `Θ(n log n)` hoặc `Θ(n²)` tùy kích thước con và chi phí tại mỗi lời gọi. Một phân tích hoàn chỉnh nêu rõ mô hình chi phí, điều kiện cơ sở, trường hợp worst/best/average, rồi giải tổng hoặc truy hồi trước khi kết luận. Đây là cách biến mã giả thành một lập luận có thể kiểm tra và tái sử dụng.
