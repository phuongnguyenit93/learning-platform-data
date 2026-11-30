# Chứng minh thuật toán đệ quy bằng quy nạp

Một hàm đệ quy gọi lại chính nó để giải bài toán nhỏ hơn. Khi hàm trả kết quả đúng ở một vài ví dụ, ta vẫn chưa biết nó có đúng với **mọi đầu vào hợp lệ** hay không. Đặc biệt, một lỗi trong điều kiện dừng hoặc cách giảm kích thước bài toán có thể chỉ xuất hiện ở đầu vào lớn hoặc trường hợp biên.

**Quy nạp toán học** cung cấp một phương pháp chứng minh có hệ thống: xác lập kết quả ở trường hợp cơ sở, giả sử những lời gọi trên bài toán nhỏ hơn là đúng, rồi chứng minh lời gọi hiện tại cũng đúng. Để chứng minh một thuật toán đệ quy **đúng hoàn toàn**, ta còn phải chỉ ra rằng quá trình đệ quy **thực sự kết thúc**.

Bài thuộc chương **Độ đúng chương trình** của **COMPUTER_SCIENCE_FUNDAMENTALS**. Nội dung kết nối tư duy tính toán, logic, thuật toán, cấu trúc dữ liệu, độ phức tạp với hành vi chương trình trên hệ điều hành, mạng và cơ sở dữ liệu. Trọng tâm là **cách lập luận về độ đúng**, không chỉ cách viết cú pháp đệ quy.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **tính đúng bộ phận** (*partial correctness*), **tính dừng** (*termination*) và **tính đúng hoàn toàn** (*total correctness*).
2. Viết **hợp đồng hàm** với miền đầu vào, tiền điều kiện, hậu điều kiện và giả định của thuật toán.
3. Sử dụng **quy nạp thường**, **quy nạp mạnh** và **quy nạp theo cấu trúc** cho các kiểu đệ quy khác nhau.
4. Chứng minh mỗi lời gọi đệ quy áp dụng cho một bài toán **nhỏ hơn theo một độ đo được xác định rõ**.
5. Chứng minh độ đúng của những thuật toán đệ quy như giai thừa, tính tổng, tìm kiếm nhị phân, merge sort và thuật toán Euclid.
6. Phân biệt **chứng minh độ đúng** với **phân tích thời gian/bộ nhớ** và với **kiểm thử trên một tập dữ liệu hữu hạn**.
7. Nhận diện các lỗi suy luận thường gặp: giả thiết quy nạp quá yếu, trường hợp cơ sở thiếu, không giảm kích thước và bỏ qua dữ liệu bị thay đổi.

## 2. Đệ quy nhìn từ hợp đồng chương trình

Hãy xét hàm tính giai thừa:

```python
def factorial(n: int) -> int:
    if n == 0:
        return 1
    return n * factorial(n - 1)
```

Với `n = 4`, hàm thực hiện các lời gọi `factorial(4)`, `factorial(3)`, `factorial(2)`, `factorial(1)`, `factorial(0)` rồi trả kết quả ngược trở lại. Trực giác cho thấy `4! = 24`. Nhưng để chứng minh hàm **đúng**, cần xác định:

- **Đầu vào hợp lệ:** `n` là số nguyên không âm.
- **Đầu ra mong muốn:** `factorial(n) = n!`, với `0! = 1`.
- **Điều kiện dừng:** trường hợp `n = 0` không gọi đệ quy nữa.
- **Điều kiện tiến triển:** khi `n > 0`, lời gọi con nhận `n - 1`, nhỏ hơn n.

Nếu cho phép `n = -1` mà không có kiểm tra, chuỗi lời gọi `-1, -2, -3, ...` sẽ không gặp trường hợp `n = 0`. Vì thế, một lời chứng minh chỉ đúng trên `n ≥ 0` **không** chứng minh chương trình đúng với mọi số nguyên.

### 2.1. Tiền điều kiện và hậu điều kiện

Một **tiền điều kiện** (*precondition*) mô tả trạng thái đầu vào được phép giả định. Một **hậu điều kiện** (*postcondition*) nêu điều phải đúng khi chương trình hoàn thành theo hợp đồng.

Ví dụ:

```text
Hàm: factorial(n)
Tiền điều kiện: n là số nguyên, n >= 0
Hậu điều kiện: trả về n!
Tính dừng: với mọi n hợp lệ, số lời gọi là hữu hạn
```

Có thể viết dưới dạng gợi nhớ của **bộ ba Hoare**:

```text
{ n là số nguyên không âm }  factorial(n)  { result = n! }
```

Ký pháp này không tự chứng minh chương trình đúng. Nó giúp xác định **điều phải chứng minh**; cần thêm lập luận về các bước tính toán và tính dừng.

### 2.2. Lời gọi đệ quy được chứng minh như một giả thiết có điều kiện

Trong chứng minh, ta không nói “hàm gọi chính nó nên chắc chắn đúng”. Ta nói:

> Giả sử lời gọi trên **bài toán nhỏ hơn và hợp lệ** trả đúng kết quả. Khi đó, các bước còn lại của lời gọi hiện tại có tạo ra kết quả đúng không?

Giả thiết quy nạp **không được áp dụng tùy ý** cho lời gọi cùng kích thước, lớn hơn, hoặc ra ngoài miền tiền điều kiện. Đây là nguyên tắc quan trọng nhất của lập luận về đệ quy.

## 3. Tính đúng bộ phận khác tính đúng hoàn toàn

Hai khẳng định sau không tương đương:

1. **Tính đúng bộ phận:** nếu chương trình kết thúc bình thường, kết quả của nó thỏa hậu điều kiện.
2. **Tính dừng:** chương trình thực sự kết thúc trên mọi đầu vào thỏa tiền điều kiện.

**Tính đúng hoàn toàn = tính đúng bộ phận + tính dừng** trong mô hình thực thi và hợp đồng đã nêu.

Ví dụ:

```python
def bad_factorial(n: int) -> int:
    if n == 0:
        return 1
    return n * bad_factorial(n)
```

Nếu `n > 0`, hàm gọi lại chính nó **với n không đổi**. Không thể dùng giả thiết quy nạp cho `n - 1` vì mã nguồn không tạo lời gọi đó. Với mọi đầu vào dương, hàm không kết thúc bình thường trong mô hình đệ quy lý tưởng; ở Python thực tế, nó sẽ đụng giới hạn độ sâu lời gọi và phát sinh ngoại lệ.

Một phát biểu tính đúng bộ phận có thể trở nên **đúng một cách rỗng** khi chương trình không bao giờ trả kết quả. Vì thế, một chứng minh đáng tin cậy không được bỏ qua tính dừng.

### 3.1. “Kết thúc” trong toán học và trong môi trường thực thi

Một chứng minh toán học có thể cho thấy thuật toán có **số bước hữu hạn** với mọi đầu vào hợp lệ. Điều đó chưa bảo đảm chương trình chạy thành công trong một môi trường có:

- Giới hạn **độ sâu ngăn xếp**.
- Giới hạn **bộ nhớ** hoặc thời gian.
- Kiểu số nguyên có **độ rộng cố định** và nguy cơ tràn.
- Lỗi I/O, mạng, hệ điều hành hoặc dữ liệu bị thay đổi đồng thời.

Khi chứng minh, hãy nêu rõ **mô hình tính toán** (chẳng hạn số nguyên toán học không tràn, đủ tài nguyên, dữ liệu đầu vào bất biến). Sau đó mới đánh giá các bảo đảm bổ sung ở mức triển khai.

