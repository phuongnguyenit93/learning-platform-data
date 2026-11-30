# Phân tích đệ quy bằng phương trình truy hồi đơn giản

Một hàm gọi lại chính nó để xử lý bài toán nhỏ hơn. Nhìn vào mã nguồn, ta thường nhận ra điều kiện dừng và số lời gọi đệ quy, nhưng chưa thể kết luận ngay “chạy bao nhiêu bước”. Chẳng hạn, **tìm kiếm nhị phân** chỉ gọi một nửa mảng và thường mất thời gian lôgarit; **merge sort** gọi hai nửa mảng và tốn thời gian `n log n`; còn một hàm Fibonacci đệ quy trực tiếp gọi hai bài toán có kích thước gần bằng đầu vào và có thể tốn thời gian hàm mũ.

**Phương trình truy hồi** (*recurrence relation*) mô tả chi phí của bài toán kích thước `n` thông qua chi phí của những bài toán con. Biết **lập đúng** và **giải hoặc chặn** phương trình truy hồi là một kỹ năng trung tâm của phân tích thuật toán.

Bài thuộc chương **Phân tích chi phí** trong **COMPUTER_SCIENCE_FUNDAMENTALS**. Mục tiêu của module là xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; đồng thời kết nối các khái niệm với chương trình vận hành trên hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xác định đúng **kích thước đầu vào** và mô hình chi phí trước khi phân tích một hàm đệ quy.
2. Tách **chi phí lời gọi con** khỏi **công việc ngoài lời gọi con**, rồi lập truy hồi `T(n)` và điều kiện cơ sở.
3. Giải các dạng đơn giản bằng **khai triển**, **tổng cấp số cộng**, **tổng cấp số nhân** và **cây đệ quy**.
4. Phân tích các dạng `T(n)=T(n-1)+Θ(1)`, `T(n)=T(n-1)+Θ(n)`, `T(n)=T(n/2)+Θ(1)`, `T(n)=T(n/2)+Θ(n)` và `T(n)=2T(n/2)+Θ(n)`.
5. Nhận biết khác biệt giữa **số lượng lời gọi**, **độ sâu lời gọi**, **thời gian** và **bộ nhớ phụ**.
6. Biết khi nào quy tắc của **Master theorem** áp dụng, và khi nào phải sử dụng lập luận khác.
7. Phát hiện chi phí bị che khuất bởi **cắt lát, sao chép, nối mảng, phép toán số lớn** và các giả định về dữ liệu.

## 2. Trước khi lập truy hồi: `n` và `T(n)` có nghĩa gì?

Gọi `n` là **kích thước bài toán**. Tùy thuật toán, n có thể là:

- Số phần tử trong mảng cần tìm kiếm hoặc sắp xếp.
- Số nút của cây cần duyệt.
- Số đỉnh/cạnh của đồ thị, nếu bài toán có nhiều tham số.
- Giá trị số nguyên n trong một thuật toán trên số nguyên; khi đo **độ dài đầu vào theo bit**, lại cần dùng một tham số khác.

Gọi `T(n)` là **thời gian thực hiện trong mô hình chi phí đã chọn** trên đầu vào kích thước n. Nhiều bài sử dụng số phép toán cơ bản thay vì đo mili giây. Chẳng hạn, trong mô hình **đơn vị chi phí** (*unit-cost model*), một phép so sánh hoặc cộng trên số nguyên có kích thước giới hạn được coi là `Θ(1)`.

Với truy hồi, nên xác định rõ `T(n)` đang là **thời gian trường hợp xấu nhất**, **tốt nhất**, hay **kỳ vọng**. Nếu mỗi nhánh của thuật toán phụ thuộc dữ liệu, một biểu thức truy hồi cho trường hợp xấu nhất có thể khác biểu thức cho đầu vào cụ thể.

### 2.1. Nhắc lại Big-O, Big-Theta, Big-Omega

| Ký hiệu | Diễn giải trong phân tích tiệm cận |
| --- | --- |
| `T(n)=O(f(n))` | `f` là một **chặn trên tiệm cận** cho T. |
| `T(n)=Ω(f(n))` | `f` là một **chặn dưới tiệm cận** cho T. |
| `T(n)=Θ(f(n))` | T có **cùng bậc tăng trưởng** với f, cả trên và dưới. |

Ví dụ `3n²+5n+7=Θ(n²)`. Hệ số hằng và các số hạng bậc thấp không quyết định bậc tiệm cận.

**Lưu ý:** từ một phương trình `T(n)=T(n-1)+O(n)`, ta thường chỉ suy ra chặn trên `O(n²)`, chưa đủ thông tin để kết luận `Θ(n²)`. Để kết luận chặt, cần cận dưới tương ứng, chẳng hạn công việc tại mỗi mức là `Θ(n)`.

### 2.2. Không đồng nhất độ phức tạp với đồng hồ

Hai chương trình đều `Θ(n log n)` có thể chạy khác nhau vì hằng số, cache, cấp phát bộ nhớ, cách so sánh, trình biên dịch và máy thực thi. Phân tích truy hồi nói về **xu hướng tăng của chi phí khi n tăng**, trong một mô hình được công bố.

Ngược lại, một phép tính đơn lẻ trên số nguyên Python rất lớn không phải lúc nào cũng mất thời gian hằng số theo **số bit**. Vì vậy, khi phân tích các hàm tính giai thừa hoặc Fibonacci, cần nói rõ liệu ta đang **đếm lời gọi/phép cộng** hay tính đầy đủ chi phí số học độ chính xác tùy ý.

## 3. Cấu trúc chung của một phương trình truy hồi

Một thuật toán đệ quy có thể được mô tả:

```text
T(n) = (chi phí các lời gọi đệ quy)
     + (công việc được thực hiện ngoài lời gọi đệ quy)

T(n) = a*T(n/b) + f(n)       (dạng chia đều, nếu phù hợp)
```

Trong biểu thức sau, `a` là **số lời gọi con**, mỗi bài toán con có kích thước xấp xỉ `n/b`, còn `f(n)` là tổng chi phí xử lý ở lời gọi hiện tại ngoài những lời gọi con.

Không phải mọi thuật toán có thể viết đúng dạng này. Có thuật toán chỉ giảm n đi 1, có hai nhánh kích thước `n-1` và `n-2`, có phân hoạch lệch tùy dữ liệu, hoặc không sinh đủ `a` lời gọi trong mọi trường hợp.

### 3.1. Bốn câu hỏi khi đọc mã

1. **Trường hợp cơ sở là gì?** Ở `n=0`, `n=1` hoặc một ngưỡng nhỏ, hàm làm bao nhiêu công việc?
2. **Có bao nhiêu lời gọi con?** Chỉ đếm những lời gọi **thực sự được chạy**, không đếm số biểu thức nhìn có vẻ giống đệ quy.
3. **Kích thước mỗi lời gọi con là bao nhiêu?** `n-1`, `⌊n/2⌋`, `⌈n/2⌉` hay biến thiên?
4. **Ngoài lời gọi con còn làm gì?** Vòng lặp, so sánh, phân hoạch, tạo lát cắt, sao chép, ghép kết quả, tạo dữ liệu trung gian?

