# Mảng có thứ tự và mảng không có thứ tự

Trong học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**, mảng là nền tảng để hiểu cách bố trí phần tử, truy cập theo chỉ số và đánh đổi giữa tìm kiếm với cập nhật. Cùng một dãy giá trị, việc **duy trì các phần tử theo một thứ tự sắp xếp** hay **để chúng ở vị trí tùy ý** có thể thay đổi đáng kể độ phức tạp của thao tác tìm, chèn và xóa.

Bài học thuộc chương **Mảng**, tập trung vào hai cách tổ chức dữ liệu:

- **Mảng có thứ tự (sorted/ordered array):** các phần tử được sắp theo một khóa và quan hệ so sánh xác định, ví dụ tăng dần theo điểm số.
- **Mảng không có thứ tự (unsorted/unordered array):** không đặt yêu cầu sắp xếp theo khóa; phần tử có thể xuất hiện ở bất kỳ vị trí nào phù hợp với hợp đồng dữ liệu.

Ta sẽ đặc tả bất biến phải giữ, viết thuật toán, tính chi phí thời gian và bộ nhớ, rồi chọn cách biểu diễn phù hợp với khối lượng truy vấn/cập nhật. Tư duy này còn hữu ích khi học danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị.

## 1. “Có thứ tự” nghĩa là gì?

Từ **thứ tự** có thể nói đến hai chuyện khác nhau:

1. **Thứ tự vị trí:** phần tử ở chỉ số 0, 1, 2, …; khi duyệt từ đầu tới cuối, ta nhận được một chuỗi xác định.
2. **Thứ tự sắp xếp theo khóa:** dãy tuân theo quy tắc `a[0] <= a[1] <= ... <= a[n-1]` hoặc một thứ tự so sánh khác.

**“Mảng không có thứ tự” trong bài này chỉ có nghĩa là không được sắp theo khóa.** Nó vẫn có vị trí chỉ số, vẫn có thể duy trì thứ tự được thêm vào và vẫn hỗ trợ truy cập theo chỉ số. Ví dụ, `[8, 3, 7, 1]` là một dãy xác định nhưng chưa được sắp tăng dần.

Giả sử hai mảng cùng chứa các số `4, 1, 7, 3, 4`:

```text
Mảng không sắp xếp:
Chỉ số   0   1   2   3   4
       [ 4 | 1 | 7 | 3 | 4 ]

Mảng đã sắp tăng dần:
Chỉ số   0   1   2   3   4
       [ 1 | 3 | 4 | 4 | 7 ]
```

Cả hai có năm phần tử và có thể nằm trong các ô liên tiếp của bộ đệm. Khác biệt nằm ở **invariant** mà cấu trúc phải bảo đảm, không nằm ở việc hai kiểu mảng sử dụng loại bộ nhớ hoàn toàn khác nhau.

### 1.1. Đặc tả bất biến cho mảng có thứ tự

Với mảng tăng dần có `n` phần tử, bất biến cơ bản là:

```text
Với mọi i thỏa 0 <= i < n - 1:
    a[i] <= a[i + 1]
```

Nếu sắp theo khóa `key(x)`, điều kiện trở thành:

```text
key(a[i]) <= key(a[i + 1])
```

Ví dụ, danh sách hồ sơ có thể được sắp tăng dần theo `score`, hoặc giảm dần theo `created_at`. Thứ tự phải được định nghĩa rõ: tăng hay giảm, so sánh theo trường nào, xử lý hai khóa bằng nhau thế nào. Với phần tử phức hợp, cần một quy tắc so sánh nhất quán; nếu có giá trị không so sánh được theo cách mong muốn, thuật toán sắp xếp và tìm kiếm có thể thất bại hoặc cho kết quả không xác định theo đặc tả.

**Mảng không có thứ tự không cần giữ điều kiện này.** Bất biến của nó vẫn bao gồm kích thước, chỉ số hợp lệ, các phần tử đang tồn tại và có thể cả quy tắc riêng của ứng dụng, chẳng hạn ID là duy nhất.

### 1.2. Mảng cố định và mảng động là phân loại khác

- **Mảng cố định:** sức chứa xác định, ví dụ `int values[10]` trong C. Muốn chèn khi đầy phải có chính sách từ chối hoặc tạo vùng lưu trữ khác.
- **Mảng động:** có thể tăng/giảm số phần tử logic, ví dụ `list` trong Python; khi hết sức chứa nội bộ có thể cấp phát lại.

Một mảng cố định **có thể đã sắp xếp hoặc chưa sắp xếp**; điều tương tự đúng với mảng động. Trong ví dụ Python bên dưới, `list` là **mảng động**, và cả hai cách tổ chức sử dụng chung kiểu này để tập trung vào ảnh hưởng của việc giữ thứ tự.

## 2. Vì sao sắp xếp giúp tìm kiếm nhanh?

### 2.1. Tìm tuyến tính trong mảng không có thứ tự

Với mảng `[8, 3, 7, 1, 9]`, muốn tìm `7` mà không có thông tin sắp xếp, ta kiểm tra từ trái sang phải:

```text
[8, 3, 7, 1, 9]
 ^           so sánh với 8 → chưa thấy
    ^        so sánh với 3 → chưa thấy
       ^     so sánh với 7 → tìm được ở chỉ số 2
```

Mã Python:

```python
def linear_find(values: list[int], target: int) -> int:
    """Trả về chỉ số xuất hiện đầu tiên, hoặc -1 nếu không có."""
    for index, value in enumerate(values):
        if value == target:
            return index
    return -1

print(linear_find([8, 3, 7, 1, 9], 7))  # 2
print(linear_find([8, 3, 7, 1, 9], 4))  # -1
```

Ở trường hợp xấu nhất, phải kiểm tra cả `n` phần tử: **O(n) thời gian**, O(1) bộ nhớ phụ trợ. Trường hợp tốt nhất là O(1) khi mục tiêu ở đầu. Nếu không có giả định về thứ tự, việc gặp giá trị lớn hơn mục tiêu chưa đủ để dừng vì mục tiêu có thể nằm về sau.

### 2.2. Tìm nhị phân trong mảng đã sắp xếp

Với mảng tăng dần `[1, 3, 4, 4, 7, 8, 9]`, muốn tìm `7`, ta có thể xem phần tử giữa. Nếu giá trị giữa nhỏ hơn 7, toàn bộ phần bên trái, kể cả phần tử giữa, không thể là kết quả; nếu lớn hơn 7, bỏ phần bên phải tương ứng.

```text
a = [1, 3, 4, 4, 7, 8, 9]
     0  1  2  3  4  5  6

Tìm 7:
Khoảng [0, 7): giữa 3 → a[3] = 4 < 7 → bỏ [0, 4)
Khoảng [4, 7): giữa 5 → a[5] = 8 > 7 → bỏ [5, 7)
Khoảng [4, 5): giữa 4 → a[4] = 7 → tìm thấy
```

Mỗi bước loại khoảng một nửa số chỉ số còn có thể chứa mục tiêu. Sau khoảng `log₂(n)` bước, chỉ còn một vị trí hoặc biết chắc không tìm thấy: **O(log n) thời gian**, O(1) bộ nhớ phụ trợ khi dùng vòng lặp.

**Tiền điều kiện bắt buộc:** dữ liệu phải được sắp theo **cùng quy tắc so sánh** mà thuật toán tìm sử dụng. Dùng binary search trực tiếp trên mảng chưa sắp là sai về mặt thuật toán, kể cả khi một vài bộ dữ liệu thử tình cờ trả về đúng.

### 2.3. Tìm vị trí đầu tiên bằng lower bound

Khi có nhiều phần tử bằng nhau, tìm nhị phân “gặp đâu trả đó” có thể trả về bất kỳ chỉ số phù hợp nào. Một đặc tả thường hữu ích hơn là:

> Trả về **chỉ số nhỏ nhất** `i` sao cho `a[i] >= target`. Nếu tất cả phần tử nhỏ hơn `target`, trả về `len(a)`.

Đó là thao tác **lower bound**:

```python
def lower_bound(a: list[int], target: int) -> int:
    """a phải được sắp tăng dần; trả về chỉ số đầu tiên a[i] >= target."""
    lo, hi = 0, len(a)  # Đang xét khoảng nửa mở [lo, hi).
    while lo < hi:
        mid = (lo + hi) // 2
        if a[mid] < target:
            lo = mid + 1
        else:
            hi = mid
    return lo

a = [1, 3, 4, 4, 4, 7, 9]
print(lower_bound(a, 4))   # 2
print(lower_bound(a, 5))   # 5
print(lower_bound(a, 10))  # 7 (vị trí chèn cuối mảng).
```

Tại mỗi vòng, thuật toán bảo toàn điều kiện: các phần tử trước `lo` đều nhỏ hơn mục tiêu; các phần tử từ `hi` trở đi đều lớn hơn hoặc bằng mục tiêu, theo giả thiết ban đầu đã sắp. Khi `lo == hi`, vị trí biên được xác định.

Muốn tìm phần tử có thật, kiểm tra biên và giá trị:

```python
def sorted_find(a: list[int], target: int) -> int:
    index = lower_bound(a, target)
    if index < len(a) and a[index] == target:
        return index
    return -1

print(sorted_find([1, 3, 4, 4, 7], 4))  # 2
print(sorted_find([1, 3, 4, 4, 7], 5))  # -1
```

Nếu mảng được sắp **giảm dần**, điều kiện trong binary search cũng phải được đảo cho đúng. Không dùng mã lower bound tăng dần ở trên cho dãy giảm dần.

## 3. Chèn phần tử: chi phí duy trì thứ tự

### 3.1. Mảng không có thứ tự

Nếu chỉ yêu cầu thêm một giá trị mà không quan tâm vị trí sắp xếp, ta có thể thêm ở cuối:

```python
items = [8, 3, 7]
items.append(1)
print(items)  # [8, 3, 7, 1]
```