## 4. Nhắc lại quy nạp toán học

### 4.1. Quy nạp thường (*ordinary/weak induction*)

Muốn chứng minh mệnh đề `P(n)` đúng với mọi số nguyên `n ≥ n₀`, ta thực hiện:

**Bước cơ sở:** chứng minh `P(n₀)` đúng.

**Bước quy nạp:** với một `n ≥ n₀` bất kỳ, **giả sử `P(n)` đúng** rồi chứng minh `P(n+1)` đúng.

Ví dụ, chứng minh:

```text
1 + 2 + ... + n = n(n+1)/2 với n >= 0
```

- Cơ sở `n = 0`: tổng rỗng bằng 0; công thức cũng cho 0.
- Giả sử công thức đúng ở n.
- Ở `n+1`:

```text
1 + 2 + ... + n + (n+1)
= n(n+1)/2 + (n+1)
= (n+1)(n+2)/2.
```

Vậy công thức đúng với mọi `n ≥ 0`. Trong chứng minh thuật toán, cách lập luận tương tự giúp chuyển từ **đúng ở lời gọi con** sang **đúng ở lời gọi cha**.

### 4.2. Quy nạp mạnh (*strong induction*)

Với quy nạp mạnh, để chứng minh `P(n)`, ta được giả sử:

```text
P(n₀), P(n₀+1), ..., P(n-1) đều đúng.
```

Điều này hữu ích khi một lời gọi tại kích thước n không nhất thiết chỉ gọi kích thước `n - 1`, mà có thể gọi **nhiều kích thước nhỏ hơn**, chẳng hạn hai nửa trong merge sort hoặc `n - 1` và `n - 2` trong Fibonacci.

Quy nạp thường và mạnh có sức chứng minh tương đương trên số tự nhiên khi dùng đúng cách. Quy nạp mạnh chỉ giúp **viết giả thiết phù hợp hơn** với các thuật toán chia để trị hoặc nhiều nhánh.

### 4.3. Quy nạp theo cấu trúc (*structural induction*)

Không phải mọi dữ liệu đệ quy đều được mô tả tốt bằng một số n. Danh sách, cây nhị phân và biểu thức cú pháp có **cấu trúc được tạo từ các cấu trúc con**.

Ví dụ, một cây nhị phân có thể là:

```text
Tree = Empty
     | Node(value, left_tree, right_tree)
```

Muốn chứng minh một tính chất cho mọi cây hữu hạn:

1. Chứng minh tính chất đúng với `Empty`.
2. Giả sử đúng cho `left_tree` và `right_tree`.
3. Chứng minh đúng cho `Node(value, left_tree, right_tree)`.

Đây là **quy nạp theo cách xây dựng dữ liệu**. Nó rất tự nhiên cho các thuật toán duyệt cây, đếm nút và tính chiều cao.

## 5. Mối liên hệ giữa lời gọi đệ quy và bước quy nạp

Có thể đặt các thành phần của mã và chứng minh cạnh nhau:

| Trong thuật toán đệ quy | Trong chứng minh |
| --- | --- |
| Trường hợp cơ sở không gọi đệ quy | **Bước cơ sở** |
| Lời gọi trên đầu vào nhỏ hơn | **Giả thiết quy nạp** áp dụng cho đầu vào con |
| Ghép kết quả các lời gọi con | **Bước quy nạp** |
| Kích thước giảm về miền có thứ tự tốt | **Chứng minh tính dừng** |
| Kiểm tra đầu vào hợp lệ | **Tiền điều kiện** cho mọi lời gọi |
| Kiểm tra hoặc trả giá trị mong muốn | **Hậu điều kiện** |

Một sơ đồ suy luận:

```mermaid
flowchart TD
    A["Bài toán kích thước n"] --> B{"Là trường hợp cơ sở?"}
    B -->|Có| C["Tính trực tiếp và chứng minh đúng"]
    B -->|Không| D["Sinh bài toán con nhỏ hơn"]
    D --> E["Áp dụng giả thiết quy nạp cho lời gọi con"]
    E --> F["Ghép kết quả; chứng minh hậu điều kiện"]
    F --> G["Chứng minh độ đo giảm và không có đệ quy vô hạn"]
```

Sơ đồ nhấn mạnh hai nghĩa vụ độc lập: **kết quả đúng nếu con đúng**, và **chuỗi lời gọi phải đi đến cơ sở**.

## 6. Khuôn mẫu chứng minh một thuật toán đệ quy

Một cách trình bày có thể dùng lại:

### 6.1. Xác định phát biểu cần chứng minh

Nêu rõ `P(x)`: “Với đầu vào hợp lệ x, hàm trả kết quả thỏa đặc tả S(x)”.

Nếu x là mảng, nên nói rõ mảng được phép rỗng hay không, có được sửa tại chỗ không, có cần giữ thứ tự của các phần tử bằng nhau không.

### 6.2. Chọn một độ đo giảm

Định nghĩa `μ(x)` là **độ đo** (*ranking function/variant*), thường là số nguyên không âm:

```text
μ(x) >= 0.
Mỗi lời gọi con x' thỏa μ(x') < μ(x).
```

Ví dụ:

- Giai thừa: `μ(n) = n`.
- Tìm kiếm nhị phân: `μ(lo, hi) = hi - lo`.
- Merge sort: `μ(a) = len(a)`.
- Đếm nút của cây: `μ(tree) = số nút`.
- Euclid: với `b > 0`, `μ(a,b) = b`, vì số dư nhỏ hơn b.

Vì không có chuỗi giảm vô hạn trong tập số nguyên không âm, đệ quy sẽ đến một trường hợp cơ sở, nếu mỗi bước thực hiện công việc hữu hạn.

### 6.3. Chứng minh trường hợp cơ sở

Kiểm tra mã ở mọi đầu vào có thể dừng trực tiếp. Ví dụ, nếu hàm có hai nhánh cơ sở `n = 0` và `n = 1`, cần chứng minh **cả hai**; bỏ sót một nhánh có thể để lại lỗ hổng.

### 6.4. Nêu giả thiết quy nạp đúng miền

Giả sử hàm **đúng cho những đầu vào con nhỏ hơn**, đáp ứng tiền điều kiện. Nếu chương trình tạo lời gọi con sai kiểu, ngoài phạm vi, hoặc bằng chính kích thước hiện tại, không được sử dụng giả thiết ấy.

### 6.5. Chứng minh bước quy nạp

Phân tích từng nhánh rẽ:

- Thuật toán tạo **những bài toán con nào**?
- Theo giả thiết, kết quả của các lời gọi con có thuộc tính gì?
- Các bước còn lại **biến kết quả con thành kết quả đúng của bài toán gốc** như thế nào?
- Có phần tử bị bỏ sót, tính hai lần hoặc thay đổi ngoài ý muốn không?

### 6.6. Hoàn tất chứng minh dừng và kết luận

Chỉ ra độ đo giảm, không âm, và mọi chuỗi lời gọi đều đến cơ sở. Kết luận tính đúng **hoàn toàn** trong phạm vi đầu vào, mô hình số học và tài nguyên đã được nêu.

## 7. Ví dụ 1: chứng minh hàm giai thừa

**Bài toán:** với `n` nguyên không âm, tính `n!`:

```text
0! = 1
n! = n × (n-1)! nếu n >= 1
```

Cài đặt có kiểm tra đầu vào:

```python
def factorial(n: int) -> int:
    if isinstance(n, bool) or not isinstance(n, int) or n < 0:
        raise ValueError("n phải là số nguyên không âm")

    if n == 0:
        return 1
    return n * factorial(n - 1)


assert factorial(0) == 1
assert factorial(1) == 1
assert factorial(4) == 24
assert factorial(6) == 720
```

### 7.1. Phát biểu quy nạp

`P(n)`: “`factorial(n)` trả về đúng `n!` với `n ≥ 0`”.

**Cơ sở `n = 0`:** hàm trả 1, đúng bằng `0!`.

**Giả thiết quy nạp:** với `n ≥ 1`, giả sử `factorial(n-1) = (n-1)!`. Đầu vào con `n-1` là số nguyên không âm, nên hợp lệ.

**Bước quy nạp:** hàm trả:

```text
n × factorial(n-1)
= n × (n-1)!        (giả thiết quy nạp)
= n!                (định nghĩa giai thừa)
```

Vì thế, `P(n)` đúng nếu `P(n-1)` đúng. Kết hợp với cơ sở, suy ra `P(n)` đúng với mọi `n ≥ 0`.

### 7.2. Chứng minh dừng

Với `n > 0`, lời gọi con nhận `n-1`. Dãy:

```text
n, n-1, n-2, ..., 1, 0
```

giảm nghiêm ngặt và gồm các số nguyên không âm. Sau đúng n lần giảm, ta tới `n=0`, nhánh cơ sở không gọi thêm. Vì vậy hàm dừng trong mô hình có đủ tài nguyên.

### 7.3. Chi phí thuật toán

Từ mã:

```text
T(0) = O(1)
T(n) = T(n-1) + O(1), với n >= 1
```

Nếu mỗi phép nhân được xem là thao tác có chi phí hằng số, `T(n) = O(n)`, ngăn xếp đệ quy `O(n)`. **Đó là phân tích độ phức tạp**, tách biệt với chứng minh trả đúng `n!`.

Với số nguyên rất lớn, phép nhân có chi phí phụ thuộc số bit; tổng chi phí theo bit không còn đơn giản là `O(n)`. Ở Python, n lớn còn có thể gặp giới hạn đệ quy, dù công thức toán học đúng.

## 8. Ví dụ 2: tính tổng từ 1 đến n

Ta muốn tính:

```text
S(n) = 1 + 2 + ... + n, với n >= 0.
S(0) = 0.
```

Hàm đệ quy:

```python
def sum_to(n: int) -> int:
    if isinstance(n, bool) or not isinstance(n, int) or n < 0:
        raise ValueError("n phải là số nguyên không âm")
    if n == 0:
        return 0
    return n + sum_to(n - 1)


assert sum_to(0) == 0
assert sum_to(1) == 1
assert sum_to(5) == 15
```

Muốn chứng minh **hậu điều kiện mạnh hơn**:

```text
sum_to(n) = n(n+1)/2.
```

**Cơ sở:** `sum_to(0) = 0 = 0×1/2`.

**Bước quy nạp:** giả sử `sum_to(n-1) = (n-1)n/2` với `n ≥ 1`. Khi đó:

```text
sum_to(n)
= n + sum_to(n-1)
= n + (n-1)n/2
= n(n+1)/2.
```

**Tính dừng:** độ đo n giảm 1 đến 0. Vậy hàm trả đúng công thức với mọi đầu vào hợp lệ.

### 8.1. Tại sao cần ghi rõ phát biểu quy nạp?

Nếu chỉ phát biểu “`sum_to(n)` trả về **một số nguyên**”, giả thiết ấy quá yếu để chứng minh công thức tổng. Giả thiết quy nạp cần **đủ mạnh để suy ra hậu điều kiện** của bước cha.

Trong chứng minh nhiều thuộc tính cùng lúc, có thể phải **tăng cường phát biểu** bằng cách chứng minh thêm bất biến hoặc tính chất phụ. Đây là một kỹ năng chung của chứng minh đệ quy và chứng minh bất biến vòng lặp.

## 9. Ví dụ 3: tìm kiếm nhị phân đệ quy

**Bài toán:** cho mảng `a` đã **sắp tăng không giảm** và giá trị `target`, trả về **một chỉ số** có `a[index] = target`, hoặc `None` nếu không tồn tại.

Ta sử dụng khoảng **nửa mở** `[lo, hi)`: bao gồm lo nhưng không bao gồm hi.

### 9.1. Cài đặt

```python
from collections.abc import Sequence


def binary_search(a: Sequence[int], target: int) -> int | None:
    """Đòi hỏi a tăng không giảm; trả một vị trí hoặc None."""
    def search(lo: int, hi: int) -> int | None:
        if lo >= hi:
            return None

        mid = lo + (hi - lo) // 2
        if a[mid] == target:
            return mid
        if a[mid] < target:
            return search(mid + 1, hi)
        return search(lo, mid)

    return search(0, len(a))


assert binary_search([], 7) is None
assert binary_search([1, 3, 5, 7, 9], 5) == 2
assert binary_search([1, 3, 5, 7, 9], 4) is None
assert binary_search([2], 2) == 0

duplicates = [1, 2, 2, 2, 4]
index = binary_search(duplicates, 2)
assert index is not None and duplicates[index] == 2
```

Đây là thuật toán **tìm một vị trí**, không bảo đảm vị trí đầu tiên của các phần tử trùng. Hàm cũng **không tự kiểm tra** tiền điều kiện đã sắp xếp; dùng nó với mảng chưa sắp xếp làm mất cơ sở của chứng minh.

### 9.2. Bất biến của bài toán con

Với lời gọi `search(lo, hi)`, ta cần mệnh đề:

> Trong một mảng đã sắp xếp, `search(lo, hi)` trả về một chỉ số j trong `[lo, hi)` có `a[j]=target` nếu tồn tại; nếu không, trả `None`.

Đây là một phát biểu **mạnh hơn** việc chỉ nói lời gọi ngoài cùng tìm đúng: nó áp dụng cho **mọi khoảng con hợp lệ**. Nhờ vậy, ta được dùng nó khi đệ quy vào nửa trái hoặc nửa phải.

### 9.3. Quy nạp mạnh theo độ dài khoảng

Đặt `k = hi - lo`.

**Cơ sở `k = 0`:** khoảng rỗng, không có chỉ số cần tìm; hàm trả `None`, đúng.

**Bước quy nạp:** xét khoảng có `k > 0` và giả sử mệnh đề đúng với mọi khoảng có độ dài nhỏ hơn k.

Chọn `mid` nằm trong khoảng.

- Nếu `a[mid] == target`, trả mid; kết quả hiển nhiên là một vị trí hợp lệ.
- Nếu `a[mid] < target`, do mảng tăng không giảm nên với mọi `j ≤ mid` trong khoảng, `a[j] ≤ a[mid] < target`. Không có nghiệm ở nửa trái hoặc mid. Bài toán còn lại đúng là `[mid+1, hi)`.
- Nếu `a[mid] > target`, với mọi `j ≥ mid` trong khoảng, `a[j] ≥ a[mid] > target`. Không có nghiệm ở mid hay nửa phải. Bài toán còn lại đúng là `[lo, mid)`.

Hai khoảng con có độ dài **nhỏ hơn k**, nên theo giả thiết quy nạp, lời gọi con trả kết quả đúng hoặc `None` theo đúng tình trạng của khoảng ấy.

Do các phần bị loại **chắc chắn không chứa target**, kết quả của lời gọi con cũng là kết quả đúng của lời gọi cha. Vậy mệnh đề đúng cho k.