### 3.2. Ví dụ khởi động

```python
def count_steps(n: int) -> int:
    if n <= 0:
        return 0
    return 1 + count_steps(n - 1)
```

Nếu đếm số lời gọi hoặc phép cộng `1+...` trong mô hình đơn vị chi phí:

```text
T(0) = Θ(1)
T(n) = T(n-1) + Θ(1), n >= 1
```

Giá trị hàm trả là n; nhưng **giá trị đầu ra** và **thời gian chạy** là hai đối tượng khác nhau. Trường hợp này, cả hai cùng tăng tuyến tính theo n chỉ là một trùng hợp về dạng tăng trưởng.

## 4. Dạng 1 — Giảm một đơn vị: `T(n)=T(n-1)+Θ(1)`

Đây là dạng thường gặp ở đệ quy tuyến tính: mỗi lời gọi con giảm kích thước đúng 1 và làm thêm công việc hằng số.

Giả sử để dễ tính `T(n)=T(n-1)+c`, với `c>0`, `T(0)=d`:

```text
T(n) = T(n-1) + c
     = T(n-2) + 2c
     = T(n-3) + 3c
     = ...
     = T(0) + nc
     = d + nc
```

Suy ra:

**`T(n)=Θ(n)`.**

### 4.1. Minh họa bằng hàm tính tổng

```python
def sum_to_n(n: int) -> int:
    if n == 0:
        return 0
    return n + sum_to_n(n - 1)


assert sum_to_n(0) == 0
assert sum_to_n(5) == 15
```

Với tiền điều kiện `n` là số nguyên không âm, hàm tạo chuỗi lời gọi `n,n-1,...,0`. Mỗi mức làm một phép cộng và một vài thao tác điều khiển. Trong mô hình số học đơn vị chi phí:

```text
T(n) = T(n-1) + Θ(1)
     = Θ(n).
```

Nếu muốn **giá trị tổng** mà không cần chủ đích dùng đệ quy, công thức `n(n+1)/2` cho một cách tính khác với số phép toán số học cố định; nhưng chi phí phép nhân/chia trên số nguyên rất lớn cần được phân tích theo độ dài bit.

### 4.2. Bộ nhớ ngăn xếp

Tại thời điểm lời gọi `sum_to_n(n)` còn chờ kết quả của `sum_to_n(n-1)`, khung gọi trước đó chưa thể được giải phóng. Có khoảng `n+1` khung gọi đồng thời trên đường sâu nhất.

**Bộ nhớ ngăn xếp: `Θ(n)` khung gọi**, dù công việc tại mỗi mức chỉ `Θ(1)`. Đây là ví dụ quan trọng cho thấy thời gian và bộ nhớ **không phải cùng một đại lượng**.

## 5. Dạng 2 — Giảm một đơn vị, công việc mỗi mức tăng theo n

Xét truy hồi:

```text
T(0) = Θ(1)
T(n) = T(n-1) + Θ(n)
```

Khai triển:

```text
T(n) = Θ(n) + Θ(n-1) + ... + Θ(1) + Θ(1)
     = Θ(1 + 2 + ... + n)
     = Θ(n(n+1)/2)
     = Θ(n²).
```

**Kết luận: `T(n)=Θ(n²)`.**

### 5.1. Mã nguồn có một lời gọi con nhưng vẫn bậc hai

```python
def print_prefixes(items: list[int]) -> None:
    def visit(k: int) -> None:
        if k == 0:
            return
        for i in range(k):
            print(items[i])
        visit(k - 1)

    visit(len(items))
```

Ở mức `k`, vòng lặp thực hiện k lần in. Nếu tạm **đếm số phần tử được xử lý**, không tính chi phí I/O biến thiên:

```text
Số lượt xử lý = n + (n-1) + ... + 1
              = n(n+1)/2
              = Θ(n²).
```

Trong thời gian chạy thật, `print` có thể bị giới hạn bởi thiết bị xuất và bộ đệm; điều đó không làm thay đổi việc có `Θ(n²)` lần gọi in trong mã.

### 5.2. Tổng quát thường gặp

Nếu:

```text
T(n) = T(n-1) + Θ(n^k), với k >= 0 cố định
```

thì:

```text
T(n) = Θ(1^k + 2^k + ... + n^k)
     = Θ(n^(k+1)).
```

Đây là kết quả về **tổng các lũy thừa**, dùng được cho k cố định không âm. Trong bài cơ bản, quan trọng nhất là k=0 (tuyến tính) và k=1 (bậc hai).

## 6. Dạng 3 — Giảm kích thước theo tỷ lệ: `T(n)=T(⌊n/2⌋)+Θ(1)`

Nếu mỗi bước chỉ gọi **một** bài toán con kích thước khoảng một nửa và làm công việc hằng số, số tầng đệ quy là lôgarit.

Tạm giả sử `n=2^k` để khai triển gọn:

```text
T(n) = T(n/2) + c
     = T(n/4) + 2c
     = T(n/8) + 3c
     = ...
     = T(1) + c*log₂(n)
     = Θ(log n).
```

Với n không là lũy thừa của 2, số mức chỉ lệch bởi một hằng số do làm tròn; kết luận **`Θ(log n)` với n≥2** không đổi. Thường viết `Θ(log(n+1))` nếu muốn công thức có ý nghĩa cả ở n=0.

### 6.1. Tìm kiếm nhị phân dùng chỉ số

```python
from collections.abc import Sequence


def binary_search(a: Sequence[int], target: int) -> int | None:
    """Tiền điều kiện: a được sắp xếp tăng không giảm."""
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


assert binary_search([], 10) is None
assert binary_search([1, 3, 5, 7, 9], 7) == 3
assert binary_search([1, 3, 5, 7, 9], 8) is None
```

Ở mỗi mức, chỉ **một** trong hai nửa có thể được tiếp tục; có một số cố định thao tác so sánh và tính chỉ số. Vì vậy, trường hợp xấu nhất:

```text
T(n) ≤ T(⌈n/2⌉) + O(1), với n >= 2
T(0), T(1) = O(1)
```

Chặn trên là `O(log(n+1))`. Với đầu vào làm thuật toán liên tục không tìm thấy target cho tới khi khoảng rỗng, số mức cũng có bậc lôgarit, nên **thời gian trường hợp xấu nhất `Θ(log(n+1))`**.

Thời gian **trường hợp tốt nhất** là `Θ(1)` khi phần tử giữa trùng target ngay lần so sánh đầu. Không nên nói mọi lần chạy tìm kiếm nhị phân đều mất `Θ(log n)`.

### 6.2. Bộ nhớ của phiên bản đệ quy

Độ sâu đệ quy là `O(log(n+1))`, nên bộ nhớ ngăn xếp cũng `O(log(n+1))` khung gọi. Nếu chuyển thành vòng lặp `while` và chỉ cập nhật `lo,hi`, có thể đạt **`O(1)` bộ nhớ phụ** trong cùng mô hình.