Trong mảng động tăng `capacity` theo chiến lược phù hợp, `append` tốn **O(1) khấu hao**. Một lần riêng lẻ có thể O(n) nếu phải cấp phát bộ đệm lớn hơn và sao chép phần tử. Nếu là mảng có sức chứa cố định và còn chỗ, việc ghi vào ô trống ở cuối chỉ O(1).

**Nếu đặc tả yêu cầu chèn tại một chỉ số cụ thể và giữ nguyên thứ tự tương đối** của phần tử cũ, mảng chưa sắp vẫn phải dịch các phần tử sau chỉ số đó: O(n) trong trường hợp xấu nhất. Lợi thế O(1) ở đây phụ thuộc vào việc **được phép thêm cuối**.

### 3.2. Mảng có thứ tự

Giả sử mảng tăng dần là `[1, 3, 7, 9]`. Thêm `5` phải đặt giữa `3` và `7`:

```text
Ban đầu:       [1, 3, 7, 9]
Tìm chỗ chèn:        ^
Dịch sang phải: [1, 3, _, 7, 9]
Ghi số mới:     [1, 3, 5, 7, 9]
```

Tìm vị trí bằng binary search chỉ O(log n), nhưng **dịch các phần tử sang phải** có thể tốn O(n). Vì vậy, chèn vào mảng đã sắp có chi phí **O(n) thời gian trường hợp xấu nhất**; không được gọi toàn bộ thao tác là O(log n).

Trong Python, mô-đun `bisect` có hàm `insort_left`:

```python
from bisect import insort_left

sorted_values = [1, 3, 7, 9]
insort_left(sorted_values, 5)
print(sorted_values)  # [1, 3, 5, 7, 9]
```

`insort_left` tìm vị trí chèn bằng binary search rồi chèn vào `list`. Chi phí dịch phần tử chi phối, nên **O(n)**. Nếu giá trị mới không nhỏ hơn phần tử cuối và chỉ cần thêm cuối, thao tác có thể là O(1) khấu hao; nhưng phải kiểm tra điều kiện sắp xếp trước khi làm thế.

### 3.3. Nhiều phần tử cùng khóa

Nếu mảng cho phép giá trị trùng, ví dụ `[1, 4, 4, 7]`:

- **Chèn về bên trái nhóm bằng nhau:** dùng `bisect_left` / `insort_left`.
- **Chèn về bên phải nhóm bằng nhau:** dùng `bisect_right` / `insort_right`.

Cả hai duy trì mảng không giảm. Tuy nhiên, nếu mỗi phần tử là hồ sơ có khóa sắp xếp giống nhau và ứng dụng yêu cầu **giữ thứ tự thời gian thêm** giữa các hồ sơ cùng khóa, cần đặc tả vị trí chèn (thường chọn phía phải), hoặc sử dụng khóa phụ như `(score, sequence_id)`. Đừng giả định chỉ vì mảng đã sắp thì chính sách xử lý bản ghi trùng đã rõ.

## 4. Xóa phần tử: giữ vị trí hay đổi chỗ?

### 4.1. Xóa khỏi mảng đã sắp xếp

Với `[1, 3, 5, 7, 9]`, muốn xóa `5`, ta tìm vị trí (O(log n)) rồi dời `7, 9` sang trái (O(n) trường hợp xấu nhất):

```python
from bisect import bisect_left

def remove_one_sorted(a: list[int], target: int) -> bool:
    """Xóa một lần xuất hiện của target; a phải sắp tăng dần."""
    i = bisect_left(a, target)
    if i == len(a) or a[i] != target:
        return False
    a.pop(i)  # Dịch các phần tử ở sau về bên trái.
    return True

values = [1, 3, 5, 5, 7]
print(remove_one_sorted(values, 5))  # True
print(values)                        # [1, 3, 5, 7]
```

Xóa phần tử ở cuối mảng có thể O(1), nhưng xóa bất kỳ phần tử nào có cận trên O(n). Nếu cần xóa **tất cả** phần tử trùng, có thể tìm hai biên bằng `bisect_left` và `bisect_right` rồi xóa một đoạn bằng slicing; tổng chi phí còn phụ thuộc số phần tử bị dịch.

### 4.2. Xóa khỏi mảng không sắp xếp theo cách giữ nguyên thứ tự vị trí

Ví dụ `items = [8, 3, 7, 1]`, xóa tại chỉ số 1 bằng `items.pop(1)` thu được `[8, 7, 1]`. Phần tử nằm sau chỉ số 1 phải dịch sang trái. Chi phí **O(n)** trường hợp xấu nhất.

Điểm đáng nhớ: **“không sắp xếp theo giá trị” không tự động có nghĩa “được phép đảo trật tự vị trí”**. Nếu dữ liệu là nhật ký sự kiện, thứ tự thêm vào vẫn có thể mang ý nghĩa nghiệp vụ; khi đó phải duy trì thứ tự còn lại.

### 4.3. Xóa nhanh bằng cách thay bằng phần tử cuối

Nếu ứng dụng **không cần giữ thứ tự vị trí**, ta có thể chép phần tử cuối vào chỗ bị xóa rồi bỏ ô cuối. Khi **đã biết chỉ số cần xóa**, thao tác mất O(1) trong một mảng động kiểu `list` của Python:

```python
def remove_at_unordered(a: list[int], index: int) -> int:
    """Xóa O(1) khi đã biết index; không bảo toàn thứ tự vị trí."""
    if index < 0 or index >= len(a):
        raise IndexError("Chỉ số không hợp lệ")

    removed = a[index]
    last = len(a) - 1

    if index != last:
        a[index] = a[last]
    a.pop()
    return removed

a = [8, 3, 7, 1]
print(remove_at_unordered(a, 1))  # 3
print(a)                          # [8, 1, 7]
```

**Giới hạn của mẹo này:**

1. Nếu chỉ biết **giá trị cần xóa** mà chưa biết chỉ số, phải tìm trước bằng tuyến tính O(n) trong mảng không có thứ tự.
2. Phần tử cuối chuyển đến vị trí bị xóa. Nếu một bảng băm khác lưu ánh xạ `id -> index`, phải cập nhật lại chỉ số của phần tử vừa chuyển, nếu không chỉ mục phụ sẽ sai.
3. Không dùng chiến lược này cho mảng đã sắp nếu nó làm mất invariant sắp xếp, hoặc khi API yêu cầu bảo toàn thứ tự còn lại.

## 5. Bảng độ phức tạp hai cách tổ chức

Giả sử `n` là số phần tử, mảng có thứ tự được sắp **tăng dần** và việc so sánh hai khóa tốn O(1). Các chi phí dưới đây áp dụng cho biểu diễn mảng hoặc mảng động thông thường; không tính chi phí tạo khóa phức tạp hay gọi API bên ngoài.

| Thao tác | Mảng không có thứ tự | Mảng có thứ tự | Điều kiện |
|---|---:|---:|---|
| Đọc phần tử theo chỉ số `i` | O(1) | O(1) | Chỉ số hợp lệ. |
| Tìm một giá trị theo khóa | O(n) | O(log n) | Mảng có thứ tự phải sắp đúng quy tắc so sánh. |
| Tìm `k` phần tử bằng khóa | O(n) để quét toàn bộ | O(log n + k) để tìm biên và đọc nhóm | Kết quả trùng nằm liên tiếp khi sắp theo khóa. |
| Thêm cuối | O(1) khấu hao | O(1) khấu hao **nếu** khóa không nhỏ hơn phần tử cuối | Nếu khóa không đạt điều kiện, mảng có thứ tự phải chèn đúng chỗ. |
| Chèn một giá trị bất kỳ | O(1) khấu hao nếu được phép thêm cuối | O(n) trường hợp xấu nhất | Có thứ tự phải dịch dãy sau chỗ chèn. |
| Chèn vào chỉ số `i` và giữ thứ tự các phần tử cũ | O(n) | O(n), đồng thời cần đúng vị trí sắp xếp | Dịch các phần tử. |
| Xóa theo chỉ số, giữ thứ tự còn lại | O(n) | O(n) | Dịch phần đuôi. |
| Xóa theo chỉ số, **được phép đổi vị trí** | O(1) bằng swap-with-last | Không áp dụng tùy ý | Phần tử cuối có thể chuyển chỗ. |
| Xóa theo giá trị | O(n) để tìm, rồi O(1) nếu được xóa đổi chỗ | O(log n) tìm + O(n) dời phần tử | Cận tổng có thứ tự vẫn O(n). |
| Lấy min hoặc max | O(n) | O(1) | Mảng có thứ tự không rỗng; lấy hai đầu dãy. |
| Truy vấn khoảng khóa, trả về `k` kết quả | O(n + k) nếu quét và tạo kết quả | O(log n + k) | Với đầu ra theo chỉ số liên tiếp, việc sao chép `k` kết quả tốn O(k). |
| Chuyển mảng chưa sắp thành mảng đã sắp | O(n log n) ở cận trường hợp xấu nhất với thuật toán so sánh chuẩn | Không cần nếu invariant đang đúng | Chi phí thuật toán sắp xếp thực tế tùy đầu vào/triển khai. |

Bộ nhớ lưu **nội dung logic** của cả hai cách thường là **O(n)**; nếu mảng động có dự phòng sức chứa `capacity >= n`, bộ đệm có thể sử dụng O(capacity). Bản thân việc “có sắp xếp hay không” không buộc phải thêm một chỉ mục phụ. Tuy nhiên, thuật toán sắp xếp cụ thể có thể cần thêm bộ nhớ tạm.

Các giá trị O(1) khấu hao khi tăng mảng động dựa trên **chính sách tăng dung lượng** thích hợp. Một lần cấp phát lại có thể tốn O(n); không nên gọi mỗi lần `append` chắc chắn O(1) trong trường hợp xấu nhất.

## 6. Truy vấn khoảng và phần tử trùng: lợi thế của thứ tự

Giả sử quản lý danh sách điểm:

```text
scores = [42, 50, 60, 60, 60, 72, 80, 95]
```