### 9.4. Chứng minh dừng và độ phức tạp

Với `lo < hi`:

```text
mid = lo + floor((hi-lo)/2).
```

Khi gọi nửa trái `[lo,mid)`, độ dài nhỏ hơn `hi-lo`. Khi gọi nửa phải `[mid+1,hi)`, độ dài cũng nhỏ hơn. Độ đo `k≥0` giảm nghiêm ngặt, nên đệ quy dừng.

Độ dài khoảng bị giảm xấp xỉ một nửa ở mỗi bước. Với phép truy cập mảng và so sánh hằng số:

```text
T(n) = T(floor(n/2)) + O(1) = O(log n)
```

Độ sâu ngăn xếp cũng `O(log n)`. Không nhầm **hàm đúng vì chứng minh loại bỏ phần tử an toàn** với **hàm nhanh vì kích thước khoảng giảm khoảng một nửa**: đây là hai lập luận khác nhau.

## 10. Ví dụ 4: merge sort và hai thuộc tính phải chứng minh

**Merge sort** (*sắp xếp trộn*) chia mảng thành hai phần, đệ quy sắp xếp từng phần, rồi trộn hai phần đã sắp xếp.

Một chứng minh **chỉ nói đầu ra có thứ tự tăng** là **chưa đủ**: thuật toán trả mảng rỗng cho mọi đầu vào cũng “đã sắp xếp” nhưng làm mất dữ liệu!

Hậu điều kiện đầy đủ cần ít nhất:

1. **Sorted:** đầu ra tăng không giảm.
2. **Permutation:** đầu ra là một **hoán vị theo số lần xuất hiện** của đầu vào; không mất, không thêm, không nhân bản phần tử.

### 10.1. Hàm trộn hai dãy đã sắp xếp

```python
from collections.abc import Sequence


def merge(left: Sequence[int], right: Sequence[int]) -> list[int]:
    """Tiền điều kiện: left, right đã tăng không giảm."""
    i, j = 0, 0
    result: list[int] = []

    while i < len(left) and j < len(right):
        if left[i] <= right[j]:
            result.append(left[i])
            i += 1
        else:
            result.append(right[j])
            j += 1

    result.extend(left[i:])
    result.extend(right[j:])
    return result


def merge_sort(values: Sequence[int]) -> list[int]:
    if len(values) <= 1:
        return list(values)

    mid = len(values) // 2
    left = merge_sort(values[:mid])
    right = merge_sort(values[mid:])
    return merge(left, right)


assert merge_sort([]) == []
assert merge_sort([4]) == [4]
assert merge_sort([5, 1, 4, 1, 3]) == [1, 1, 3, 4, 5]
assert merge_sort([9, 7, 5, 3, 1]) == [1, 3, 5, 7, 9]
```

### 10.2. Chứng minh bổ trợ: `merge` đúng

Với hai dãy đã sắp xếp `L` và `R`, ta chứng minh `merge(L,R)` tạo một dãy tăng không giảm và chứa đúng tất cả phần tử của hai dãy.

Một **bất biến vòng lặp** trong hàm `merge`:

> Sau mỗi vòng, `result` chứa đúng `i` phần tử đầu của L và `j` phần tử đầu của R, theo thứ tự tăng không giảm; mọi phần tử còn lại chưa lấy không nhỏ hơn phần tử cuối của result (nếu result không rỗng).

**Khởi tạo:** `result=[]` và `i=j=0`; bất biến đúng.

**Duy trì:** vì L và R đều đã sắp, hai phần tử đầu chưa lấy là hai ứng viên nhỏ nhất trong các phần tử còn lại. Chọn phần tử nhỏ hơn hoặc bằng, nối vào result và tăng đúng một chỉ số. Bất biến vẫn đúng.

**Kết thúc:** khi một dãy hết phần tử, phần còn lại của dãy kia đã sắp và không nhỏ hơn phần tử cuối của result. Nối phần đuôi cho kết quả có thứ tự; mọi phần tử đầu vào được lấy đúng một lần.

Vậy `merge` đúng với hai dãy đầu vào đã sắp. Đây là **bổ đề** (*lemma*) cần dùng trong chứng minh đệ quy của `merge_sort`.

### 10.3. Quy nạp mạnh theo kích thước n

Đặt `P(n)`: “Với mọi mảng `values` độ dài n, `merge_sort(values)` trả một dãy tăng không giảm và là hoán vị của `values`”.

**Cơ sở `n=0`, `n=1`:** hàm trả bản sao đầu vào. Dãy rỗng hoặc một phần tử đã sắp; không có phần tử nào thay đổi.

**Bước quy nạp:** xét `n≥2`, giả sử `P(k)` đúng với mọi `k<n`.

Mảng được chia ở `mid = floor(n/2)`. Hai nửa có độ dài:

```text
floor(n/2) và ceil(n/2).
```

Vì `n≥2`, cả hai độ dài đều **nhỏ hơn n**. Theo giả thiết, lời gọi con trả hai dãy đã sắp và giữ đúng số lần xuất hiện của từng phần tử trong từng nửa.

Theo bổ đề `merge`, trộn chúng cho một dãy tăng không giảm, chứa đúng các phần tử từ hai nửa. Vì hai nửa là một phân hoạch của mảng ban đầu, kết quả cũng chứa đúng các phần tử ban đầu với cùng số lần lặp.

Vậy `P(n)` đúng.

### 10.4. Chứng minh dừng

Độ đo là `n=len(values)`. Ở `n≤1` không có lời gọi con. Ở `n≥2`, cả hai lời gọi con có độ dài nguyên không âm **nhỏ hơn n**. Mọi nhánh đệ quy đều dừng, và số nhánh hữu hạn. Vì thế toàn bộ thuật toán kết thúc.

### 10.5. Tính ổn định và chi phí

Quy tắc `left[i] <= right[j]` ưu tiên phần tử từ nửa trái khi **khóa bằng nhau**. Nếu các phần tử có khóa sắp xếp và danh tính riêng, quy tắc ưu tiên trái giúp **giữ thứ tự tương đối** của các phần tử có cùng khóa, tức tính **ổn định** (*stable sort*), miễn các lời gọi con cũng ổn định.

Đối với mã ví dụ chỉ chứa số nguyên, ta quan sát được số lần xuất hiện của giá trị; muốn kiểm thử tính ổn định cần dùng phần tử mang **khóa và định danh**.

Với phép so sánh hằng số, phương trình thời gian:

```text
T(n) = T(floor(n/2)) + T(ceil(n/2)) + O(n)
     = O(n log n).
```

Bộ nhớ phụ của cách cài đặt dùng mảng trung gian và lát cắt đạt `O(n)` ở mức lưu trữ đỉnh, với ngăn xếp đệ quy `O(log n)`; chi phí sao chép lát cắt cũng đã góp vào tổng thời gian. Không được lấy công thức của một biến thể sắp xếp **tại chỗ** rồi gán nguyên xi cho mọi cách cài đặt merge sort.

## 11. Ví dụ 5: thuật toán Euclid tìm ước chung lớn nhất

**Bài toán:** với hai số nguyên `a,b≥0`, không đồng thời bằng 0, tính **ước chung lớn nhất** `gcd(a,b)`.

Thuật toán Euclid dùng quy tắc:

```text
gcd(a, 0) = a, với a > 0.
gcd(a, b) = gcd(b, a mod b), với b > 0.
```

### 11.1. Cài đặt

