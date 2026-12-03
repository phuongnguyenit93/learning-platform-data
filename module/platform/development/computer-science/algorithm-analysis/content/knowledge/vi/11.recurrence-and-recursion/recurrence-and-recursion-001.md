# Mô hình hóa một lời gọi bằng kích thước bài toán hiện tại

Khi phân tích một thuật toán đệ quy, ta cần trả lời một câu hỏi cụ thể: nếu hàm đang xử lý một bài toán có kích thước `n`, nó làm bao nhiêu công việc trước khi gọi các bài toán con, và mỗi lời gọi con có kích thước bao nhiêu? Trả lời được câu hỏi đó sẽ cho ta một hệ thức truy hồi mô tả tổng chi phí.

Điểm quan trọng là **mỗi lời gọi được mô hình hóa theo kích thước của bài toán mà lời gọi đó nhận**, không mặc định mọi lời gọi đều có cùng kích thước. Có hàm chỉ gọi một bài toán nhỏ hơn một đơn vị; có hàm chia đầu vào thành hai nửa; có hàm tạo ra nhiều bài toán con với kích thước phụ thuộc dữ liệu như quicksort. Cấu trúc lời gọi quyết định dạng truy hồi và từ đó quyết định cách phân tích thời gian.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, hệ thức truy hồi là công cụ nối cấu trúc đệ quy với thời gian chạy theo kích thước đầu vào. Bài này xây dựng mô hình chi phí cho một lời gọi, xác định chi phí cục bộ và kích thước các lời gọi con, rồi minh họa bằng các thuật toán tuyến tính, tìm kiếm nhị phân, merge sort, Fibonacci và quicksort.

## 1. Kích thước bài toán là gì?

Trước khi viết truy hồi, cần xác định `n` đo đại lượng nào. Tùy bài toán, `n` có thể là:

- Số phần tử trong mảng hoặc danh sách.
- Số ký tự hoặc byte cần xử lý.
- Số đỉnh, số cạnh hoặc tổng kích thước biểu diễn của đồ thị.
- Số bit để biểu diễn một số nguyên lớn.
- Số nút trong cây con đang được xử lý.

Kích thước bài toán không nhất thiết là giá trị của tham số. Ví dụ, hàm tính giai thừa nhận số nguyên `n`; trong bài toán này giá trị `n` đồng thời cũng là thước đo tự nhiên cho số bước đệ quy. Nhưng nếu hàm tìm một phần tử trong mảng, giá trị khóa cần tìm không phải kích thước; số phần tử của mảng mới là kích thước đầu vào.

Với bài toán có nhiều thành phần, kích thước có thể là một bộ tham số như `(n,m)`. Khi đó, mỗi lời gọi con cần được mô tả bằng kích thước tương ứng, chẳng hạn `(n/2,m)` hoặc `(n,m/2)`. Không nên gộp các tham số nếu chúng thay đổi độc lập và ảnh hưởng khác nhau đến chi phí.

## 2. Mô hình chi phí của một lời gọi

Xét một lời gọi xử lý bài toán có kích thước `n`. Chi phí của lời gọi có thể chia thành hai phần:

1. **Chi phí cục bộ** `g(n)`: công việc thực hiện trong lời gọi hiện tại, không tính thời gian chạy bên trong các lời gọi đệ quy con.
2. **Chi phí đệ quy:** tổng chi phí của các bài toán con được gọi.

Nếu lời gọi hiện tại tạo ra `r(n)` bài toán con có kích thước lần lượt là `n₁, n₂, ..., nᵣ`, ta có mô hình:

\[
T(n) = g(n) + \sum_{i=1}^{r(n)} T(n_i),
\]

với điều kiện mỗi `nᵢ` nhỏ hơn `n` theo một thước đo phù hợp và các lời gọi cuối cùng đi đến trường hợp cơ sở.

Trường hợp cơ sở được mô tả riêng, ví dụ:

\[
T(n) = \begin{cases}
\Theta(1), & n \le n_0,\\
g(n) + \displaystyle\sum_{i=1}^{r(n)}T(n_i), & n > n_0.
\end{cases}
\]

Ở đây:

- `T(n)` là tổng thời gian của một lời gọi xử lý bài toán kích thước `n`.
- `g(n)` là thời gian dành cho công việc tại lời gọi hiện tại.
- `r(n)` là số lời gọi con được tạo ra.
- `nᵢ` là kích thước bài toán của lời gọi con thứ `i`.
- `n₀` là ngưỡng mà tại đó bài toán được giải trực tiếp.

Không được tính công việc của lời gọi con vào `g(n)`, vì phần đó đã được biểu diễn bởi các số hạng `T(nᵢ)`. Nếu vừa tính trong `g(n)` vừa cộng truy hồi, ta sẽ đếm trùng.

## 3. Cách xác định chi phí cục bộ `g(n)`

Để tìm `g(n)`, hãy nhìn vào những lệnh được thực hiện trong lời gọi hiện tại trước hoặc sau các lời gọi con, nhưng không đi sâu vào thời gian của chúng.

Ví dụ:

| Công việc trong một lời gọi | Chi phí cục bộ thường gặp |
|---|---|
| So sánh một giá trị rồi gọi một bài toán con | `Θ(1)` |
| Tăng/giảm chỉ số và cập nhật vài biến | `Θ(1)` |
| Duyệt một mảng có `n` phần tử để chia hoặc phân hoạch | `Θ(n)` |
| Gộp hai dãy con có tổng cộng `n` phần tử | `Θ(n)` |
| Sắp xếp một đoạn bằng thuật toán bậc hai trước khi dừng | `Θ(n²)` |
| Sao chép toàn bộ đầu vào kích thước `n` | `Θ(n)` thời gian và có thể `Θ(n)` bộ nhớ |

Một lời gọi có thể thực hiện nhiều đoạn công việc cục bộ. Khi đó, cộng các chi phí đó rồi rút gọn theo bậc tăng trưởng. Ví dụ, nếu lời gọi duyệt một mảng `Θ(n)`, sau đó thực hiện thêm một số phép so sánh `Θ(1)`, thì tổng chi phí cục bộ là `Θ(n)`.

Hãy chú ý đến chi phí của cấu trúc dữ liệu và thư viện. Một phép nối danh sách có thể cần sao chép nhiều phần tử; một phép cắt mảng có thể tạo bản sao mới; một thao tác trên cây cân bằng có thể mất `Θ(log n)` thay vì `Θ(1)`. `g(n)` phải phản ánh ngữ nghĩa thực tế của các thao tác trong mô hình đang dùng.

## 4. Cách xác định kích thước từng lời gọi con

Sau khi xác định công việc cục bộ, hãy liệt kê từng lời gọi đệ quy và hỏi: lời gọi đó nhận phần dữ liệu nào, và phần dữ liệu đó có kích thước bao nhiêu?

Các dạng thường gặp:

| Cấu trúc lời gọi | Kích thước bài toán con | Dạng truy hồi điển hình |
|---|---|---|
| Một lời gọi bỏ đi một phần tử | `n - 1` | `T(n) = T(n-1) + g(n)` |
| Một lời gọi xử lý một nửa | `⌊n/2⌋` | `T(n) = T(⌊n/2⌋) + g(n)` |
| Hai lời gọi xử lý hai nửa | khoảng `n/2` mỗi lời gọi | `T(n) = 2T(n/2) + g(n)` |
| Hai lời gọi xử lý hai phần tùy dữ liệu | `k` và `n-k-1` | `T(n) = T(k) + T(n-k-1) + g(n)` |
| `a` lời gọi, mỗi lời gọi cỡ `n/b` | `n/b` | `T(n) = aT(n/b) + g(n)` |