## 7. Dạng 4 — Một lời gọi nửa kích thước, nhưng tốn tuyến tính mỗi mức

Xét:

```text
T(n) = T(n/2) + Θ(n), n là lũy thừa của 2.
```

Khai triển:

```text
T(n) = cn + T(n/2)
     = cn + c(n/2) + T(n/4)
     = cn + c(n/2) + c(n/4) + ...
     = cn(1 + 1/2 + 1/4 + ...)
     = Θ(n).
```

Tổng cấp số nhân `1+1/2+1/4+...` bị chặn trên bởi 2. Mức đầu tiên đã tốn `Θ(n)`, trong khi tổng tất cả mức không vượt một hằng số nhân n. Kết luận **`T(n)=Θ(n)`**.

### 7.1. Ví dụ quét toàn bộ rồi đi tiếp một nửa

```python
def scan_then_halve(items: list[int]) -> int:
    if not items:
        return 0

    total = sum(items)              # Θ(n) thao tác cộng.
    return total + scan_then_halve(items[:len(items) // 2])
```

Với các số có phép cộng chi phí hằng số, mỗi mức cộng toàn bộ mảng hiện tại, tạo một lát cắt mới và chỉ gọi đệ quy trên một nửa. Tổng thời gian `Θ(n)` vì chuỗi kích thước n, n/2, n/4, ... có tổng `Θ(n)`.

Tuy nhiên, hàm này **không** tính tổng toàn bộ mảng một lần: nó tính tổng của nhiều tiền tố lồng nhau. Ví dụ `[1,2,3,4]` cho `10 + 3 + 1 = 14`. Ta đang minh họa **truy hồi thời gian**, không khẳng định một công thức trả về nào khác.

### 7.2. Khi chi phí sao chép bị che khuất

Tạo `items[:k]` trong Python mất thời gian và bộ nhớ tỷ lệ với số phần tử của lát cắt; không phải một phép `O(1)`. Ở ví dụ này, chi phí sao chép mỗi mức cùng bậc với độ dài mảng nên **không đổi kết luận tuyến tính**.

Nhưng trong những thuật toán khác, sao chép có thể thay đổi **cả bậc tăng trưởng**; ví dụ ở mục 14.

## 8. Dạng 5 — Chia thành hai nửa và ghép tốn tuyến tính

Dạng kinh điển của **merge sort**:

```text
T(1) = Θ(1)
T(n) = 2T(n/2) + Θ(n)
```

Hai lời gọi con giải hai nửa; bước **trộn** xét và sao chép tổng cộng n phần tử, nên chi phí ngoài đệ quy là `Θ(n)`.

### 8.1. Phân tích bằng cây đệ quy

Nếu `n=2^k`:

| Tầng | Số lời gọi | Kích thước mỗi lời gọi | Tổng công việc ngoài đệ quy |
| --- | --- | --- | --- |
| 0 | 1 | n | `Θ(n)` |
| 1 | 2 | n/2 | `2 × Θ(n/2) = Θ(n)` |
| 2 | 4 | n/4 | `4 × Θ(n/4) = Θ(n)` |
| j | `2^j` | `n/2^j` | `Θ(n)` |
| `log₂n` | n | 1 | `Θ(n)` |

Có `Θ(log n)` tầng và mỗi tầng tốn `Θ(n)`. Vì thế:

**`T(n)=Θ(n log n)`.**

### 8.2. Sơ đồ cây chi phí

```mermaid
flowchart TD
    R["n — công việc Θ(n)"] --> L["n/2 — Θ(n/2)"]
    R --> P["n/2 — Θ(n/2)"]
    L --> L1["n/4 — Θ(n/4)"]
    L --> L2["n/4 — Θ(n/4)"]
    P --> P1["n/4 — Θ(n/4)"]
    P --> P2["n/4 — Θ(n/4)"]
```

Sơ đồ chỉ vẽ vài tầng đầu. Tổng chi phí của các nút ở cùng độ sâu vẫn `Θ(n)`, mặc dù số nút tăng gấp đôi và kích thước mỗi nút giảm một nửa.

### 8.3. Cài đặt merge sort minh họa

```python
def merge_sorted(left: list[int], right: list[int]) -> list[int]:
    i = j = 0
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


def merge_sort(values: list[int]) -> list[int]:
    if len(values) <= 1:
        return values.copy()

    mid = len(values) // 2
    left = merge_sort(values[:mid])
    right = merge_sort(values[mid:])
    return merge_sorted(left, right)


assert merge_sort([]) == []
assert merge_sort([9]) == [9]
assert merge_sort([5, 1, 3, 1, 7]) == [1, 1, 3, 5, 7]
```

Trong cài đặt này, tạo hai lát cắt tốn `Θ(n)` tổng cộng; trộn cũng `Θ(n)`, nên chi phí ngoài đệ quy vẫn `Θ(n)`. Với `n` lẻ, kích thước con lần lượt là `⌊n/2⌋` và `⌈n/2⌉`:

```text
T(n) = T(⌊n/2⌋) + T(⌈n/2⌉) + Θ(n)
     = Θ(n log n).
```

**Giới hạn mô hình:** với phần tử là chuỗi rất dài hoặc đối tượng có phép so sánh đắt, chi phí mỗi phép so sánh không nhất thiết `Θ(1)`. Công thức trên là theo số phần tử với giả định so sánh hằng số.

## 9. Dạng 6 — Hai nửa, nhưng công việc ghép chỉ hằng số

So sánh với merge sort:

```text
T(n) = 2T(n/2) + Θ(1)
```

Đây có thể là một thuật toán **chia để trị và tính tổng** bằng cách kết hợp hai kết quả con qua một phép cộng, nếu truyền **chỉ số** thay vì sao chép mảng.

```python
def divide_and_sum(values: list[int]) -> int:
    def solve(lo: int, hi: int) -> int:
        length = hi - lo
        if length == 0:
            return 0
        if length == 1:
            return values[lo]
        mid = lo + length // 2
        return solve(lo, mid) + solve(mid, hi)

    return solve(0, len(values))


assert divide_and_sum([]) == 0
assert divide_and_sum([4, 7, 2, 1]) == 14
```

Mỗi lời gọi không cơ sở tạo hai bài toán con; công việc ghép là một phép cộng số học hằng số trong mô hình đơn vị chi phí. Tại tầng `j` có khoảng `2^j` nút, mỗi nút tốn hằng số. Số nút tăng theo cấp số nhân:

```text
1 + 2 + 4 + ... + n = Θ(n).
```

Vì vậy **`T(n)=Θ(n)`**. Độ sâu ngăn xếp chỉ `O(log n)` khi chia gần bằng nhau, vì hai lời gọi được thực hiện **lần lượt**, không phải đồng thời cùng nằm trên một đường ngăn xếp.