```python
def gcd_euclid(a: int, b: int) -> int:
    if (
        isinstance(a, bool) or isinstance(b, bool)
        or not isinstance(a, int) or not isinstance(b, int)
        or a < 0 or b < 0 or (a == 0 and b == 0)
    ):
        raise ValueError("a,b phải là số nguyên không âm, không cùng 0")

    if b == 0:
        return a
    return gcd_euclid(b, a % b)


assert gcd_euclid(48, 18) == 6
assert gcd_euclid(18, 48) == 6
assert gcd_euclid(0, 7) == 7
assert gcd_euclid(13, 13) == 13
```

### 11.2. Bổ đề cốt lõi

Với `b>0`, viết phép chia có dư:

```text
a = qb + r, với 0 <= r < b.
```

Một số nguyên dương d là **ước chung** của a và b khi và chỉ khi **a chia hết cho d và b chia hết cho d**. Vì:

```text
r = a - qb
a = qb + r
```

nếu a và b đều chia hết cho d thì r cũng chia hết cho d; ngược lại, nếu b và r đều chia hết cho d thì a cũng chia hết cho d. Do đó, **tập ước chung dương** của `(a,b)` và `(b,r)` bằng nhau. Hai cặp có cùng ước chung lớn nhất:

```text
gcd(a,b) = gcd(b, a mod b).
```

Đây là phần then chốt của chứng minh **tính đúng**; không thể chỉ nói “gọi đệ quy tới khi b bằng 0” mà bỏ qua vì sao kết quả được bảo toàn.

### 11.3. Quy nạp và tính dừng

Ta có thể sử dụng quy nạp mạnh theo `b` khi `b≥0`.

**Cơ sở `b=0`:** vì đầu vào không cùng 0 nên `a>0`, hàm trả a, chính là `gcd(a,0)`.

**Bước quy nạp `b>0`:** đặt `r=a mod b`, nên `0≤r<b`. Giả sử hàm đúng với cặp đầu vào có đối số thứ hai nhỏ hơn b. Khi đó lời gọi `gcd_euclid(b,r)` trả `gcd(b,r)`; theo bổ đề, giá trị bằng `gcd(a,b)`. Vậy bước hiện tại trả đúng.

**Tính dừng:** đối số thứ hai tạo một chuỗi số nguyên không âm giảm nghiêm ngặt khi nó dương:

```text
b > r >= 0.
```

Sau hữu hạn bước, đối số thứ hai bằng 0. Vì vậy hàm kết thúc.

Ví dụ:

```text
gcd(48,18)
→ gcd(18,12)
→ gcd(12,6)
→ gcd(6,0)
→ 6.
```

Số bước chia lấy dư của Euclid có chặn logarithmic theo kích thước đầu vào trong mô hình tính mỗi phép chia là một thao tác; **chi phí bit** của phép chia số nguyên lớn cần phân tích riêng.

## 12. Quy nạp theo cấu trúc: đếm số nút cây nhị phân

Nhiều thuật toán làm việc trên **cấu trúc dữ liệu đệ quy**: cây cú pháp, cây thư mục, cây biểu thức, cây tìm kiếm nhị phân.

Định nghĩa một cây nhị phân hữu hạn gồm:

- `Empty`: cây rỗng.
- `Node(v, L, R)`: nút chứa v với cây con trái L và phải R.

Đặt số nút:

```text
size(Empty) = 0
size(Node(v,L,R)) = 1 + size(L) + size(R)
```

### 12.1. Cài đặt bằng Python

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Node:
    value: int
    left: "Node | None" = None
    right: "Node | None" = None


def tree_size(root: Node | None) -> int:
    if root is None:
        return 0
    return 1 + tree_size(root.left) + tree_size(root.right)


tree = Node(10, Node(5), Node(20, Node(15), None))
assert tree_size(None) == 0
assert tree_size(tree) == 4
```

### 12.2. Chứng minh theo cấu trúc

Mệnh đề: với mọi cây nhị phân **hữu hạn, không có chu trình**, `tree_size` trả đúng số nút.

**Cơ sở:** cây `None` có 0 nút và hàm trả 0.

**Giả thiết cấu trúc:** hai cây con L, R đã được đếm đúng.

**Bước cấu trúc:** cây có gốc mới gồm **một nút gốc** và tất cả các nút của L, R. Vì cây thực sự không có nút dùng chung giữa hai cây con, tổng số nút bằng `1+size(L)+size(R)`. Hàm trả đúng tổng này nhờ giả thiết cho hai lời gọi con.

**Tính dừng:** mọi cây con thực sự có **ít nút hơn** cây cha. Chuỗi đi xuống các cây con hữu hạn cuối cùng gặp `None`; vậy hàm dừng trong mô hình không giới hạn ngăn xếp.

### 12.3. Một giả định quan trọng: cây không phải đồ thị tùy ý

Nếu một đối tượng có thể tham chiếu ngược về **chính nó** hoặc đến một tổ tiên, cấu trúc có **chu trình** và hàm đệ quy trên có thể chạy mãi. Nếu hai nhánh cùng trỏ đến **một nút chia sẻ**, ta đang xử lý một **đồ thị có hướng** chứ không phải cây theo mô hình “mỗi nút xuất hiện đúng một nơi”; hàm có thể đếm cùng nút nhiều lần.

Muốn đếm **nút phân biệt** của một đồ thị, cần định nghĩa bài toán khác và có thể phải dùng tập `visited`. **Không được lấy chứng minh cho cây rồi áp dụng cho đồ thị có chu trình hoặc nút dùng chung.**

## 13. Đệ quy nhiều lời gọi: Fibonacci và giả thiết quy nạp mạnh

Xét dãy Fibonacci:

```text
F(0) = 0
F(1) = 1
F(n) = F(n-1) + F(n-2), với n >= 2.
```

Hàm đệ quy trực tiếp:

```python
def fib(n: int) -> int:
    if isinstance(n, bool) or not isinstance(n, int) or n < 0:
        raise ValueError("n phải là số nguyên không âm")
    if n <= 1:
        return n
    return fib(n - 1) + fib(n - 2)


assert fib(0) == 0
assert fib(1) == 1
assert fib(7) == 13
```

### 13.1. Chứng minh tính đúng

Đặt `P(n)`: “`fib(n)` trả về `F(n)`”.

**Hai cơ sở:** `n=0` và `n=1` trả đúng 0 và 1.

**Bước quy nạp mạnh:** với `n≥2`, giả sử mọi `fib(k)` đúng khi `0≤k<n`. Hai lời gọi `fib(n-1)` và `fib(n-2)` có đầu vào hợp lệ nhỏ hơn n, nên trả `F(n-1)` và `F(n-2)`. Hàm cộng chúng, được `F(n)` đúng theo định nghĩa.

**Tính dừng:** ở mỗi lời gọi không cơ sở, cả `n-1` và `n-2` đều nhỏ hơn n, không âm; các nhánh cuối cùng tới n bằng 0 hoặc 1. Vì mỗi nút chỉ sinh tối đa hai lời gọi và độ sâu bị chặn bởi n, cây lời gọi hữu hạn.

### 13.2. Đúng nhưng có thể rất chậm

Hàm naïve này tính lại nhiều giá trị:

```text
fib(5)
├── fib(4)
│   ├── fib(3)
│   └── fib(2)
└── fib(3)
    ├── fib(2)
    └── fib(1)