Muốn lấy mọi điểm nằm trong `[60, 80]`, do mảng đã sắp, ta tìm:

- Chỉ số đầu có giá trị **>= 60** bằng `bisect_left`.
- Chỉ số đầu có giá trị **> 80** bằng `bisect_right`.

Sau đó đọc dải liên tiếp giữa hai chỉ số:

```python
from bisect import bisect_left, bisect_right

scores = [42, 50, 60, 60, 60, 72, 80, 95]
start = bisect_left(scores, 60)
end = bisect_right(scores, 80)

print((start, end))     # (2, 7)
print(scores[start:end])  # [60, 60, 60, 72, 80]
print(end - start)       # 5 phần tử thuộc khoảng.
```

Tìm hai biên mất O(log n), sao chép kết quả gồm `k` phần tử mất O(k), tổng là **O(log n + k)** thời gian và O(k) bộ nhớ đầu ra. Nếu chỉ cần **đếm** số phần tử thuộc khoảng, ta chỉ cần `end - start`, có thể làm trong O(log n) thời gian và O(1) bộ nhớ phụ trợ.

Trong mảng chưa sắp, phải kiểm tra từng phần tử để lọc: O(n) thời gian, hoặc O(n + k) nếu tính cả việc tạo đầu ra theo mô hình tách riêng; bộ nhớ đầu ra O(k). Khi `k` gần `n`, việc xuất ra toàn bộ dữ liệu vẫn cần Ω(k) thời gian dù tìm kiếm biên rất nhanh.

### 6.1. Giá trị trùng: tìm *một* hay tìm *tất cả*?

Trong mảng `[2, 4, 4, 4, 7]`, một lần tìm nhị phân cơ bản có thể trả chỉ số 1, 2 hoặc 3 nếu không đặc tả vị trí. Hai hàm `bisect_left` và `bisect_right` cung cấp **biên chính xác**:

```python
from bisect import bisect_left, bisect_right

a = [2, 4, 4, 4, 7]
first = bisect_left(a, 4)   # 1
after_last = bisect_right(a, 4)  # 4
count = after_last - first  # 3
```

Đây là ví dụ cho thấy **đặc tả đầu ra** quan trọng không kém độ phức tạp thuật toán: “tìm một số 4 bất kỳ” khác với “tìm số 4 đầu tiên” hoặc “đếm tất cả số 4”.

## 7. Giá phải trả khi duy trì mảng có thứ tự

Sắp xếp đem lại khả năng tìm nhanh, nhưng không miễn phí.

### 7.1. Xây ban đầu và các lần chèn về sau

Có `n` phần tử chưa sắp. Hai chiến lược thường gặp:

- **Xây một lần bằng sắp xếp:** tạo mảng rồi sắp theo khóa; với thuật toán so sánh phổ biến, cận trường hợp xấu nhất O(n log n).
- **Chèn từng phần tử vào mảng đang sắp:** tìm nơi chèn, dịch các phần tử. Nếu liên tục chèn vào đầu hoặc ở gần đầu, tổng công cho `n` lần chèn có thể là **O(n²)**.

Tạo một mảng chưa sắp từ `n` giá trị đầu vào cũng cần O(n) để lưu chúng; **lợi ích của mảng chưa sắp** nằm ở việc không phải thực hiện bước sắp xếp và không phải giữ invariant sắp xếp sau mỗi lần cập nhật.

Với dữ liệu **đọc nhiều, cập nhật ít**, một lần trả O(n log n) để sắp thường có thể đáng giá. Với dữ liệu **ghi thường xuyên vào vị trí bất kỳ**, chi phí dịch chuyển O(n) mỗi lần có thể chi phối.

### 7.2. Gom một lô cập nhật rồi sắp/trộn

Giả sử có mảng cũ đã sắp dài `n`, nhận `k` phần tử mới:

1. **Chèn lần lượt:** gọi `insort` k lần, cận trường hợp xấu nhất có thể là O(kn + k²) vì kích thước mảng tăng dần và phải dịch phần tử.
2. **Gom lô:** sắp `k` phần tử mới O(k log k), sau đó trộn hai dãy đã sắp O(n + k). Tổng **O(k log k + n + k)**, đồng thời cần O(n + k) bộ nhớ cho kết quả trộn nếu tạo mảng mới.

Ví dụ:

```python
from heapq import merge

already_sorted = [1, 4, 8, 10]
new_batch = [9, 2, 4]

combined = list(merge(already_sorted, sorted(new_batch)))
print(combined)         # [1, 2, 4, 4, 8, 9, 10]
print(already_sorted)   # [1, 4, 8, 10] vẫn như cũ.
```

Với lô rất nhỏ, chèn ngay có thể đơn giản và đủ nhanh. Với lô lớn và ứng dụng chấp nhận trì hoãn cập nhật vào bản đã sắp, chiến lược gom rồi trộn thường tránh dịch chuyển đi dịch chuyển lại cùng những phần tử cũ.

### 7.3. Thay đổi khóa cũng là một cập nhật thứ tự