Nếu ở mỗi nút phải **sao chép một đoạn mảng** kích thước tỉ lệ với đoạn hiện tại, truy hồi sẽ không còn có `Θ(1)` ngoài đệ quy; có thể trở thành `2T(n/2)+Θ(n)` và chi phí tăng lên `Θ(n log n)`.

## 10. Dạng 7 — Hai lời gọi đều giảm một đơn vị

Xét bài toán chuyển `n` đĩa trong **Tháp Hà Nội** (*Tower of Hanoi*) với 3 cọc và quy tắc không đặt đĩa lớn lên trên đĩa nhỏ.

Để chuyển n đĩa:

1. Chuyển `n-1` đĩa trên cùng sang cọc phụ.
2. Chuyển đĩa lớn nhất sang cọc đích: một bước.
3. Chuyển `n-1` đĩa từ cọc phụ sang cọc đích.

Số bước `M(n)` đáp ứng:

```text
M(0) = 0
M(n) = 2M(n-1) + 1, n >= 1.
```

### 10.1. Khai triển truy hồi

```text
M(n) = 2M(n-1) + 1
     = 2(2M(n-2) + 1) + 1
     = 4M(n-2) + 3
     = 8M(n-3) + 7
     = ...
     = 2^n M(0) + (2^n - 1)
     = 2^n - 1.
```

**`M(n)=Θ(2^n)`.**

Đối với thuật toán thực hiện đúng mỗi chuyển đĩa và không làm công việc tăng thêm vượt bậc ở mỗi nút, thời gian cũng `Θ(2^n)` trong mô hình đơn vị chi phí. Ví dụ `n=20` cần `2²⁰-1=1.048.575` bước chuyển.

### 10.2. Điểm khác với merge sort

| Thuật toán | Số bài toán con | Kích thước mỗi con | Truy hồi | Thời gian |
| --- | --- | --- | --- | --- |
| Merge sort | 2 | Xấp xỉ n/2 | `2T(n/2)+Θ(n)` | `Θ(n log n)` |
| Tháp Hà Nội | 2 | n-1 | `2T(n-1)+Θ(1)` | `Θ(2^n)` |

Chỉ khác **nửa kích thước** với **giảm một đơn vị**, cây lời gọi đã có số nút rất khác. Không thể chỉ nhìn “có hai lời gọi đệ quy” rồi kết luận cả hai đều bậc hai hay đều bậc mũ.

### 10.3. Ngăn xếp vẫn có độ sâu tuyến tính

Mỗi nhánh của Hà Nội giảm `n` xuống `n-1` đến 0, nên độ sâu là `Θ(n)`, mặc dù tổng thời gian là `Θ(2^n)`. Đây là ví dụ **rất nhiều nút trong cây lời gọi** nhưng **chỉ một đường từ gốc đến lá** tồn tại trên ngăn xếp tại một thời điểm trong bản triển khai tuần tự.

## 11. Fibonacci đệ quy trực tiếp: các nhánh kích thước không bằng nhau

Hàm quen thuộc:

```python
def fib(n: int) -> int:
    if n <= 1:
        return n
    return fib(n - 1) + fib(n - 2)


assert fib(0) == 0
assert fib(7) == 13
```

Với `n` nguyên không âm và phép cộng đơn vị chi phí, phương trình thời gian của phiên bản không có bộ nhớ đệm là:

```text
T(0), T(1) = Θ(1)
T(n) = T(n-1) + T(n-2) + Θ(1), n >= 2.
```

Không viết thành `2T(n/2)` vì hai lời gọi có kích thước **n-1** và **n-2**, không phải n/2.

### 11.1. Vì sao không tuyến tính?

Ví dụ `fib(5)` gọi `fib(4)` và `fib(3)`, còn `fib(4)` lại gọi thêm `fib(3)`. Cùng một bài toán con `fib(3)` được tính lại. Cây lời gọi mở rộng thành rất nhiều nhánh.

Một chặn trên dễ thấy:

```text
T(n) ≤ 2T(n-1) + O(1)  (với một chặn phù hợp)
⇒ T(n) = O(2^n).
```

Phân tích chặt hơn cho thấy số lời gọi là `Θ(φ^n)`, trong đó:

```text
φ = (1 + √5) / 2 ≈ 1,618.
```

Vì `φ>1`, đây là tăng trưởng **hàm mũ**, dù chậm hơn `2^n`.

### 11.2. Cách đếm lời gọi để thấy bậc tăng trưởng

Gọi `C(n)` là **số lời gọi hàm**, tính cả lời gọi đầu tiên:

```text
C(0)=C(1)=1
C(n)=1+C(n-1)+C(n-2), n>=2.
```

Đặt `D(n)=C(n)+1`:

```text
D(n)=D(n-1)+D(n-2)
D(0)=D(1)=2.
```

Vì D tuân theo truy hồi Fibonacci nhân với một hệ số, `D(n)` và `C(n)` có bậc `Θ(φ^n)`. Trong mô hình mỗi lời gọi chỉ làm thêm công việc hằng số, `T(n)=Θ(φ^n)`.

Lưu ý: kết quả này đếm **thao tác/lời gọi**; phép cộng số Fibonacci lớn có chi phí bit tăng theo n. Khi tính bit-complexity của một triển khai thực, phải đưa chi phí số học đó vào phân tích.

### 11.3. Memoization thay đổi truy hồi công việc thực hiện

Nếu lưu kết quả `fib(k)` sau lần tính đầu tiên, các lời gọi lặp lại có thể trả từ cache. Lúc đó **mỗi giá trị k từ 0 tới n chỉ cần tính đầy đủ một lần**. Trong mô hình đơn vị chi phí:

- Thời gian sau tối ưu: `Θ(n)`.
- Cache: `Θ(n)` phần tử.
- Độ sâu đệ quy: `Θ(n)` khung trong phiên bản top-down.

**Không được tiếp tục dùng truy hồi `T(n)=T(n-1)+T(n-2)+Θ(1)` để tính lại thời gian cho toàn thuật toán có memoization như thể hai nhánh đều được tính mới mỗi lần.** Cache đã thay đổi đồ thị công việc thực sự.

## 12. Ba phương pháp giải truy hồi đơn giản

### 12.1. Khai triển lặp (*iteration / expansion*)

Thay `T(n-1)` hoặc `T(n/2)` vào công thức cho đến khi chạm cơ sở.

Ví dụ:

```text
T(n) = T(n-1) + n
     = T(n-2) + (n-1) + n
     = T(0) + 1 + 2 + ... + n
     = Θ(n²).
```

**Ưu điểm:** dễ kiểm tra từng số hạng, thích hợp `T(n-1)+f(n)` hoặc `T(n/2)+f(n)`. **Hạn chế:** với nhiều nhánh khác kích thước, việc khai triển có thể nhanh chóng khó theo dõi.

### 12.2. Cây đệ quy (*recursion tree*)

Vẽ mỗi lời gọi là một nút, gắn **chi phí ngoài đệ quy** tại nút. Tổng chi phí của cây là tổng chi phí các nút.

Các bước:

1. Xác định số nút và kích thước của từng mức.
2. Tính **tổng công việc ở một mức**.
3. Xác định **độ sâu** và số lượng lá.
4. Cộng tất cả mức, kể cả chi phí cơ sở ở lá.

Ví dụ `2T(n/2)+Θ(n)` có `Θ(n)` công việc mỗi mức, `Θ(log n)` mức, nên `Θ(n log n)`.

**Đừng bỏ chi phí lá.** Với `2T(n/2)+Θ(1)`, công việc mức gốc nhỏ, nhưng số lá là `Θ(n)` và chính phần dưới cây quyết định tổng `Θ(n)`.

### 12.3. Đoán chặn rồi chứng minh bằng quy nạp

Đây còn gọi là *substitution method*. Ta dự đoán `T(n)=O(g(n))` hoặc `Θ(g(n))`, rồi dùng chính truy hồi để chứng minh chặn.

Ví dụ `T(n)=T(n-1)+cn` với `T(0)=d`. Đoán `T(n)=O(n²)`. Có thể chọn một hằng số A đủ lớn để:

```text
T(n) ≤ A(n-1)² + cn
     = An² + (c-2A)n + A
     ≤ An²
```

khi `n` đủ lớn và `A` phù hợp; các cơ sở nhỏ được kiểm tra riêng. Cận dưới `Ω(n²)` thu được từ tổng các chi phí `cn` dương, nên kết luận `Θ(n²)`.

**Lưu ý về chặn trên:** nếu chỉ biết `T(n)=T(n-1)+O(n)`, có thể chứng minh `O(n²)`, nhưng thiếu chặn dưới cho `Θ(n²)`.

## 13. Master theorem: bảng tra cứu để dùng đúng phạm vi

Một dạng thường dùng là:

```text
T(n) = a T(n/b) + f(n)

a >= 1, b > 1 là hằng số
f(n) là chi phí ngoài các lời gọi con.
```

Đặt `d=log_b(a)`. Bảng tóm tắt các trường hợp điển hình:

| So sánh `f(n)` với `n^d` | Kết quả khi điều kiện của trường hợp được thỏa |
| --- | --- |
| `f(n)=O(n^(d-ε))` với `ε>0` | `T(n)=Θ(n^d)` |
| `f(n)=Θ(n^d)` | `T(n)=Θ(n^d log n)` |
| `f(n)=Ω(n^(d+ε))` với `ε>0`, thêm điều kiện điều hòa (*regularity*) | `T(n)=Θ(f(n))` |

Điều kiện điều hòa của trường hợp cuối thường có dạng `a f(n/b) ≤ c f(n)` với một hằng số `c<1` và n đủ lớn. Đây là **phiên bản ba trường hợp cơ bản**; có các biến thể mở rộng cho nhân thêm lũy thừa của log, nhưng không cần dùng chúng để giải mọi bài nhập môn.

### 13.1. Ví dụ áp dụng

| Truy hồi | a, b và f(n) | So sánh | Kết quả |
| --- | --- | --- | --- |
| `T(n)=T(n/2)+Θ(1)` | `a=1,b=2,d=0` | `f(n)=Θ(n^0)` | `Θ(log n)` |
| `T(n)=T(n/2)+Θ(n)` | `a=1,b=2,d=0` | `f(n)=Θ(n)` lớn hơn đa thức | `Θ(n)` |
| `T(n)=2T(n/2)+Θ(1)` | `a=2,b=2,d=1` | `f(n)=Θ(1)` nhỏ hơn đa thức | `Θ(n)` |
| `T(n)=2T(n/2)+Θ(n)` | `a=2,b=2,d=1` | `f(n)=Θ(n)` bằng ngưỡng | `Θ(n log n)` |
| `T(n)=4T(n/2)+Θ(n)` | `a=4,b=2,d=2` | `f(n)=Θ(n)` nhỏ hơn đa thức | `Θ(n²)` |

### 13.2. Khi nào **không** dùng trực tiếp Master theorem?

| Truy hồi | Vấn đề |
| --- | --- |
| `T(n)=T(n-1)+Θ(1)` | Kích thước con là `n-1`, không phải `n/b` với b cố định lớn hơn 1. |
| `T(n)=2T(n-1)+Θ(1)` | Cũng giảm 1, không phải chia theo tỷ lệ. |
| `T(n)=T(n-1)+T(n-2)+Θ(1)` | Hai kích thước con khác nhau, không thuộc dạng Master cơ bản. |
| `T(n)=T(n/2)+T(n/3)+Θ(n)` | Hai tỷ lệ khác nhau, không có một b chung trong công thức cơ bản. |
| `T(n)=T(n/2)+n/log n` | Nằm gần một trường hợp ranh giới; ba dòng đơn giản trên không áp dụng nguyên xi. |

Với những trường hợp này, hãy **khai triển, dùng cây đệ quy, chứng minh cận**, hoặc tìm định lý phù hợp hơn. Nhận ra **điều kiện áp dụng** quan trọng hơn việc học thuộc kết quả.

## 14. Chi phí ẩn trong mã nguồn có thể thay đổi truy hồi

Một trong những lỗi phổ biến nhất là nhìn thấy một lời gọi đệ quy trên nửa mảng và vội viết `T(n)=T(n/2)+Θ(1)`. Nhưng **tạo nửa mảng mới** có thể tốn công việc tuyến tính.

### 14.1. So sánh hai cách viết tìm kiếm nhị phân

**Phiên bản chỉ số**:

```python
def search_by_indices(a: list[int], target: int) -> bool:
    def rec(lo: int, hi: int) -> bool:
        if lo >= hi:
            return False
        mid = (lo + hi) // 2
        if a[mid] == target:
            return True
        if a[mid] < target:
            return rec(mid + 1, hi)
        return rec(lo, mid)

    return rec(0, len(a))
```

Trong mô hình truy cập phần tử `O(1)`:

```text
T(n)=T(n/2)+Θ(1)=Θ(log n), với n đủ lớn.
```

**Phiên bản tạo lát cắt**:

```python
def search_by_slicing(a: list[int], target: int) -> bool:
    if not a:
        return False
    mid = len(a) // 2
    if a[mid] == target:
        return True
    if a[mid] < target:
        return search_by_slicing(a[mid + 1:], target)
    return search_by_slicing(a[:mid], target)
```

Trong Python, tạo `a[:mid]` hoặc `a[mid+1:]` **sao chép** các tham chiếu phần tử của lát cắt. Khi truy vấn buộc thuật toán tiếp tục cho đến cơ sở, chi phí mỗi lời gọi là `Θ(n)` trong trường hợp nhánh nhận lát cắt kích thước tỷ lệ với n.

```text
T(n)=T(n/2)+Θ(n)=Θ(n)
```

Do đó, **cùng ý tưởng thuật toán, khác cách quản lý dữ liệu có thể đổi từ `Θ(log n)` sang `Θ(n)`** trên các ca phải đi đủ các tầng. Tính đúng của việc tìm kiếm vẫn phải dựa trên tiền điều kiện **mảng đã sắp xếp**.

### 14.2. Nối chuỗi và danh sách