```

`fib(3)` được tính lặp lại. Phương trình thời gian:

```text
T(n) = T(n-1) + T(n-2) + O(1)
```

cho thời gian tăng **theo hàm mũ** (xấp xỉ `Θ(φ^n)` với `φ=(1+√5)/2` trong mô hình thao tác hằng số). Ngăn xếp theo một nhánh sâu nhất dùng `O(n)`.

Sử dụng **memoization** có thể giảm số bài toán con được tính từ rất nhiều xuống n+1, cho thời gian `O(n)` trong mô hình phép cộng hằng số và cần bộ nhớ lưu kết quả. Nhưng lưu cache là **tối ưu hiệu năng**; tính đúng vẫn dựa trên quan hệ truy hồi và giả thiết quy nạp.

## 14. Những cách chọn độ đo giảm khi đệ quy không đơn giản

Không phải thuật toán nào cũng có tham số n giảm trực tiếp 1 đơn vị. Điều cần chứng minh là **không có chuỗi lời gọi giảm vô hạn** theo một quan hệ được sắp tốt (*well-founded relation*).

### 14.1. Độ dài cấu trúc

Với đệ quy trên danh sách:

```text
solve([head] + tail) gọi solve(tail).
```

Độ dài tail ít hơn một so với danh sách ban đầu.

Với đệ quy trên cây hữu hạn, **số nút của cây con** nhỏ hơn số nút cây cha, nếu đó là cây theo cấu trúc đã định nghĩa.

### 14.2. Một khoảng chỉ số

Với tìm kiếm nhị phân, không cần giá trị `target` giảm; khoảng tìm kiếm `hi-lo` giảm. Đây là lý do định nghĩa đúng khoảng `[lo,hi)` giúp chứng minh dễ hơn.

### 14.3. Độ đo nhiều thành phần

Có thuật toán thay đổi hai biến mà **không biến nào giảm trong mọi bước**, nhưng có thể dùng thứ tự từ điển (*lexicographic order*):

```text
μ(state) = (a, b), với a,b là số nguyên không âm.
```

Mỗi bước phải làm:

- `a' < a`; hoặc
- `a' = a` và `b' < b`.

Khi đó cặp giảm theo thứ tự từ điển trên `ℕ×ℕ`, một quan hệ không có chuỗi giảm vô hạn. Không đủ nếu chỉ nói “tổng thể có vẻ tiến triển”; cần nêu **thứ tự và độ đo cụ thể**.

### 14.4. Đệ quy tương hỗ (*mutual recursion*)

Đôi khi hàm A gọi B và B gọi A. Có thể chứng minh **hai mệnh đề đồng thời** bằng quy nạp.

Ví dụ:

```python
def is_even_rec(n: int) -> bool:
    if n == 0:
        return True
    return is_odd_rec(n - 1)


def is_odd_rec(n: int) -> bool:
    if n == 0:
        return False
    return is_even_rec(n - 1)
```

Với **tiền điều kiện n nguyên không âm** ở cả hai hàm, ta chứng minh đồng thời:

```text
E(n): is_even_rec(n) đúng khi và chỉ khi n chẵn.
O(n): is_odd_rec(n) đúng khi và chỉ khi n lẻ.
```

Hai cơ sở ở `n=0` đúng. Ở `n>0`, mỗi hàm gọi hàm kia với `n-1`, nên dùng giả thiết cho cả E và O ở kích thước nhỏ hơn. Độ đo n giảm, vì vậy cả hai chuỗi lời gọi đều dừng. Nếu chỉ chứng minh E mà không biết gì về O, bước quy nạp sẽ thiếu căn cứ.

## 15. Phân biệt chứng minh, kiểm thử và đánh giá thực nghiệm

Ba hoạt động bổ sung cho nhau nhưng không thay thế được nhau:

| Hoạt động | Chứng minh hoặc kiểm tra điều gì? | Giới hạn |
| --- | --- | --- |
| **Chứng minh toán học** | Một mệnh đề đúng cho **mọi đầu vào trong miền đã giả định**, nếu lập luận hợp lệ | Có thể sai nếu mô hình không phản ánh chương trình/hạ tầng thật |
| **Kiểm thử** | Chương trình thực thi đúng trên **các trường hợp đã chạy** | Không tự chứng minh mọi đầu vào đều đúng |
| **Đo hiệu năng** | Thời gian, bộ nhớ và số thao tác quan sát được trong một môi trường | Không tự chứng minh tính đúng hoặc chặn worst-case |

### 15.1. Các ca kiểm thử phù hợp với đệ quy

Với một hàm đệ quy, nên kiểm tra:

1. **Trường hợp cơ sở** và trường hợp ngay sau cơ sở.
2. **Đầu vào rỗng**, một phần tử và những biên đặc biệt của miền.
3. **Đầu vào sai** với chính sách lỗi được đặc tả.
4. **Độ sâu lớn** để quan sát rủi ro tài nguyên.
5. **Cấu trúc lệch** như cây chỉ có một nhánh, hoặc dữ liệu trùng trong sắp xếp.
6. **Tính chất tổng quát**: sắp xếp không làm mất phần tử; kết quả tìm kiếm phải trỏ đúng giá trị; ước chung lớn nhất phải chia hết cả hai đầu vào.

### 15.2. Kiểm thử tính chất (*property-based testing*)

Một số bất biến có thể kiểm thử với nhiều đầu vào sinh tự động.

Ví dụ với merge sort:

```python
from collections import Counter


def verify_sort(values: list[int]) -> None:
    result = merge_sort(values)
    assert all(result[i] <= result[i + 1]
               for i in range(len(result) - 1))
    assert Counter(result) == Counter(values)


verify_sort([])
verify_sort([5, 1, 5, -2, 0])
verify_sort([1, 2, 3, 4])
```

Đây là những **điều kiện phải có** ở kết quả. Ngay cả khi kiểm thử thành công với hàng nghìn mảng, một chứng minh đệ quy vẫn cần giải thích tại sao **mọi** lời gọi con đúng và vì sao bước ghép giữ những điều kiện đó.

### 15.3. Kiểm thử không được ngầm đổi tiền điều kiện

Nếu binary search đòi mảng đã sắp xếp mà kiểm thử lại cấp một mảng chưa sắp, kết quả sai không phải phản ví dụ cho **định lý đã phát biểu**; đó là đầu vào nằm **ngoài tiền điều kiện**.

Trong sản phẩm thực, cần quyết định rõ: hàm sẽ **từ chối** dữ liệu chưa sắp, **tự sắp** trước khi tìm, hay **đòi người gọi bảo đảm**. Chứng minh áp dụng cho phương án nào thì hợp đồng và mã phải phản ánh phương án đó.

## 16. Những lỗi phổ biến trong chứng minh quy nạp cho đệ quy