Giả sử một mảng hồ sơ được sắp theo `score`. Nếu hồ sơ là đối tượng **khả biến**, sửa `score` trực tiếp qua một tham chiếu khác có thể làm mảng **không còn được sắp**, dù số phần tử và vị trí đối tượng không thay đổi:

```python
players = [
    {"id": "A", "score": 10},
    {"id": "B", "score": 20},
    {"id": "C", "score": 30},
]

players[0]["score"] = 99  # Bất biến sắp tăng theo score bị phá vỡ.
print([p["score"] for p in players])  # [99, 20, 30]
```

Trong trường hợp này, binary search theo `score` **không còn hợp lệ**. Cách xử lý tùy API: lấy hồ sơ ra rồi chèn lại đúng vị trí, quản lý dữ liệu theo giá trị bất biến, hoặc sắp lại cả mảng nếu cần. Cũng phải xét bảng chỉ mục theo ID, nếu ứng dụng đồng thời dùng chỉ mục ngoài mảng.

Mảng chưa sắp không cần bảo toàn thứ tự khóa khi đổi `score`. Tuy nhiên, nó vẫn phải bảo đảm các bất biến ứng dụng khác như ID duy nhất, phạm vi giá trị hợp lệ hoặc quyền sở hữu đối tượng.

## 8. Khi số phần tử rất lớn, thứ tự có đáng duy trì?

Giả sử có `n` giá trị, hệ thống thực hiện `q` truy vấn tìm khóa và `u` lần thêm/xóa:

- **Không sắp:** tìm mỗi lần O(n); thêm cuối O(1) khấu hao và xóa đã biết chỉ số có thể O(1) nếu chấp nhận đổi vị trí.
- **Có sắp:** cần chi phí dựng/sắp ban đầu, tìm mỗi lần O(log n), nhưng phần lớn cập nhật bất kỳ có thể O(n) do dịch chuyển.

Một mô hình đơn giản, chỉ để so sánh **độ lớn tiệm cận**, là:

```text
Không sắp:
    T ≈ O(n) xây dữ liệu + q × O(n) tìm
        + u × O(1) cập nhật đã biết vị trí, được đổi thứ tự

Có sắp:
    T ≈ O(n log n) sắp ban đầu + q × O(log n) tìm
        + u × O(n) chèn/xóa ở vị trí bất kỳ
```

Ở đây `n` được xem gần như cố định để dễ nhìn xu hướng; trên thực tế `n` thay đổi qua các thao tác, cập nhật phải tính chi phí định vị phần tử, và một số cập nhật mảng chưa sắp có thể cần O(n) để tìm khóa. Những chi tiết này phải được thêm vào trước khi dùng mô hình để dự đoán hiệu năng.

**Lưu ý:** phân tích Big-O cho biết tốc độ tăng theo kích thước, không tự tạo ra một điểm hòa vốn chính xác. Bộ nhớ đệm CPU, kích thước phần tử, cách viết vòng lặp, cách tạo khóa, phân bố truy vấn và chính sách cấp phát có thể ảnh hưởng đến kết quả đo.

### 8.1. Ba tình huống quyết định

**Tình huống A — nhật ký sự kiện được ghi liên tục.** Dữ liệu cần giữ đúng thứ tự xảy ra và thường chỉ thêm cuối. Một mảng động chưa sắp theo *giá trị sự kiện* phù hợp; dùng `append` O(1) khấu hao. Từ “chưa sắp” không cho phép tự ý dùng swap-with-last để xóa một sự kiện khi việc giữ thứ tự thời gian là yêu cầu nghiệp vụ.

**Tình huống B — bảng điểm cần truy vấn khoảng.** Các truy vấn như “liệt kê điểm từ 80 đến 90” xuất hiện rất thường xuyên, trong khi điểm chỉ cập nhật theo đợt. Mảng đã sắp theo điểm giúp tìm hai biên O(log n) và trả `k` kết quả O(k). Có thể gom thay đổi rồi trộn hoặc sắp lại theo lô.

**Tình huống C — tập các ID đang hoạt động với thêm/xóa liên tục.** Nếu không cần thứ tự và đã có ánh xạ ID → chỉ số, mảng chưa sắp hỗ trợ xóa bằng phần tử cuối O(1) sau khi tìm được vị trí, kèm cập nhật ánh xạ cho phần tử bị di chuyển. Nếu thường xuyên tìm ID mà **không có chỉ mục phụ**, chi phí tìm tuyến tính O(n) có thể là nút thắt.

## 9. Khi nào cần cân nhắc cấu trúc dữ liệu khác?

Mảng có thứ tự và không có thứ tự chỉ là hai lựa chọn trong thiết kế:

| Nhu cầu chính | Lựa chọn nên xem xét | Lý do |
|---|---|---|
| Truy cập theo chỉ số nhanh, bộ nhớ liên tục, duyệt tuần tự | Mảng hoặc mảng động | Truy cập theo chỉ số O(1); tận dụng tính cục bộ bộ nhớ. |
| Tìm theo khóa rất nhiều, thường xuyên thêm/xóa, không cần thứ tự | Bảng băm | Tra cứu/thêm/xóa theo khóa thường O(1) kỳ vọng trong điều kiện phù hợp, đổi lại có chỉ mục băm và chi phí rehash. |
| Duy trì thứ tự khóa, tìm kiếm và cập nhật đều thường xuyên | Cây tìm kiếm tự cân bằng | Các thao tác tìm/chèn/xóa theo khóa thường O(log n), tránh phải dịch chuyển cả mảng. |
| Thường xuyên lấy phần tử nhỏ nhất/lớn nhất và thêm phần tử mới | Heap/hàng đợi ưu tiên | Truy cập đỉnh O(1), thêm/lấy đỉnh O(log n); không phù hợp để tìm khóa bất kỳ bằng O(log n) nếu không có chỉ mục thêm. |
| Thêm/xóa tại nút đã biết với cấu trúc liên kết | Danh sách liên kết | Có thể đổi liên kết O(1) ở vị trí thích hợp; tra phần tử theo chỉ số thường O(n). |
| Thao tác chỉ trên đầu/cuối theo LIFO/FIFO | Stack/queue/deque | Giao diện thao tác hẹp, dễ duy trì đúng thứ tự nghiệp vụ. |
| Dữ liệu là quan hệ giữa nhiều đối tượng | Đồ thị | Danh sách kề/ma trận kề biểu diễn cạnh và đỉnh; lựa chọn tùy mật độ và truy vấn. |

Không phải cứ gặp “tìm kiếm nhanh” là cần sắp mảng. Nếu chỉ tra cứu chính xác bằng khóa và thay đổi thường xuyên, bảng băm có thể hợp lý hơn. Nếu cần vừa theo thứ tự vừa cập nhật nhanh, cây cân bằng có thể thích hợp. Ngược lại, mảng đã sắp rất hiệu quả khi đọc nhiều, nhất là truy vấn theo khoảng và truy cập tuần tự.

## 10. Một bài kiểm tra đầy đủ bằng Python

Ví dụ sau gộp các thao tác cốt lõi: tìm tuyến tính trên mảng chưa sắp, tìm nhị phân trên mảng đã sắp, chèn giữ thứ tự và xóa đổi chỗ:

```python
from bisect import bisect_left, insort_left

def find_unordered(a: list[int], target: int) -> int:
    for i, value in enumerate(a):
        if value == target:
            return i
    return -1

def find_ordered(a: list[int], target: int) -> int:
    i = bisect_left(a, target)
    return i if i < len(a) and a[i] == target else -1

def delete_unordered_at(a: list[int], i: int) -> int:
    if not 0 <= i < len(a):
        raise IndexError("index ngoài phạm vi")
    removed = a[i]
    a[i] = a[-1]
    a.pop()
    return removed

unordered = [7, 1, 4, 9, 4]
ordered = sorted(unordered)

assert ordered == [1, 4, 4, 7, 9]
assert find_unordered(unordered, 4) == 2
assert find_ordered(ordered, 4) == 1
assert find_ordered(ordered, 6) == -1

insort_left(ordered, 6)
assert ordered == [1, 4, 4, 6, 7, 9]

removed = delete_unordered_at(unordered, 1)
assert removed == 1
assert unordered == [7, 4, 4, 9]

assert all(ordered[i] <= ordered[i + 1]
           for i in range(len(ordered) - 1))
```

Trong hàm `delete_unordered_at`, trường hợp xóa chính phần tử cuối vẫn hoạt động: gán lại giá trị cuối cho chính nó rồi `pop()`. Không có yêu cầu duy trì thứ tự nên cách viết này hợp lệ.

Nếu cần dùng **chỉ mục ngoài** trỏ vào các vị trí trong `unordered`, sau mỗi lần hoán đổi phải cập nhật chỉ mục đó cho phần tử được chuyển. Các assertion trên kiểm tra kết quả một số thao tác cụ thể; chúng không thay thế cho việc xác minh hợp đồng API và bất biến trên mọi dữ liệu.

## 11. Những sai lầm dễ gặp

1. **Nhầm “không sắp xếp” với “không có thứ tự vị trí”.** Mảng chưa sắp vẫn có chỉ số và có thể phải giữ thứ tự thời gian khi duyệt.
2. **Dùng binary search khi dữ liệu chưa được sắp.** Thuật toán dựa vào invariant tăng/giảm; thiếu tiền điều kiện thì kết quả không đáng tin.
3. **Bỏ qua chi phí dịch chuyển khi chèn.** Tìm vị trí O(log n), nhưng `list.insert` có thể di chuyển O(n) phần tử.
4. **Nói xóa mảng chưa sắp luôn O(1).** Chỉ đúng khi đã biết chỉ số và được phép thay bằng phần tử cuối; tìm chỉ số hoặc giữ thứ tự có thể O(n).
5. **Không đặc tả xử lý khóa trùng.** Cần phân biệt một phần tử bất kỳ, phần tử đầu, phần tử cuối và toàn bộ phần tử trùng.
6. **Đổi khóa sắp xếp qua bí danh.** Thay trường khóa có thể phá thứ tự mảng mà không hề gọi thao tác chèn/xóa.
7. **Đánh đồng mảng cố định với mảng đã sắp.** Dung lượng và invariant sắp xếp là hai đặc tính khác nhau.
8. **Không tính chi phí xây dựng lại.** Nếu cập nhật từng lô, chi phí sắp xếp và trộn có thể quyết định phương án phù hợp.
9. **Quên bộ nhớ phụ.** `sorted(a)` tạo danh sách mới, trong khi `a.sort()` biến đổi danh sách hiện có; thuật toán sắp xếp nội bộ cũng có thể dùng bộ nhớ tạm.
10. **Bỏ qua giới hạn của phương pháp so sánh.** Quy tắc so sánh khóa không nhất quán hoặc dữ liệu có giá trị không so sánh được sẽ ảnh hưởng tính đúng của sắp xếp và tìm nhị phân.