Với chuỗi bất biến, biểu thức nối:

```python
def build_text(n: int) -> str:
    if n == 0:
        return ""
    return build_text(n - 1) + "x"
```

Kết quả dài n, nhưng việc nối chuỗi có thể cần tạo chuỗi mới dài theo kết quả ở mỗi mức. Với mô hình nối sao chép `Θ(k)` ký tự ở mức tạo độ dài k, tổng thời gian:

```text
1 + 2 + ... + n = Θ(n²).
```

Đừng suy luận thời gian là `Θ(n)` chỉ vì có đúng n lời gọi. Một cách xây dựng hiệu quả hơn là thu thập ký tự vào danh sách rồi `"".join(parts)`, nếu bài toán cho phép.

### 14.3. Chi phí của phép cộng số nguyên lớn

Trong `fib(n)`, giá trị Fibonacci lớn theo hàm mũ theo n, nên số bit của `F(n)` là `Θ(n)`. Phép cộng hai số n-bit trong mô hình bit có chi phí `Θ(n)`, không phải `Θ(1)`.

Vì vậy, khi một bài viết “đệ quy Fibonacci có `Θ(φ^n)` thời gian”, cần hiểu đây là **đếm lời gọi hoặc phép toán số học đơn vị chi phí**. Nếu tính đầy đủ chi phí bit, ta phải cộng cả độ dài toán hạng ở các nút; không được ngầm chuyển hai mô hình qua lại.

## 15. Phân tích bộ nhớ cho thuật toán đệ quy

Để phân tích **bộ nhớ phụ** (*auxiliary space*), cần xem:

1. Độ sâu lớn nhất của **một chuỗi lời gọi đang hoạt động**.
2. Bộ nhớ cục bộ của mỗi khung gọi.
3. Các mảng, chuỗi và cấu trúc dữ liệu tạm được giữ sống trong lúc gọi.
4. Bộ nhớ lưu toàn bộ **kết quả đầu ra** nếu đề bài yêu cầu tính.

### 15.1. Bảng so sánh

| Thuật toán / mô hình | Thời gian | Độ sâu ngăn xếp | Bộ nhớ phụ đáng chú ý |
| --- | --- | --- | --- |
| Đếm xuống `n→n-1` | `Θ(n)` | `Θ(n)` | `Θ(n)` khung |
| Binary search bằng chỉ số | `Θ(log n)` xấu nhất | `Θ(log n)` | `Θ(log n)` khung |
| Binary search bằng vòng lặp | `Θ(log n)` xấu nhất | Không có đệ quy | `Θ(1)` |
| Merge sort chia gần đều | `Θ(n log n)` | `Θ(log n)` | Có mảng tạm, thường `Θ(n)` |
| Divide-and-sum bằng chỉ số | `Θ(n)` | `Θ(log n)` | `Θ(log n)` khung |
| Tháp Hà Nội, không lưu lịch sử | `Θ(2^n)` bước | `Θ(n)` | `Θ(n)` khung |
| Fibonacci đệ quy trực tiếp | `Θ(φ^n)` lời gọi | `Θ(n)` | `Θ(n)` khung |

Các chặn bộ nhớ trong bảng giả định mỗi khung gọi chỉ giữ lượng dữ liệu hằng số và bỏ qua biểu diễn số nguyên lớn. Với mã merge sort có tạo mảng tạm, cần tính cả mảng được giữ trong quá trình trộn.

### 15.2. Hai lời gọi con không có nghĩa nhân đôi bộ nhớ stack

Trong mã tuần tự:

```python
left = solve(first_half)
right = solve(second_half)
return combine(left, right)
```

Hai lời gọi `solve` được thực hiện **lần lượt**. Trong khi xử lý `first_half`, `second_half` chưa được gọi; sau đó xử lý `second_half`. Độ sâu stack dựa vào **đường đi sâu nhất**, không phải tổng số nút trong cây.

Nhưng **kết quả `left` có thể còn nằm trong bộ nhớ** khi tính `right`. Phải tính những dữ liệu tạm ấy riêng nếu chúng có kích thước đáng kể.

### 15.3. Tài nguyên thực tế và đệ quy sâu

Trong Python, đệ quy sâu có thể phát sinh `RecursionError` trước khi máy cạn toàn bộ RAM. Một chương trình có độ phức tạp toán học đẹp vẫn có thể không đáp ứng yêu cầu triển khai nếu độ sâu n quá lớn.

Các lựa chọn thường gặp: chuyển sang vòng lặp, dùng ngăn xếp tường minh, thay cách chia nhỏ bài toán, hoặc dùng ngôn ngữ/runtime hỗ trợ tốt hơn cho kiểu đệ quy đó. Không nên tăng giới hạn stack một cách mù quáng.

## 16. Phân biệt đúng thuật toán với phân tích thời gian

Phương trình truy hồi mô tả **số bước** hoặc **chi phí**, không tự chứng minh thuật toán trả kết quả đúng.

Để chứng minh một hàm đệ quy đúng, thường cần:

- **Tiền điều kiện:** đầu vào hợp lệ, dữ liệu có tính chất cần thiết (ví dụ mảng đã sắp).
- **Trường hợp cơ sở:** đầu ra đúng và không đệ quy tiếp.
- **Giả thiết quy nạp:** lời gọi con với kích thước nhỏ hơn trả kết quả đúng.
- **Bước ghép:** dùng kết quả con để tạo kết quả đúng của bài toán cha.
- **Tính dừng:** một độ đo không âm giảm theo từng lời gọi.

Ví dụ, truy hồi `T(n)=T(n/2)+Θ(1)` không bảo đảm binary search đúng khi mảng chưa được sắp xếp. Nó chỉ mô tả số bước của một đoạn mã theo cách chọn nhánh đã xác định.

Một thuật toán có thể đúng nhưng chậm, hoặc nhanh nhưng trả sai. **Tính đúng** và **hiệu năng** là hai nghĩa vụ đánh giá khác nhau.

## 17. Tình huống thực tế: xây dựng báo cáo trong nền tảng học tập

Giả sử cần tổng hợp kết quả của n bài học. Có ba cách thiết kế:

**Cách A — duyệt tuần tự:** đọc từng bài đúng một lần rồi cộng điểm.

```text
T(n)=T(n-1)+Θ(1)=Θ(n)
```

**Cách B — chia đôi bằng chỉ số:** chia danh sách thành hai đoạn, tính tổng từng đoạn, cộng hai kết quả.

```text
T(n)=2T(n/2)+Θ(1)=Θ(n)
```

**Cách C — chia đôi nhưng mỗi mức còn quét lại toàn bộ đoạn để dựng một báo cáo tạm:** ngoài hai lời gọi con, xử lý `Θ(n)` phần tử ở mỗi nút.

```text
T(n)=2T(n/2)+Θ(n)=Θ(n log n)
```

Ba thuật toán đều có thể tính đúng **cùng một tổng**, nhưng chi phí khác nhau do cách xử lý dữ liệu. Việc viết “chia để trị” không tự làm chương trình nhanh hơn.