| Sai lầm | Vì sao không hợp lệ? | Cách sửa |
| --- | --- | --- |
| “Hàm đúng vì đã chạy thử n=0..10.” | Chỉ xác minh hữu hạn trường hợp. | Phát biểu `P(n)`, chứng minh cơ sở và bước quy nạp. |
| Bỏ qua đầu vào âm khi hàm vẫn cho phép gọi. | Đệ quy có thể không dừng. | Đặt tiền điều kiện và xử lý đầu vào sai. |
| Giả sử lời gọi con đúng với **mọi** đầu vào mà không chứng minh. | Đây là lý luận vòng tròn. | Chỉ giả sử đúng với đầu vào **nhỏ hơn hợp lệ**. |
| Không chứng minh kích thước giảm. | Có thể gọi lại cùng trạng thái vô hạn. | Chọn độ đo không âm giảm nghiêm ngặt. |
| Chỉ chứng minh hàm “trả một số”. | Hậu điều kiện quá yếu. | Chứng minh **đúng giá trị hoặc thuộc tính mong muốn**. |
| Chỉ chứng minh đầu ra đã sắp xếp. | Hàm có thể làm mất hoặc nhân bản phần tử. | Chứng minh cả sorted và permutation. |
| Bỏ sót một nhánh điều kiện. | Nhánh chưa phân tích có thể sai. | Xét mọi nhánh và mọi trường hợp cơ sở. |
| Dùng giả thiết cho bài toán con không thỏa tiền điều kiện. | Giả thiết quy nạp không áp dụng. | Chứng minh đầu vào con còn hợp lệ. |
| Nhầm chứng minh đúng bộ phận với chứng minh dừng. | Chương trình có thể không trả kết quả. | Lập luận riêng về độ đo giảm. |
| Dùng chứng minh trên cây cho đồ thị có chu trình. | Có thể lặp vô hạn hoặc đếm trùng. | Xác định cấu trúc dữ liệu thật; bổ sung `visited` khi cần. |
| Dùng số nguyên toán học nhưng triển khai bị tràn. | Mô hình và chương trình lệch nhau. | Nêu rõ kiểu số, kiểm tra miền/khả năng tràn. |
| Chỉ xét kết quả trả, bỏ qua trạng thái bị sửa. | Chương trình có thể gây tác động phụ ngoài hợp đồng. | Thêm hậu điều kiện về trạng thái và tính bất biến đầu vào. |

## 17. Mở rộng: các lời gọi con có chia sẻ trạng thái không?

Trong nhiều hàm đệ quy cơ bản, ta giả sử mỗi lời gọi nhận dữ liệu riêng hoặc dữ liệu chỉ đọc. Nhưng có những thuật toán **sửa trạng thái tại chỗ**, như quay lui, duyệt đồ thị với tập `visited` hoặc sắp xếp trực tiếp một đoạn mảng.

Khi đó, mệnh đề quy nạp phải thể hiện đủ **trạng thái trước và sau**.

Ví dụ một hàm sắp xếp tại chỗ cần chứng minh:

```text
Trước lời gọi: đoạn a[lo:hi] chứa một đa tập phần tử X.
Sau lời gọi: đoạn đó tăng không giảm,
             chứa đúng đa tập X,
             các phần tử ngoài đoạn không đổi.
```

Nếu chỉ chứng minh đoạn được sắp, lời gọi đệ quy có thể **ghi đè dữ liệu bên ngoài** và vi phạm hợp đồng toàn hàm. Với đệ quy quay lui, còn phải chứng minh **mọi thay đổi tạm được hoàn tác** trước khi trở về lời gọi cha, trừ những kết quả được chủ ý lưu riêng.

### 17.1. Phạm vi hợp đồng và tính đúng trong hệ thống nhiều tiến trình

Một lời chứng minh cho hàm thuần túy trên danh sách bất biến **không tự bảo đảm** kết quả vẫn đúng nếu danh sách bị tiến trình khác thay đổi khi hàm đang chạy.

Trong hệ thống có **cơ sở dữ liệu hoặc mạng**, còn phải xác định:

- Đầu vào được đọc từ **một bản chụp nhất quán** hay thay đổi theo thời gian?
- Kết quả được ghi vào đâu, và ghi có **nguyên tử** không?
- Nếu yêu cầu được gửi lại vì mất phản hồi, thao tác có **idempotent** không?
- Lỗi I/O và ngoại lệ có nằm trong **hợp đồng** không?
- Nếu hàm cần tài nguyên vô hạn trong mô hình toán học nhưng thực tế có hạn, hệ thống xử lý thế nào?

Chứng minh đệ quy là một phần của **độ đúng chương trình**, nhưng một dịch vụ thực tế còn cần đặc tả và kiểm chứng các ranh giới tích hợp.

## 18. Bài tập luyện chứng minh có đáp án gợi ý

### Bài 1 — Chứng minh hàm tính lũy thừa

**Đề:** Với `x` là số nguyên và `n≥0`, xét:

```python
def power(x: int, n: int) -> int:
    if n == 0:
        return 1
    return x * power(x, n - 1)
```

Hãy chứng minh tính đúng và tính dừng.

**Gợi ý:** `P(n)`: “`power(x,n) = x^n` với mọi x nguyên”. Cơ sở `n=0` trả 1; bước quy nạp từ `power(x,n-1)=x^(n-1)` suy ra `x×x^(n-1)=x^n`. Độ đo n giảm tới 0. Cần hiểu `0^0` theo **quy ước của phép lũy thừa số nguyên trong chương trình**: nếu hợp đồng không chấp nhận trường hợp này, phải bổ sung tiền điều kiện hoặc quy tắc lỗi; hàm minh họa hiện trả 1.

### Bài 2 — Tìm lỗi đệ quy không dừng

**Đề:** Hàm:

```python
def count_down(n: int) -> int:
    if n == 0:
        return 0
    return 1 + count_down(n)
```

có thể chứng minh dừng với `n>0` không?

**Đáp án:** Không, vì đối số không giảm. Sửa lời gọi thành `count_down(n-1)`, định nghĩa miền `n≥0`, rồi chứng minh theo độ đo n. Cần tiếp tục kiểm tra hậu điều kiện mong muốn (ví dụ trả n) chứ không chỉ chứng minh dừng.

### Bài 3 — Giả thiết quy nạp đủ mạnh

**Đề:** Muốn chứng minh merge sort đúng, chỉ chứng minh `sorted(result)` có đủ không?

**Đáp án:** Không. Một chương trình có thể trả `[]` cho mọi đầu vào và thỏa điều kiện sắp xếp. Phải chứng minh thêm **kích thước và số lần xuất hiện của các phần tử được bảo toàn** (hoán vị), và rằng bước trộn giữ cả hai tính chất.

### Bài 4 — Binary search bỏ nhánh có an toàn?

**Đề:** Với mảng đã sắp xếp tăng không giảm, `a[mid] < target`. Vì sao có thể bỏ qua các chỉ số `lo..mid`?

**Đáp án:** Với mọi `j≤mid`, `a[j]≤a[mid]<target`; không phần tử nào trong khoảng đó bằng target. Vì vậy chỉ cần tìm ở `[mid+1,hi)`. Nếu mảng không sắp, lập luận không còn hợp lệ.

### Bài 5 — Quy nạp mạnh cho Fibonacci

**Đề:** Vì sao `fib(n)` cần hai cơ sở và thường dùng quy nạp mạnh?

**Đáp án:** Công thức truy hồi ở `n≥2` phụ thuộc đồng thời `n-1` và `n-2`. Hai cơ sở là `F(0)=0`, `F(1)=1`. Quy nạp mạnh cho phép giả sử kết quả đúng ở cả hai kích thước nhỏ hơn trước khi chứng minh ở n.

### Bài 6 — Cấu trúc cây và chu trình

**Đề:** Hàm `tree_size` đúng cho cây nhị phân hữu hạn. Có thể dùng nguyên xi nó trên một nút mà `root.left` tham chiếu lại `root` không?

**Đáp án:** Không. Mô hình cây yêu cầu không có chu trình. Lời gọi `tree_size(root.left)` trở về cùng nút, độ đo số nút của “cây con” không giảm; chứng minh dừng bị phá vỡ. Nếu bài toán là đồ thị, cần thiết kế duyệt có `visited` và định nghĩa rõ cách đếm nút phân biệt.