## 12. Tự kiểm tra

**Câu 1.** Mảng `[9, 2, 5, 1]` có “thứ tự” không?

**Đáp án:** Có thứ tự **vị trí** theo các chỉ số, nhưng **không được sắp** tăng dần theo giá trị. Trong bài này nó là mảng “không có thứ tự” theo nghĩa *unsorted*.

**Câu 2.** Mảng có thứ tự chứa một triệu số. Vì sao tìm bằng binary search nhanh nhưng chèn một giá trị bất kỳ vẫn có thể chậm?

**Đáp án:** Binary search bỏ một nửa khoảng mỗi bước, mất O(log n); chèn phải dịch các phần tử phía sau vị trí chèn, mất O(n) trường hợp xấu nhất.

**Câu 3.** Trong mảng chưa sắp, xóa bằng cách thay phần tử bị xóa bằng phần tử cuối tốn bao nhiêu nếu đã biết chỉ số?

**Đáp án:** O(1) trên mảng động hỗ trợ truy cập chỉ số và xóa cuối O(1). Nhưng phương pháp thay đổi thứ tự vị trí và không bao gồm chi phí tìm chỉ số ban đầu.

**Câu 4.** Khi có năm phần tử bằng 7 trong mảng đã sắp, tìm nhị phân đơn giản có đảm bảo trả về phần tử 7 đầu tiên không?

**Đáp án:** Không nếu không đặc tả thuật toán tìm biên. Dùng `bisect_left` để tìm chỉ số đầu của nhóm, `bisect_right` để tìm vị trí ngay sau nhóm.

**Câu 5.** Vì sao `sort` và `sorted` trong Python khác nhau đối với người đang giữ tham chiếu đến list?

**Đáp án:** `list.sort()` sửa danh sách tại chỗ nên mọi bí danh tham chiếu đến list thấy thứ tự mới; `sorted(list)` trả về list mới, còn list gốc không bị sửa.

**Câu 6.** Có `n` bản ghi sắp theo điểm. Nếu sửa trực tiếp điểm của một bản ghi qua một tham chiếu khác, thuật toán binary search còn luôn đúng không?

**Đáp án:** Không. Trật tự sắp theo điểm có thể bị phá. Cần cập nhật qua API bảo toàn invariant hoặc xây lại cấu trúc phù hợp.

**Câu 7.** Với nhiều truy vấn khoảng và rất ít lần thay đổi dữ liệu, nên xem xét loại mảng nào?

**Đáp án:** Mảng đã sắp vì tìm hai biên trong O(log n) và đọc `k` phần tử kết quả trong O(k); chi phí sắp ban đầu có thể được bù bằng nhiều truy vấn nhanh.

**Câu 8.** Khi thêm một lô `k` phần tử vào mảng đã sắp dài `n`, cách nào giúp tránh O(kn + k²) lần dịch chuyển trường hợp xấu nhất?

**Đáp án:** Sắp riêng lô mới rồi trộn hai dãy đã sắp; thời gian O(k log k + n + k), đổi lại cần bộ nhớ cho kết quả trộn nếu tạo mảng mới.

## Ghi nhớ

- **Mảng có thứ tự** duy trì quy tắc sắp xếp theo khóa; **mảng không có thứ tự** không duy trì quy tắc đó nhưng vẫn có chỉ số và có thể có thứ tự nghiệp vụ.
- Trên mảng đã sắp, **tìm bằng binary search O(log n)**, truy vấn khoảng O(log n + k), nhưng **chèn/xóa bất kỳ thường O(n)** do phải dịch phần tử.
- Trên mảng chưa sắp, **tìm theo giá trị O(n)**, thêm cuối O(1) khấu hao; **xóa O(1) theo chỉ số** chỉ khi được đổi vị trí bằng phần tử cuối.
- Chi phí bộ nhớ dữ liệu thường O(n) ở cả hai cách; phải xét thêm `capacity` của mảng động, vùng nhớ tạm và chi phí xử lý hàng loạt.
- Hãy chọn cách biểu diễn dựa trên **đặc tả thao tác**, tỷ lệ đọc/ghi, cách xử lý khóa trùng, invariant cần giữ và cả thời gian/bộ nhớ của toàn bộ vòng đời dữ liệu.