Nếu kích thước không chia hết, có thể dùng `⌊n/2⌋` và `⌈n/2⌉`. Khi phân tích tiệm cận, sai khác làm tròn thường không thay đổi bậc tăng trưởng, nhưng phải giữ đúng kích thước nếu đang lập truy hồi chính xác.

Không phải các lời gọi con luôn có cùng kích thước. Chẳng hạn, thuật toán phân hoạch có thể tạo một đoạn trái dài `k` và một đoạn phải dài `n-k-1`. Khi `k` phụ thuộc dữ liệu đầu vào, cần xét trường hợp tốt, xấu hoặc kỳ vọng tương ứng.

## 5. Ví dụ 1: đệ quy tuyến tính giảm kích thước một đơn vị

Xét hàm tính tổng các số từ 1 đến `n` bằng đệ quy:

```python
def sum_to(n):
    if n <= 0:
        return 0
    return n + sum_to(n - 1)
```

Với `n > 0`, lời gọi hiện tại thực hiện một số thao tác hằng số: kiểm tra điều kiện, cộng `n` với kết quả và tạo một lời gọi con có kích thước `n-1`. Vì vậy:

\[
T(n) = T(n-1) + \Theta(1),\qquad T(0)=\Theta(1).
\]

Khai triển một vài bước:

\[
\begin{aligned}
T(n) &= T(n-1) + c\\
     &= T(n-2) + 2c\\
     &= T(n-3) + 3c\\
     &\ \vdots\\
     &= T(0) + nc.
\end{aligned}
\]

Do đó `T(n) = Θ(n)`. Mỗi lời gọi chỉ tạo một lời gọi con, nhưng số lời gọi nối tiếp nhau tỷ lệ với `n`.

Ví dụ này cho thấy khi một lời gọi giảm kích thước từ `n` xuống `n-1`, cây đệ quy có dạng một đường thẳng. Tổng chi phí là tổng chi phí cục bộ trên `n` mức.

## 6. Ví dụ 2: tìm kiếm nhị phân chỉ tạo một lời gọi con

Tìm kiếm nhị phân trên mảng đã sắp xếp so sánh khóa cần tìm với phần tử giữa. Nếu chưa tìm thấy, thuật toán chỉ tiếp tục trong một nửa mảng.

```python
def binary_search(values, target, left, right):
    if left > right:
        return -1

    mid = (left + right) // 2
    if values[mid] == target:
        return mid
    if target < values[mid]:
        return binary_search(values, target, left, mid - 1)
    return binary_search(values, target, mid + 1, right)
```

Mỗi lời gọi làm số phép so sánh và phép tính chỉ số ở mức hằng số. Nó tạo tối đa một lời gọi con có kích thước xấp xỉ `n/2`:

\[
T(n) = T(\lfloor n/2\rfloor) + \Theta(1),
\qquad T(0)=\Theta(1).
\]

Sau `j` lần chia đôi, kích thước còn khoảng `n/2^j`. Dừng khi:

\[
\frac{n}{2^j} \le 1
\quad\Longrightarrow\quad
j \ge \log_2 n.
\]

Vì vậy, số mức là `Θ(log n)` và thời gian chạy là `Θ(log n)`. Điều kiện mảng đã sắp xếp là một phần của đặc tả; nếu phải sắp xếp trước, cần cộng chi phí tiền xử lý vào tổng thời gian.

## 7. Ví dụ 3: merge sort tạo hai lời gọi con và công việc gộp

Merge sort chia mảng thành hai nửa, sắp xếp từng nửa rồi gộp hai dãy đã sắp xếp. Một lời gọi kích thước `n` tạo hai lời gọi con, mỗi lời gọi xử lý khoảng `n/2` phần tử. Sau khi cả hai trả về, bước gộp duyệt tổng cộng `n` phần tử.

```text
MERGE-SORT(A)
    if length(A) <= 1
        return A

    chia A thành L và R
    L_sorted = MERGE-SORT(L)
    R_sorted = MERGE-SORT(R)
    return MERGE(L_sorted, R_sorted)
```