### Bài 7 — Chứng minh thuật toán Euclid

**Đề:** Với `a=119`, `b=34`, hãy ghi các bước Euclid và xác định độ đo dừng.

**Đáp án:**

```text
gcd(119,34) → gcd(34,17) → gcd(17,0) → 17.
```

Độ đo là đối số thứ hai b khi b>0. Mỗi bước tạo số dư r thỏa `0≤r<b`. Bổ đề tập ước chung bảo đảm `gcd(a,b)=gcd(b,r)`.

### Bài 8 — Phân biệt đúng toán học và giới hạn runtime

**Đề:** Chứng minh `factorial(n)=n!` với mọi n nguyên không âm. Vì sao điều đó không bảo đảm Python tính được `factorial(10^6)` theo bản đệ quy trong bài?

**Đáp án:** Chứng minh quy nạp cho thuật toán theo mô hình toán học không giới hạn ngăn xếp, nhưng Python có **giới hạn độ sâu đệ quy** và tài nguyên hữu hạn. Đầu vào rất lớn có thể phát sinh `RecursionError` hoặc cạn tài nguyên. Để xử lý quy mô đó, có thể dùng cách lặp hoặc kỹ thuật phù hợp và chứng minh lại cho cài đặt mới.

### Bài 9 — Bất biến với trạng thái bị thay đổi

**Đề:** Một hàm `reverse_in_place(a,lo,hi)` đảo ngược đoạn mảng tại chỗ bằng cách đổi hai đầu rồi đệ quy vào đoạn trong. Hậu điều kiện “đoạn đã đảo ngược” có đủ không?

**Đáp án:** Cần cụ thể hơn: sau khi hoàn thành, mỗi vị trí trong đoạn có giá trị tương ứng ở vị trí đối xứng trước khi gọi; **mọi phần tử ngoài đoạn không đổi**. Độ đo có thể là độ dài đoạn `hi-lo`, giảm 2 khi còn ít nhất hai phần tử. Cơ sở cần xử lý đoạn dài 0 hoặc 1. Nếu không phát biểu rõ “ngoài đoạn không đổi”, chương trình có thể sửa nhầm dữ liệu không được phép.

## 19. Mẫu trình bày chứng minh để tái sử dụng

```text
1. Bài toán và hợp đồng
   - Đầu vào, miền hợp lệ, trường hợp biên.
   - Đầu ra và mọi tác động phụ được phép.
   - Mô hình số học và tài nguyên (nếu cần).

2. Mệnh đề cần chứng minh
   - P(x): hàm trả kết quả thỏa hậu điều kiện nào?
   - Có cần một mệnh đề mạnh hơn cho mọi bài toán con không?

3. Độ đo quy nạp / dừng
   - μ(x) nằm trong miền có thứ tự tốt.
   - Mỗi lời gọi con x' thỏa μ(x') < μ(x).

4. Trường hợp cơ sở
   - Liệt kê đầy đủ mọi nhánh không gọi đệ quy.
   - Đối chiếu từng nhánh với hậu điều kiện.

5. Giả thiết quy nạp
   - Giả sử lời gọi con đúng với đầu vào nhỏ hơn, hợp lệ.
   - Không giả sử sẵn điều đang phải chứng minh tại chính x.

6. Bước quy nạp
   - Xét mọi nhánh và lời gọi con.
   - Chứng minh điều kiện để áp dụng giả thiết.
   - Chứng minh bước ghép hoặc cập nhật tạo kết quả đúng.
   - Nếu có trạng thái mutable, chứng minh các tác động phụ.

7. Chứng minh tính dừng
   - Độ đo giảm nghiêm ngặt và không giảm vô hạn.
   - Mỗi bước và số nhánh sinh ra hữu hạn.

8. Kết luận
   - Đúng bộ phận + tính dừng => đúng hoàn toàn,
     trong phạm vi tiền điều kiện/mô hình đã nêu.

9. Phân tích chi phí (riêng)
   - Phương trình thời gian, bộ nhớ ngăn xếp.
   - Độ phức tạp phép toán trên dữ liệu lớn nếu liên quan.
```

Mẫu này không buộc mọi chứng minh phải dài. Hàm đơn giản có thể chứng minh bằng vài đoạn; thuật toán có nhiều nhánh, trạng thái dùng chung hoặc dữ liệu không thuần cây cần phát biểu chặt chẽ hơn.

## 20. Ghi nhớ

| Nội dung | Quy tắc cốt lõi |
| --- | --- |
| **Tính đúng bộ phận** | Nếu chương trình kết thúc theo hợp đồng thì kết quả đúng. |
| **Tính dừng** | Mọi lời gọi hợp lệ cuối cùng đạt trường hợp cơ sở. |
| **Tính đúng hoàn toàn** | Đúng bộ phận **và** dừng. |
| **Bước cơ sở** | Chứng minh trực tiếp những đầu vào không đệ quy nữa. |
| **Giả thiết quy nạp** | Chỉ dùng cho bài toán con **nhỏ hơn và hợp lệ**. |
| **Bước quy nạp** | Dựa vào kết quả con để chứng minh kết quả lời gọi cha. |
| **Quy nạp mạnh** | Cho phép dùng tính đúng của mọi kích thước nhỏ hơn. |
| **Quy nạp cấu trúc** | Phù hợp với cây, danh sách, biểu thức có cấu trúc đệ quy. |
| **Độ đo dừng** | Không âm hoặc thuộc quan hệ sắp tốt; giảm mỗi lời gọi. |
| **Merge sort** | Cần chứng minh cả **sắp xếp** và **bảo toàn phần tử**. |
| **Binary search** | Tính đúng dựa trên **tiền điều kiện đã sắp xếp**. |
| **Euclid** | Dùng bổ đề bảo toàn tập ước chung và số dư giảm. |
| **Kiểm thử** | Hỗ trợ phát hiện lỗi; không tự thay thế chứng minh cho mọi đầu vào. |

## 21. Kết luận

Chứng minh thuật toán đệ quy bằng quy nạp là cách nối một chuỗi các lời gọi “bài toán nhỏ hơn” thành một bảo đảm đúng cho **mọi bài toán trong phạm vi đã nêu**. Mỗi chứng minh cần ba trụ cột: **cơ sở đúng**, **bước quy nạp hợp lệ** và **một độ đo giảm để bảo đảm dừng**.

Qua các ví dụ giai thừa, tổng, tìm kiếm nhị phân, merge sort, Euclid, cây và Fibonacci, ta thấy **giả thiết quy nạp phải phù hợp với hợp đồng thật của hàm**. Có thuật toán chỉ cần chứng minh giá trị trả về; có thuật toán phải chứng minh đồng thời tính có thứ tự, bảo toàn dữ liệu, tính bất biến hoặc trạng thái sau lời gọi. Chứng minh độ đúng và phân tích độ phức tạp bổ sung cho nhau nhưng **trả lời hai câu hỏi khác nhau**.

Trong phần mềm thực tế, một lập luận toán học đáng tin cậy còn phải đi cùng các giả định được nói rõ về **kiểu dữ liệu, giới hạn tài nguyên, đầu vào, trạng thái chia sẻ và những tác động bên ngoài**. Khi biết cách phát biểu hợp đồng, chọn độ đo giảm và chứng minh bước ghép, người học có nền tảng để đánh giá và thiết kế các thuật toán đệ quy ngày càng phức tạp.