### 17.1. Khi dữ liệu nằm trên mạng hoặc cơ sở dữ liệu

Trong một hệ thống thực:

- Mỗi lời gọi đệ quy có thể thực hiện một truy vấn mạng; **độ trễ I/O** có thể lớn hơn nhiều so với phép cộng hoặc so sánh.
- Chia thành nhiều lời gọi con có thể làm tăng số truy vấn, gây tải hệ thống; có thể cần **batching** hoặc đưa phép tổng hợp về cơ sở dữ liệu.
- Nếu dữ liệu thay đổi giữa các truy vấn, hai nửa có thể đến từ **hai thời điểm khác nhau**; kết quả tổng dù tính chính xác theo từng mảng vẫn không phản ánh một bản chụp nhất quán.
- Khi một số truy vấn được chạy song song, **thời gian hoàn tất** không còn đơn giản bằng tổng các thời gian con: cần phân biệt **tổng công việc** (*work*) và **độ dài đường găng** (*span*).

Vì vậy, phân tích truy hồi là nền tảng, nhưng các hệ thống mạng/DB cần thêm mô hình về I/O, song song, giới hạn tải và sự nhất quán.

## 18. Những nhầm lẫn thường gặp

| Ngộ nhận | Vì sao sai? | Cách sửa |
| --- | --- | --- |
| “Có một lời gọi đệ quy nên `T(n)=O(n)`.” | Một lời gọi trên `n/2` có thể cho `O(log n)`; chi phí ngoài lời gọi cũng quan trọng. | Xác định kích thước con và `f(n)`. |
| “Hai lời gọi luôn nghĩa là `O(2^n)`.” | Hai nửa như merge sort cho `Θ(n log n)`. | So sánh `2T(n/2)` với `2T(n-1)`. |
| “Có n khung stack nên thời gian `O(n)`.” | Một nhánh sâu n có thể kèm nhiều nhánh khác; tổng số nút có thể hàm mũ. | Phân tích thời gian và độ sâu riêng. |
| “Mọi thao tác trên một dòng Python là `O(1)`.” | `slice`, `sum`, `join`, so sánh chuỗi, cấp phát dữ liệu có chi phí phụ thuộc kích thước. | Đếm công việc thật ở mỗi mức. |
| “`T(n)=T(n-1)+O(n)` suy ra `Θ(n²)`.” | Chỉ biết cận trên. | Muốn `Θ` phải có thêm cận dưới phù hợp. |
| “`T(n)=2T(n/2)+Θ(1)` là `Θ(log n)`.” | Có n lá với chi phí cơ sở. | Tính tổng mọi tầng của cây. |
| “BFS hoặc DFS được gọi đệ quy thì đều có truy hồi `2T(n/2)`.” | Số/size bài toán con phụ thuộc đồ thị và chính sách thăm; còn cạnh trùng và visited. | Mô hình phù hợp bằng đỉnh/cạnh đã thăm. |
| “Master theorem giải được mọi truy hồi.” | Chỉ một số dạng đáp ứng điều kiện. | Kiểm tra dạng `aT(n/b)+f(n)` và các giả định. |
| “Kết quả chạy trên dữ liệu nhỏ xác nhận công thức chặt.” | Thực nghiệm hữu hạn chưa chứng minh tiệm cận. | Dùng tổng, quy nạp và kiểm tra cận. |
| “Chi phí thời gian cho phép bỏ qua bộ nhớ.” | Đệ quy sâu dễ vượt stack; mảng tạm tốn RAM. | Phân tích peak memory riêng. |
| “`n` luôn là giá trị số nguyên được truyền vào.” | Đối với số lớn, kích thước đầu vào có thể là số bit. | Nêu rõ thước đo kích thước. |

## 19. Bài tập vận dụng có hướng dẫn đáp án

### Bài 1 — Một lời gọi giảm 1

**Đề:** `T(0)=3` và `T(n)=T(n-1)+4` với `n≥1`. Tìm biểu thức chính xác và bậc tiệm cận.

**Đáp án:** Khai triển `T(n)=3+4n`, nên `T(n)=Θ(n)`.

### Bài 2 — Tổng theo cấp số cộng

**Đề:** `T(0)=1`, `T(n)=T(n-1)+2n`. Tính `T(n)`.

**Đáp án:**

```text
T(n)=1+2(1+2+...+n)
    =1+n(n+1)
    =Θ(n²).
```

### Bài 3 — Giảm còn một nửa

**Đề:** `T(1)=1`, `T(n)=T(n/2)+1` với n là lũy thừa của 2. Tìm T(n).

**Đáp án:** `T(n)=1+log₂n`, nên `Θ(log n)`.

### Bài 4 — Một nửa nhưng quét lại

**Đề:** `T(1)=1`, `T(n)=T(n/2)+n` với n là lũy thừa của 2. Tìm biểu thức chính xác.

**Đáp án:**

```text
T(n)=n+n/2+n/4+...+2+1
    =2n-1
    =Θ(n).
```

Với n=1, công thức cho 1 như điều kiện cơ sở.

### Bài 5 — Hai nửa và công việc tuyến tính

**Đề:** Cho `T(1)=1`, `T(n)=2T(n/2)+n`, n=2^k. Tìm T(n).

**Đáp án:** Có `log₂n` tầng nội bộ, mỗi tầng tốn n; các lá góp n. Vì vậy `T(n)=n log₂n+n=Θ(n log n)`.

### Bài 6 — Hai nửa và công việc hằng số

**Đề:** `T(1)=1`, `T(n)=2T(n/2)+1`, n=2^k. Tìm T(n).

**Đáp án:** Cây là nhị phân đầy đủ với n lá và n−1 nút trong; mỗi nút tốn 1. Tổng `T(n)=2n−1=Θ(n)`.

### Bài 7 — Hai lời gọi giảm một

**Đề:** `T(0)=0`, `T(n)=2T(n-1)+1`. Tìm T(n).

**Đáp án:** `T(n)=2^n−1=Θ(2^n)` khi `n≥1`. Đây là truy hồi về số bước của Tháp Hà Nội.

### Bài 8 — Nhận diện chi phí của lát cắt

**Đề:** Một hàm tìm kiếm chọn một nửa mảng rồi gọi `rec(a[:mid])` trong Python. Có thể coi việc tạo `a[:mid]` là `Θ(1)` không?

**Đáp án:** Không. Lát cắt tạo danh sách mới có số phần tử tỷ lệ với kích thước nửa đang giữ, tốn `Θ(n)` ở mức xét khi nửa dài xấp xỉ n/2. Nếu các mức đều tiếp tục trên một nửa, truy hồi thời gian có dạng `T(n)=T(n/2)+Θ(n)=Θ(n)`, khác phiên bản chỉ số `Θ(log n)`.

### Bài 9 — Trường hợp tốt nhất và xấu nhất

**Đề:** Binary search trả ngay khi phần tử ở vị trí giữa bằng target. Thời gian tốt nhất và xấu nhất là gì?