Mỗi lời gọi có chi phí cục bộ `Θ(n)` cho việc chia/gộp (trong mô hình mảng và phép gộp tuyến tính), cùng hai lời gọi con kích thước gần `n/2`:

\[
T(n) = 2T(n/2) + \Theta(n),
\qquad T(1)=\Theta(1).
\]

Ở mỗi mức của cây đệ quy, tổng kích thước các đoạn được xử lý là `n`, nên tổng chi phí cục bộ mỗi mức là `Θ(n)`. Cây có `Θ(log n)` mức, do đó:

\[
T(n) = \Theta(n\log n).
\]

Ở đây, `2T(n/2)` biểu diễn công việc của hai bài toán con; `Θ(n)` biểu diễn bước gộp của lời gọi hiện tại. Nếu chỉ ghi `2T(n/2)` mà bỏ bước gộp, mô hình sẽ thiếu một phần quan trọng của thuật toán.

## 8. Ví dụ 4: Fibonacci đệ quy tạo hai lời gọi có kích thước khác nhau

Phiên bản đệ quy trực tiếp của Fibonacci:

```python
def fib(n):
    if n <= 1:
        return n
    return fib(n - 1) + fib(n - 2)
```

Với `n > 1`, lời gọi hiện tại thực hiện một số thao tác hằng số và tạo hai lời gọi con có kích thước `n-1` và `n-2`:

\[
T(n) = T(n-1) + T(n-2) + \Theta(1),
\qquad T(0)=T(1)=\Theta(1).
\]

Không thể thay hai lời gọi này bằng `2T(n/2)`, vì kích thước con không phải một nửa của `n`. Các lời gọi bị lặp lại nhiều lần, khiến số nút của cây đệ quy tăng theo hàm mũ. Nghiệm có bậc `Θ(φ^n)`, với `φ = (1+√5)/2` là tỷ lệ vàng.

Nếu dùng kỹ thuật ghi nhớ (memoization), mỗi giá trị `fib(i)` chỉ được tính một lần. Khi đó, có `n+1` trạng thái và mỗi trạng thái làm lượng công việc hằng số ngoài các lần tra cứu, nên thời gian giảm còn `Θ(n)`. Việc thay đổi cách lưu kết quả làm thay đổi cấu trúc công việc, vì vậy phải xây dựng truy hồi mới cho phiên bản đã ghi nhớ.

## 9. Ví dụ 5: quicksort và kích thước con phụ thuộc dữ liệu

Quicksort chọn một pivot, phân hoạch các phần tử thành hai phía, rồi gọi đệ quy trên hai phía đó. Nếu phía trái có `k` phần tử, phía phải có `n-k-1` phần tử, ta có:

\[
T(n) = T(k) + T(n-k-1) + \Theta(n).
\]

Chi phí `Θ(n)` là bước phân hoạch. Giá trị `k` phụ thuộc vị trí pivot sau phân hoạch và dữ liệu đầu vào.

**Trường hợp cân bằng:** nếu pivot chia gần đều, hai bài toán con có kích thước khoảng `n/2`:

\[
T(n) = 2T(n/2) + \Theta(n) = \Theta(n\log n).
\]

**Trường hợp lệch tối đa:** nếu pivot luôn là phần tử nhỏ nhất hoặc lớn nhất, một bài toán con có kích thước `n-1`, bài toán còn lại rỗng:

\[
T(n) = T(n-1) + \Theta(n) = \Theta(n^2).
\]

Vì thế, chỉ viết một truy hồi `2T(n/2) + Θ(n)` sẽ không mô tả được mọi đầu vào của quicksort. Cần nêu giả định về cách chọn pivot hoặc xác định rõ đang xét trường hợp xấu nhất, tốt nhất hay kỳ vọng.

## 10. Từ một lời gọi đến cây đệ quy

Một truy hồi mô tả tổng chi phí theo cấu trúc lời gọi. Có thể đọc nó như một cây:

- Gốc là lời gọi ban đầu có kích thước `n`.
- Mỗi nút có chi phí cục bộ `g(s)` nếu kích thước nút là `s`.
- Các con của nút là những lời gọi con có kích thước `s₁, s₂, ...`.
- Tổng thời gian là tổng chi phí cục bộ của mọi nút trong cây.

Ví dụ với `T(n) = 2T(n/2) + cn`, mỗi mức có tổng chi phí cục bộ xấp xỉ `cn`. Với `T(n) = T(n-1) + c`, cây chỉ có một nút trên mỗi mức và có `n` mức. Cách nhìn này giúp kiểm tra xem truy hồi đã phản ánh đủ số lời gọi và kích thước của từng lời gọi hay chưa.

## 11. Các lỗi thường gặp khi lập truy hồi

**Dùng kích thước đầu vào ban đầu cho mọi lời gọi.** Lời gọi con thường nhận một phần dữ liệu nhỏ hơn. Cần xác định kích thước thật của phần đó.

**Bỏ sót chi phí cục bộ.** Chia mảng, phân hoạch, gộp kết quả hoặc sao chép dữ liệu đều có thể tốn thời gian. Những thao tác này phải nằm trong `g(n)`.

**Đếm trùng công việc đệ quy.** `g(n)` chỉ tính phần việc của lời gọi hiện tại, không tính thời gian bên trong các lời gọi con.

**Giả định mọi bài toán con bằng nhau.** Kích thước con có thể là `k` và `n-k-1`, hoặc thay đổi theo dữ liệu. Cần mô hình hóa đúng thay vì tự động dùng `aT(n/b)`.

**Bỏ qua trường hợp cơ sở.** Truy hồi cần điểm dừng và chi phí giải trực tiếp. Nếu không có trường hợp cơ sở hợp lệ, ta chưa mô tả được thuật toán hoàn chỉnh.

**Nhầm số lời gọi với độ sâu.** Số nút của cây thường liên quan tổng công việc; độ sâu lớn nhất liên quan số lời gọi đang hoạt động và bộ nhớ ngăn xếp.

**Không nói rõ trường hợp đang phân tích.** Với thuật toán phụ thuộc dữ liệu như quicksort, truy hồi trường hợp xấu nhất và kỳ vọng có thể khác nhau.

## 12. Quy trình mô hình hóa một lời gọi

Khi gặp thuật toán đệ quy mới, hãy thực hiện lần lượt:

1. **Chọn thước đo kích thước:** xác định `n` là số phần tử, số bit, số nút hay đại lượng nào.
2. **Xác định trường hợp cơ sở:** khi nào không gọi đệ quy nữa và chi phí tại đó là bao nhiêu?
3. **Tách công việc cục bộ:** liệt kê so sánh, duyệt, chia, gộp, sao chép hoặc cấp phát trong lời gọi hiện tại.
4. **Đếm số lời gọi con:** một, hai hay số lượng phụ thuộc `n`?
5. **Tìm kích thước từng lời gọi con:** ghi rõ `n-1`, `n/2`, `k`, `n-k-1` hoặc biểu thức phù hợp.
6. **Viết hệ thức truy hồi:** cộng chi phí cục bộ với chi phí của tất cả lời gọi con.
7. **Nêu giả định:** kích thước chia đều, pivot ngẫu nhiên, trường hợp xấu nhất hay đầu vào có cấu trúc đặc biệt.
8. **Kiểm tra bằng vài kích thước nhỏ:** đối chiếu số lời gọi và các bước của mã với truy hồi đã lập.

Một lời gọi đệ quy có thể được mô hình hóa rõ ràng khi ta biết nó đang xử lý bài toán cỡ nào, tự làm bao nhiêu việc và tạo ra những bài toán con nào. Từ mô hình đó, hệ thức truy hồi trở thành bản mô tả định lượng của thuật toán, là nền tảng để tiếp tục giải truy hồi và phân tích thời gian, bộ nhớ.