**Đáp án:** Tốt nhất `Θ(1)`. Xấu nhất `Θ(log(n+1))` khi phải thu hẹp nhiều lần tới khoảng rỗng hoặc phần tử cuối cùng được xét.

### Bài 10 — Master theorem

**Đề:** Dùng Master theorem cho `T(n)=4T(n/2)+n` với n là lũy thừa của 2.

**Đáp án:** `a=4`, `b=2`, `log₂4=2`. Công việc ngoài đệ quy `f(n)=n=O(n^(2-1))` nhỏ hơn `n²` theo đa thức. Trường hợp thứ nhất: `T(n)=Θ(n²)`.

### Bài 11 — Truy hồi nào không khớp Master cơ bản?

**Đề:** Trong hai truy hồi `T(n)=3T(n/3)+n` và `T(n)=T(n-1)+T(n-2)+1`, dạng nào áp dụng trực tiếp Master theorem ba trường hợp cơ bản?

**Đáp án:** Truy hồi thứ nhất có `a=3,b=3,f(n)=n`, `log₃3=1`, nên `T(n)=Θ(n log n)`. Truy hồi Fibonacci có hai kích thước `n-1,n-2`, không thuộc dạng yêu cầu.

### Bài 12 — Phân tích bộ nhớ

**Đề:** Một thuật toán có truy hồi thời gian `T(n)=2T(n/2)+Θ(1)`, với hai lời gọi được thực hiện tuần tự, mỗi khung dùng `Θ(1)` bộ nhớ và không giữ mảng tạm. Độ sâu stack và bộ nhớ phụ là bao nhiêu?

**Đáp án:** Độ sâu `Θ(log n)` khi `n≥2`, bộ nhớ phụ `Θ(log n)`. Tổng thời gian `Θ(n)` không có nghĩa ngăn xếp phải lưu n lời gọi đồng thời.

### Bài 13 — Bài toán tình huống

**Đề:** Một báo cáo học tập đệ quy chia hai nhóm, gọi tính tổng cho từng nhóm rồi **duyệt lại tất cả bản ghi** của nhóm hiện tại để tạo danh sách xuất. Lập truy hồi theo n, giả sử mỗi bước duyệt `Θ(n)`, hai nhóm có kích thước gần n/2.

**Đáp án:** `T(n)=T(⌊n/2⌋)+T(⌈n/2⌉)+Θ(n)`, nên `Θ(n log n)`. Nếu không cần duyệt lại bản ghi mà chỉ cộng hai tổng con trong `Θ(1)`, thời gian có thể còn `Θ(n)`.

## 20. Checklist thực hành khi đọc một hàm đệ quy

1. **Xác định n.** Đó là số phần tử, độ dài chuỗi, số bit hay một đại lượng khác?
2. **Nêu mô hình chi phí.** Phép so sánh, cộng, cắt lát, cấp phát, I/O được tính ra sao?
3. **Xác định phạm vi.** Đang xét worst-case, best-case, average-case hay kỳ vọng?
4. **Ghi trường hợp cơ sở.** `T(0)` hoặc `T(1)` bằng bậc gì? Có nhiều cơ sở không?
5. **Đếm lời gọi con.** Mỗi nhánh điều kiện có thể chạy bao nhiêu lời gọi?
6. **Tính kích thước con.** `n-1`, `n/2` hay không đều?
7. **Tính công việc tại nút.** Vòng lặp, trộn, sao chép, tạo chuỗi, truy vấn mạng?
8. **Lập phương trình.** Không quên `f(n)` hoặc đếm lặp công việc.
9. **Chọn cách giải.** Khai triển, cây đệ quy, quy nạp cận hoặc Master nếu đúng điều kiện.
10. **Kiểm tra làm tròn.** `⌊n/2⌋` và `⌈n/2⌉` có làm mất trường hợp cơ sở không?
11. **Phân tích bộ nhớ riêng.** Độ sâu và dữ liệu tạm sống cùng lúc.
12. **Đối chiếu với mã thực.** Python slicing, số nguyên lớn, I/O và chia sẻ trạng thái có làm lệch mô hình?

### Bảng công thức nhanh

| Dạng truy hồi cơ bản | Kết quả dưới giả định thông thường |
| --- | --- |
| `T(n)=T(n-1)+Θ(1)` | `Θ(n)` |
| `T(n)=T(n-1)+Θ(n)` | `Θ(n²)` |
| `T(n)=T(n/2)+Θ(1)` | `Θ(log n)` |
| `T(n)=T(n/2)+Θ(n)` | `Θ(n)` |
| `T(n)=2T(n/2)+Θ(1)` | `Θ(n)` |
| `T(n)=2T(n/2)+Θ(n)` | `Θ(n log n)` |
| `T(n)=4T(n/2)+Θ(n)` | `Θ(n²)` |
| `T(n)=2T(n-1)+Θ(1)` | `Θ(2^n)` |
| `T(n)=T(n-1)+T(n-2)+Θ(1)` | `Θ(φ^n)` với `φ≈1,618` |

Trong bảng, các hàm có **điều kiện cơ sở chi phí hằng số**, n giảm hợp lệ đến cơ sở, các chi phí `Θ` là dương và các công thức chia theo n/2 được hiểu trên các kích thước phù hợp (hoặc có làm tròn không đổi bậc). Các kết luận là về **thời gian trong mô hình đơn vị chi phí**, không mặc định bao gồm bit-complexity hay I/O.

## 21. Kết luận

Phương trình truy hồi cho phép chuyển mã đệ quy thành một mô hình chi phí có thể tính toán: **tổng thời gian của lời gọi hiện tại bằng chi phí các lời gọi con cộng công việc ngoài đệ quy**. Muốn lập đúng truy hồi, phải biết kích thước từng bài toán con, số lần gọi, công việc tại mỗi mức và trường hợp cơ sở.

Khai triển cho thấy `T(n-1)+Θ(1)` thường là tuyến tính, trong khi `T(n-1)+Θ(n)` là bậc hai. Cây đệ quy giải thích vì sao `2T(n/2)+Θ(n)` cho `Θ(n log n)`, còn `2T(n-1)+Θ(1)` tăng theo hàm mũ. Phép chia đôi không tự bảo đảm tính lôgarit: nếu còn **quét hoặc sao chép tuyến tính** ở từng mức, `T(n/2)+Θ(n)` vẫn là `Θ(n)`.

Trong khoa học máy tính thực hành, **phân tích thời gian, bộ nhớ và tính đúng chương trình phải đi cùng nhau nhưng không được đánh đồng**. Một truy hồi hợp lý có thể trở nên sai nếu bỏ qua chi phí lát cắt, dùng sai mô hình số học, nhầm kích thước đầu vào hay giả định các lời gọi đồng thời không tồn tại. Khi hiểu rõ các giả định, người học có thể tự đánh giá thuật toán đệ quy và đưa ra lựa chọn kỹ thuật phù hợp cho xử lý dữ liệu, mạng, hệ điều hành và cơ sở dữ liệu.
