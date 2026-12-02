# Chèn, xóa tại vị trí bất kỳ và dịch chuyển vùng dữ liệu

## 1. Vấn đề: tại sao thêm hoặc xóa giữa mảng động không đơn giản?

**Mảng động** (*dynamic array*) lưu các phần tử theo thứ tự vị trí và có thể mở rộng vùng chứa khi số phần tử tăng. Các cấu trúc quen thuộc như `list` của Python, `std::vector` của C++ và `ArrayList` của Java thể hiện ý tưởng này, dù chi tiết bố trí bộ nhớ và chính sách tăng dung lượng khác nhau.

Với mảng:

```text
Chỉ số:       0    1    2    3    4
Giá trị:    [10,  20,  30,  40,  50]
```

Nếu cần **chèn `25` vào chỉ số `2`**, kết quả đúng phải là:

```text
[10, 20, 25, 30, 40, 50]
```

Ta không thể chỉ ghi `a[2] = 25` vì sẽ làm mất `30`. Tương tự, nếu **xóa giá trị tại chỉ số `1`**, kết quả cần là `[10, 30, 40, 50]`, không để một “lỗ” giữa các phần tử. Để giữ tính liên tục và thứ tự, các phần tử phía sau vị trí thao tác phải **dịch sang phải khi chèn** hoặc **dịch sang trái khi xóa**.

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES**, thao tác này giúp hiểu sâu hơn về **bất biến, chi phí thời gian và bộ nhớ**, đồng thời so sánh mảng động với danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị khi chọn cấu trúc phù hợp.

Sau bài học, bạn có thể:

1. Phân biệt `size` (số phần tử hợp lệ) và `capacity` (số ô đã cấp phát).
2. Thực hiện chèn/xóa tại chỉ số bất kỳ mà giữ nguyên thứ tự các phần tử còn lại.
3. Giải thích **hướng duyệt bắt buộc** khi dịch chuyển các phần tử trong cùng một vùng nhớ.
4. Phân tích chính xác số phần tử phải dịch và tác động của việc tăng dung lượng.
5. Nhận diện các lỗi vượt chỉ số, mất tham chiếu, ghi đè và các trường hợp nên chọn cấu trúc khác.

## 2. Mô hình của mảng động và các bất biến

Giả sử một mảng động được cài đặt bằng vùng chứa `buffer` với:

- `size = n`: số phần tử **đang thuộc mảng**.
- `capacity = c`: số vị trí trong vùng chứa đã cấp phát.
- Các phần tử hợp lệ nằm trong đoạn **nửa mở** `[0, n)`, tức các vị trí `0, 1, ..., n - 1`.
- `n <= c`; các ô trong `[n, c)` là vùng dự phòng, không thuộc dãy giá trị logic.

Ví dụ:

```text
             Các phần tử hợp lệ         Vùng dự phòng
             ┌───────────────────┐      ┌────────────┐
Chỉ số       0    1    2    3           4    5    6
buffer     [10,  20,  30,  40,          ·,   ·,   ·]
             └───────────────────┘      └────────────┘
                 size = 4                 capacity = 7
```

**Bất biến trung tâm:** mọi thao tác phải để mảng ở trạng thái `0 <= size <= capacity`, với các phần tử logic nằm liên tiếp từ chỉ số `0` đến `size - 1` và giữ thứ tự được yêu cầu.

Mảng động không nhất thiết được cấp phát theo đúng `size`. Các ô dư cho phép thêm phần tử khi còn chỗ mà không cần tạo vùng chứa mới. Tuy nhiên, **capacity còn dư chỉ tránh cấp phát lại; nó không loại bỏ việc phải dịch chuyển các phần tử khi chèn ở giữa**.

### Chỉ số nào được chấp nhận?

| Thao tác | Chỉ số hợp lệ khi `size = n` | Lý do |
| --- | --- | --- |
| Đọc hoặc sửa phần tử đã tồn tại | `0 <= i < n` | Phần tử ở `n` chưa tồn tại |
| Chèn phần tử mới | `0 <= i <= n` | Cho phép chèn **trước** phần tử `i`, hoặc chèn cuối khi `i = n` |
| Xóa phần tử | `0 <= i < n` | Không thể xóa vị trí ngoài dãy hiện có |

Trong các thuật toán phía dưới, chỉ số âm được xem là **không hợp lệ** để đơn giản hóa đặc tả. Một số ngôn ngữ/thư viện (chẳng hạn Python) có quy ước riêng cho chỉ số âm; cần phân biệt quy ước API với thuật toán nền tảng.

## 3. Chèn tại vị trí bất kỳ: dịch từ phải sang trái

Giả sử có `n = 4` phần tử và `capacity = 7`. Chèn `25` vào vị trí `i = 2`:

```text
Trước khi chèn:
Chỉ số:      0    1    2    3    4    5    6
           [10,  20,  30,  40,   ·,   ·,   ·]    size = 4

Bước 1:    chuyển 40 từ vị trí 3 sang 4
           [10,  20,  30,  40,  40,   ·,   ·]

Bước 2:    chuyển 30 từ vị trí 2 sang 3
           [10,  20,  30,  30,  40,   ·,   ·]

Bước 3:    ghi 25 vào vị trí 2
           [10,  20,  25,  30,  40,   ·,   ·]    size = 5
```

Mỗi phần tử từ vị trí `i` đến `n - 1` phải dịch sang phải **một ô**. Vì vùng đích nằm chồng lên vùng nguồn, phải bắt đầu từ **cuối dãy** để không phá hủy dữ liệu chưa chuyển.

### 3.1. Thuật toán với vùng chứa đã đủ chỗ

```text
INSERT_AT(buffer, size, capacity, i, value):
    yêu cầu 0 <= i <= size
    yêu cầu size < capacity

    for j = size downto i + 1:
        buffer[j] = buffer[j - 1]

    buffer[i] = value
    size = size + 1
    return size
```

Ý nghĩa của vòng lặp: với `j = n, n - 1, ..., i + 1`, sao chép giá trị cũ ở ô `j - 1` sang ô `j`. Ô `j - 1` vẫn chưa bị ghi đè trước thời điểm đọc, bởi ta tiến từ phải sang trái.

Phiên bản Python mô phỏng **vùng chứa cố định** và trả về `size` mới:

```python
def insert_at(buffer, size, index, value):
    if not 0 <= index <= size:
        raise IndexError("Chỉ số chèn không hợp lệ")
    if size >= len(buffer):
        raise OverflowError("Không còn ô dự phòng")

    # Phải dịch từ phải sang trái.
    for j in range(size, index, -1):
        buffer[j] = buffer[j - 1]

    buffer[index] = value
    return size + 1

buffer = [10, 20, 30, 40, None, None, None]
size = 4
size = insert_at(buffer, size, 2, 25)

print(buffer[:size])     # [10, 20, 25, 30, 40]
print(size)              # 5
```

`None` trong ví dụ chỉ là ký hiệu cho ô dự phòng; trong một mảng động thực tế, ô không thuộc vùng `[0, size)` không cần mang giá trị đặc biệt. Khi dùng bộ đệm số nguyên hay vùng nhớ thấp cấp, cách truy cập các ô chưa khởi tạo còn phụ thuộc ngôn ngữ.

### 3.2. Ba trường hợp biên

| Trường hợp | Trước | Sau khi chèn `x` | Số phần tử phải dịch |
| --- | --- | --- | --- |
| Chèn đầu, `i = 0` | `[A, B, C]` | `[x, A, B, C]` | `n = 3` |
| Chèn giữa, `i = 1` | `[A, B, C]` | `[A, x, B, C]` | `n - i = 2` |
| Chèn cuối, `i = n` | `[A, B, C]` | `[A, B, C, x]` | `0` |

Mảng rỗng có `size = 0`: vị trí chèn duy nhất hợp lệ là `i = 0`. Nếu đã có ít nhất một ô dự phòng, thuật toán ghi trực tiếp phần tử mà không chạy vòng dịch chuyển.

### 3.3. Vì sao dịch từ trái sang phải là sai?

Giả sử viết vòng lặp như sau:

```python
# SAI: ghi đè dữ liệu sẽ còn được dùng.
for j in range(index, size):
    buffer[j + 1] = buffer[j]
```

Với `[A, B, C, D, ·]` và `index = 1`, bước đầu tạo `[A, B, B, D, ·]`; bước kế tiếp lấy **B vừa ghi** ở vị trí 2 thay cho C ban đầu, khiến B bị nhân lên. Lỗi không nằm ở thiếu capacity mà ở **thứ tự xử lý vùng nguồn và vùng đích chồng lấn**.

## 4. Xóa tại vị trí bất kỳ: dịch từ trái sang phải

Để xóa phần tử tại vị trí `i`, ta phải giữ nguyên thứ tự các phần tử phía sau bằng cách đưa chúng sang trái một ô.

Ví dụ xóa phần tử ở `i = 1` khỏi mảng có `n = 5`:

```text
Trước khi xóa:
Chỉ số:      0    1    2    3    4    5
           [10,  20,  30,  40,  50,   ·]    size = 5

Ghi 30 vào ô 1:
           [10,  30,  30,  40,  50,   ·]

Ghi 40 vào ô 2:
           [10,  30,  40,  40,  50,   ·]

Ghi 50 vào ô 3:
           [10,  30,  40,  50,  50,   ·]

Giảm size từ 5 xuống 4:
           [10,  30,  40,  50]         size = 4
                                      (ô 4 không còn thuộc mảng logic)
```

Lần này phải dịch **từ trái sang phải**. Nếu đọc các ô từ phải sang trái, giá trị ở cuối có thể bị ghi đè lặp lại và mất dãy cần giữ.

### 4.1. Thuật toán xóa và trả về phần tử vừa xóa

```text
REMOVE_AT(buffer, size, i):
    yêu cầu 0 <= i < size

    removed = buffer[i]
    for j = i to size - 2:
        buffer[j] = buffer[j + 1]

    size = size - 1
    giải phóng/xóa tham chiếu dư tại buffer[size] nếu cần
    return removed, size
```

Ví dụ Python:

```python
def remove_at(buffer, size, index):
    if not 0 <= index < size:
        raise IndexError("Chỉ số xóa không hợp lệ")

    removed = buffer[index]
    for j in range(index, size - 1):
        buffer[j] = buffer[j + 1]

    size -= 1
    buffer[size] = None   # Bỏ tham chiếu dư trong ví dụ dùng list
    return removed, size

buffer = [10, 20, 30, 40, 50, None]
size = 5
removed, size = remove_at(buffer, size, 1)

print(removed)            # 20
print(buffer[:size])      # [10, 30, 40, 50]
print(size)               # 4
```

Việc gán `buffer[size] = None` không tham gia vào thứ tự logic của mảng, nhưng **quan trọng khi mô phỏng bằng một list chứa tham chiếu**: nếu không xóa ô dư, list nền vẫn giữ một tham chiếu đến đối tượng bị bỏ khỏi dãy hợp lệ. Với kiểu giá trị nguyên thủy, không nhất thiết phải ghi một giá trị rỗng vào ô đó; vấn đề hủy đối tượng, giải phóng tài nguyên hoặc xóa thông tin nhạy cảm phụ thuộc ngôn ngữ và đặc tả container.

### 4.2. Các trường hợp biên

- **Xóa đầu, `i = 0`:** phải dịch `n - 1` phần tử. Đây là nguyên nhân thao tác lấy phần tử đầu của mảng động thông thường có chi phí `O(n)`.
- **Xóa giữa:** dịch `n - i - 1` phần tử.
- **Xóa cuối, `i = n - 1`:** không phải dịch phần tử nào, chỉ điều chỉnh số phần tử hợp lệ và xử lý phần tử bị loại bỏ.
- **Mảng rỗng:** mọi yêu cầu xóa theo chỉ số đều không hợp lệ; cần báo lỗi hoặc trả trạng thái thất bại có chủ đích.

Nếu yêu cầu **không cần bảo toàn thứ tự**, có lựa chọn khác: ghi phần tử cuối đè lên phần tử tại `i` rồi giảm `size`. Thao tác này `O(1)` khi đã biết chỉ số, nhưng **đổi thứ tự** của mảng:

```python
def remove_unordered(items, index):
    if not 0 <= index < len(items):
        raise IndexError("Chỉ số không hợp lệ")
    removed = items[index]
    items[index] = items[-1]
    items.pop()
    return removed

data = [10, 20, 30, 40, 50]
remove_unordered(data, 1)
print(data)               # [10, 50, 30, 40]
```

Ở đây `items.pop()` lấy phần tử **cuối** của list Python, nên không phải dời phần tử phía sau; chi phí xóa thường `O(1)` khi đã biết `index`. Cần kiểm tra yêu cầu nghiệp vụ trước khi dùng vì kết quả không còn giữ thứ tự ban đầu.

## 5. Phân tích chính xác chi phí dịch chuyển

Với `n` phần tử và chỉ số `i` hợp lệ, giả sử đã có đủ dung lượng:

| Thao tác | Số phần tử phải dịch | Thời gian | Bộ nhớ tạm cho thao tác |
| --- | --- | --- | --- |
| Chèn tại `i` | `n - i` | `O(n - i + 1)` | `O(1)` |
| Xóa tại `i`, giữ thứ tự | `n - i - 1` | `O(n - i)` | `O(1)` |
| Xóa tại `i`, không giữ thứ tự | `0` | `O(1)` | `O(1)` |
| Chèn tại cuối `i = n` | `0` | `O(1)` nếu còn capacity | `O(1)` |
| Xóa phần tử cuối `i = n - 1` | `0` | `O(1)` | `O(1)` |

Trong bảng, `O(n - i + 1)` và `O(n - i)` tính cả công việc cố định để cập nhật `size`, ghi/chụp phần tử; không có ý rằng thao tác xóa cuối tốn `O(0)`. Nhìn trên mọi chỉ số có thể xảy ra, cả chèn và xóa **bảo toàn thứ tự tại vị trí bất kỳ** đều có thời gian xấu nhất `O(n)`.

**Phân biệt với truy cập theo chỉ số:** mảng động có thể đọc `a[i]` trong `O(1)`, nhưng một thao tác chèn trước `a[i]` vẫn cần dịch nhiều ô. Một cấu trúc có truy cập nhanh không mặc nhiên có cập nhật ở mọi vị trí nhanh.

### Phần tử được dịch chuyển là gì?

Trong một `list` Python, việc dịch vị trí thường chuyển các **tham chiếu** tới đối tượng, không tự deep-copy mọi đối tượng phần tử. Trong mảng số nguyên liên tục, việc chuyển một phần tử thường là chuyển các byte của giá trị. Với đối tượng có tài nguyên, hàm tạo/hàm gán/hủy trong C++ hoặc cơ chế quản lý bộ nhớ khác có thể làm chi phí mỗi phần tử lớn hơn một phép ghi máy đơn giản.

Vì vậy, `O(k)` cho dịch chuyển `k` phần tử là mô hình khi chi phí di chuyển một phần tử được xem là hằng số hoặc theo đặc tả container. Nếu mỗi phần tử phải sao chép một payload có kích thước thay đổi, cần cộng chi phí sao chép payload đó.

## 6. Khi hết capacity: phải mở rộng trước khi dịch chuyển

Giả sử `size = capacity = 4`, mảng đang là `[10, 20, 30, 40]`. Trước khi chèn `25` tại `i = 2`, **không tồn tại ô số 4 để đẩy `40` sang**. Một mảng động điển hình sẽ:

1. Xác định capacity mới đủ chứa `n + 1` phần tử.
2. Cấp phát hoặc mở rộng vùng chứa.
3. Sao chép/di chuyển dữ liệu cần thiết sang vùng đủ lớn.
4. Dịch đoạn sau vị trí chèn (hoặc kết hợp việc chuyển và chèn trong một lần).
5. Ghi phần tử mới và cập nhật `size`.

```mermaid
flowchart TD
    A[Chèn value tại index] --> B{index hợp lệ?}
    B -->|Không| X[Báo lỗi]
    B -->|Có| C{size nhỏ hơn capacity?}
    C -->|Không| D[Mở rộng vùng chứa]
    C -->|Có| E[Dịch đoạn từ index đến cuối sang phải]
    D --> E
    E --> F[Ghi value và tăng size]
```

Trong nhiều triển khai, `capacity` tăng theo **một hệ số lớn hơn 1** để tránh cấp phát lại mỗi khi thêm một phần tử. Ví dụ, nhân đôi capacity từ 4 lên 8 chỉ là **mô hình minh họa**; `list` Python, `ArrayList` Java và `std::vector` C++ không bắt buộc cùng một hệ số tăng.

### 6.1. Ví dụ tự xây dựng mảng động đơn giản trong Python

Đoạn mã sau dùng một list Python làm bộ đệm và một biến `_size` để thể hiện **ranh giới logic**. Đây là mô hình giáo dục; bản thân list Python đã là mảng động và có cơ chế cấp phát riêng.

```python
class DynamicArray:
    def __init__(self):
        self._buf = []
        self._size = 0

    def __len__(self):
        return self._size

    @property
    def capacity(self):
        return len(self._buf)

    def values(self):
        return self._buf[:self._size]

    def _grow(self):
        new_capacity = max(1, 2 * self.capacity)
        new_buf = [None] * new_capacity
        for i in range(self._size):
            new_buf[i] = self._buf[i]
        self._buf = new_buf

    def insert(self, index, value):
        if not 0 <= index <= self._size:
            raise IndexError("Chỉ số chèn không hợp lệ")
        if self._size == self.capacity:
            self._grow()

        for j in range(self._size, index, -1):
            self._buf[j] = self._buf[j - 1]

        self._buf[index] = value
        self._size += 1

    def remove_at(self, index):
        if not 0 <= index < self._size:
            raise IndexError("Chỉ số xóa không hợp lệ")

        removed = self._buf[index]
        for j in range(index, self._size - 1):
            self._buf[j] = self._buf[j + 1]

        self._size -= 1
        self._buf[self._size] = None
        return removed

arr = DynamicArray()
for x in (10, 20, 30, 40):
    arr.insert(len(arr), x)

print(arr.values(), arr.capacity)
# [10, 20, 30, 40] 4

arr.insert(2, 25)
print(arr.values(), arr.capacity)
# [10, 20, 25, 30, 40] 8

print(arr.remove_at(1))    # 20
print(arr.values())        # [10, 25, 30, 40]
```

**Bất biến sau mỗi thao tác:** `0 <= _size <= capacity` và `_buf[:_size]` chứa chính xác các phần tử theo thứ tự mong đợi. Sau khi xóa, ví dụ giữ nguyên capacity để tránh cấp phát thường xuyên nếu phần tử lại được thêm.

### 6.2. Amortized `O(1)` cho chèn cuối không áp dụng cho mọi vị trí

Nếu capacity tăng theo hệ số cố định lớn hơn 1, chuỗi các lần **chèn cuối** từ mảng rỗng có tổng số phần tử phải sao chép do resize là `O(m)` sau `m` lần thêm. Vì thế thời gian **amortized** cho mỗi lần chèn cuối là `O(1)`, dù có lần resize riêng lẻ phải chuyển `O(n)` phần tử.

Ngược lại, nếu luôn chèn vào **đầu**, mỗi lần cần dịch toàn bộ `n` phần tử đang có, dù không phải resize. Với `m` lần chèn đầu:

\[
0+1+2+\cdots+(m-1)=\frac{m(m-1)}{2}=\Theta(m^2)
\]

Tăng capacity giúp giảm **số lần cấp phát**, không thể xóa chi phí dịch chuyển do yêu cầu **giữ thứ tự**.

### 6.3. Bộ nhớ khi resize và xóa

Nếu phải cấp phát một vùng mới có `c_{\text{new}}` ô trong khi vùng cũ `c_{\text{old}}` vẫn còn tồn tại, **bộ nhớ đỉnh của hai vùng chứa** có thể xấp xỉ:

\[
M_{\text{peak, buffer}}\approx(c_{\text{old}}+c_{\text{new}})\times s
\]

với `s` là số byte mỗi ô. Biểu thức chưa tính header, padding, đối tượng được trỏ tới và tài nguyên khác. Một số allocator có thể mở rộng tại chỗ và không cần đồng thời cả hai khối.

Xóa một phần tử **không nhất thiết làm capacity giảm**. Việc giữ vùng chứa đã cấp phát thường giúp thêm lại phần tử nhanh hơn; muốn trả RAM về hệ thống có thể cần chính sách thu hẹp riêng, điều này cũng có chi phí cấp phát/sao chép và dễ gây lặp đi lặp lại nếu dữ liệu dao động sát ngưỡng.

## 7. Triển khai thực tế: Python, C++ và thao tác vùng nhớ chồng lấn

### 7.1. Python `list`: thao tác sẵn có

Trong Python không cần tự viết vòng dịch phần tử cho list thông thường:

```python
items = ["A", "B", "C", "D"]
items.insert(2, "X")
print(items)               # ['A', 'B', 'X', 'C', 'D']

removed = items.pop(1)
print(removed)             # B
print(items)               # ['A', 'X', 'C', 'D']

del items[1:3]             # Xóa một đoạn liên tiếp
print(items)               # ['A', 'D']
```

`list.insert(i, value)` chèn trước chỉ số `i` và `list.pop(i)` xóa/trả phần tử ở vị trí `i`. API Python hỗ trợ **chỉ số âm** và điều chỉnh chỉ số chèn ngoài biên theo quy ước riêng; mã mô phỏng ở các phần trước cố ý kiểm tra nghiêm ngặt `0 <= i <= size`.

Thao tác `insert`, `pop(i)` và `del` ở đầu/giữa list vẫn có thể mất `O(n)` do dời tham chiếu. Việc Python cung cấp sẵn phương thức không làm thay đổi bản chất độ phức tạp.

### 7.2. C++ `std::vector`: lưu ý iterator và địa chỉ

`std::vector` lưu các phần tử liên tiếp về mặt bố cục và hỗ trợ `insert`, `erase`:

```cpp
#include <iostream>
#include <vector>

int main() {
    std::vector<int> a{10, 20, 30, 40};
    a.insert(a.begin() + 2, 25);
    // a = {10, 20, 25, 30, 40}

    a.erase(a.begin() + 1);
    // a = {10, 25, 30, 40}

    for (int x : a) std::cout << x << ' ';
    // 10 25 30 40
}
```

Khi `insert` khiến vector phải cấp phát lại, **toàn bộ** iterator, con trỏ và tham chiếu vào các phần tử cũ có thể mất hiệu lực. Nếu không cấp phát lại, `insert` vẫn làm mất hiệu lực các iterator/tham chiếu tại hoặc sau vị trí chèn. Với `erase`, các iterator/tham chiếu tại hoặc sau vị trí xóa (kể cả iterator `end()` cũ) cũng không còn hợp lệ theo quy tắc của vector. Vì thế không nên giữ địa chỉ phần tử rồi tiếp tục dùng sau khi chèn/xóa mà không kiểm tra điều kiện hiệu lực.

Một container lưu **đối tượng trực tiếp** có thể phải thực hiện move/copy assignment khi dịch phần tử; đây không nhất thiết tương đương với sao chép byte thô.

### 7.3. C: dùng `memmove` cho vùng byte chồng lấn

Với mảng các giá trị `int` thuần túy đã có đủ chỗ, có thể dịch cả khối bằng `memmove`. Hàm này được thiết kế để xử lý **vùng nguồn và đích chồng lấn**; `memcpy` không bảo đảm điều đó.

```c
#include <stdbool.h>
#include <stddef.h>
#include <string.h>

bool insert_int(int *a, size_t *size, size_t capacity,
                size_t pos, int value) {
    if (pos > *size || *size >= capacity) return false;
    size_t count = *size - pos;
    if (count > 0) {
        memmove(a + pos + 1, a + pos, count * sizeof a[0]);
    }
    a[pos] = value;
    ++*size;
    return true;
}

bool erase_int(int *a, size_t *size, size_t pos) {
    if (pos >= *size) return false;
    size_t count = *size - pos - 1;
    if (count > 0) {
        memmove(a + pos, a + pos + 1, count * sizeof a[0]);
    }
    --*size;
    return true;
}
```

Đoạn này minh họa dịch mảng `int`, **không tự cấp phát lại** và giả định con trỏ đến vùng chứa hợp lệ với `capacity` đã cho. Cần áp dụng thêm kiểm tra hợp lệ của `a`/`size` và tránh tràn số kích thước trong mã thư viện sản xuất. Sau `erase_int`, ô ở vị trí bằng `*size` cũ vẫn có thể giữ dữ liệu byte cũ nhưng không còn thuộc dãy logic.

**Không dùng `memmove` một cách máy móc cho đối tượng C++ có constructor, destructor hoặc phép move/copy đặc biệt.** Với kiểu C++ đó, hãy dùng thao tác của container hoặc thuật toán phù hợp với quy tắc di chuyển đối tượng. Thực hiện byte-copy tùy tiện có thể vi phạm vòng đời và bất biến của đối tượng.

## 8. Chèn hoặc xóa nhiều phần tử cùng lúc

Khi cần chèn cả một đoạn gồm `k` phần tử ở vị trí `i`, cách hiệu quả thường là:

1. Bảo đảm capacity đủ cho `n + k` phần tử.
2. Dịch một lần toàn bộ đoạn đuôi `[i, n)` sang phải `k` ô, theo hướng phù hợp.
3. Ghi `k` phần tử mới vào `[i, i+k)`.

Nếu có đủ capacity và sao chép từng phần tử tốn `O(1)`, chi phí chuyển đoạn là `O(n-i)` và ghi đoạn mới là `O(k)`, tổng `O(n-i+k)`. Chèn từng phần tử bằng `insert` lặp lại có thể khiến **cùng một đoạn đuôi bị dời nhiều lần**, với chi phí lớn hơn nhiều.

Ví dụ dùng phép gán lát cắt của Python:

```python
data = [10, 20, 60, 70]
data[2:2] = [30, 40, 50]
print(data)  # [10, 20, 30, 40, 50, 60, 70]

del data[1:4]  # Xóa [20, 30, 40] trong một thao tác
print(data)    # [10, 50, 60, 70]
```

Trong trường hợp xóa một đoạn `[i, j)`, ta chỉ cần dịch đoạn đuôi bắt đầu từ `j` sang vị trí `i` rồi giảm `size` đi `j-i`. Khi việc dọn các ô còn dư cần thiết, phải dọn đúng những ô sau `size` mới.

**Cảnh báo với dữ liệu nguồn tự tham chiếu:** nếu các phần tử cần chèn được lấy từ chính vùng mảng đang bị sửa, việc dời và ghi có thể làm thay đổi nguồn trong khi đọc. Hãy xét kỹ ngữ nghĩa của thư viện hoặc tạo snapshot tạm của đoạn nguồn khi cần, đặc biệt trong triển khai thủ công.

## 9. Ví dụ tình huống: chọn đúng thao tác và cấu trúc

### 9.1. Danh sách bản ghi đang hiển thị

Một giao diện hiển thị `10.000` kết quả theo thứ tự. Người dùng thêm một mục vào vị trí đầu: nếu lưu bằng mảng động và giữ thứ tự, thao tác thường phải dịch gần `10.000` tham chiếu. Nếu người dùng **chủ yếu đọc theo chỉ số và thêm ở cuối**, mảng động vẫn có lợi vì truy cập ngẫu nhiên nhanh, duyệt liên tục và overhead tương đối thấp.

Nếu **thường xuyên chèn gần cùng một vị trí con trỏ chỉnh sửa**, cấu trúc như *gap buffer* có thể giảm số phần tử phải dời khi chỉnh sửa gần con trỏ. Nhưng việc di chuyển con trỏ chỉnh sửa đến xa vị trí hiện tại vẫn có thể phải dời dữ liệu.

### 9.2. Hàng đợi công việc

Nếu liên tục **thêm cuối và lấy đầu**, dùng `list.pop(0)` trong Python sẽ phải dời các phần tử còn lại và tốn `O(n)` cho mỗi lần lấy đầu. Một `deque` hoặc queue vòng cho phép thao tác đầu/cuối phù hợp trong `O(1)` điển hình, vì không phải dời cả dãy sau mỗi lần lấy.

```python
from collections import deque

jobs = deque(["A", "B", "C"])
jobs.append("D")
first = jobs.popleft()
print(first, list(jobs))   # A ['B', 'C', 'D']
```

Lựa chọn này liên hệ tới **queue**, không phải vì mảng động “kém” nói chung mà vì **mẫu thao tác** yêu cầu lấy đầu thường xuyên.

### 9.3. Cấu trúc cần duy trì thứ tự khóa

Nếu một mảng luôn được **sắp xếp**, có thể tìm vị trí chèn bằng tìm kiếm nhị phân `O(log n)`. Tuy nhiên, sau khi tìm xong vẫn phải dời các phần tử để chèn, nên **tổng chi phí chèn vẫn là `O(n)` trong trường hợp xấu nhất**.

Nếu có nhiều truy vấn theo khóa và cập nhật liên tục, một **cây tìm kiếm cân bằng** có thể giúp thao tác theo khóa ở `O(log n)`, đổi lại là con trỏ, metadata và việc duy trì cân bằng. Nếu chỉ cần kiểm tra khóa tồn tại mà không cần thứ tự, **bảng băm** có thể phù hợp hơn về thời gian tra cứu kỳ vọng, với chi phí bộ nhớ và quản lý va chạm.

### 9.4. Thêm/xóa đỉnh hoặc cạnh trong đồ thị

Danh sách kề của đồ thị thường dùng mảng động cho các hàng xóm. Thêm một cạnh vào cuối danh sách kề có thể `O(1)` amortized; **xóa cạnh ở giữa mà phải giữ thứ tự** sẽ cần dời phần tử trong hàng đó, tốn `O(\deg(u))` trong trường hợp xấu nhất. Nếu thứ tự hàng xóm không quan trọng và đã biết vị trí cạnh, có thể xóa kiểu “đổi bằng phần tử cuối” để giảm thời gian dời; nhưng phải cập nhật chỉ mục phụ nếu ứng dụng có ánh xạ cạnh → vị trí.

## 10. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Dịch sang phải từ trái sang phải | Ghi đè phần tử chưa di chuyển, tạo bản sao lặp | Chèn: duyệt từ `size - 1` về `index` |
| Dịch sang trái từ phải sang trái | Làm mất giá trị còn cần dịch | Xóa: duyệt từ `index + 1` về cuối theo chiều tăng |
| Chèn khi `size == capacity` mà chưa mở rộng | Ghi ngoài vùng chứa hợp lệ | Cấp phát/mở rộng trước khi dịch |
| Không phân biệt `size` với `capacity` | Đọc ô dự phòng như dữ liệu thật | Duy trì bất biến `0 <= size <= capacity` |
| Quên giảm/tăng `size` | Dãy logic thiếu hoặc thừa phần tử | Cập nhật `size` đúng một lần sau thao tác thành công |
| Xóa xong vẫn giữ tham chiếu ở ô dư | Đối tượng có thể bị giữ sống ngoài ý muốn | Giải phóng/đặt ô dư theo cơ chế của ngôn ngữ |
| Giữ con trỏ/iterator cũ sau chèn/xóa | Truy cập sai vị trí hoặc tham chiếu không hợp lệ | Tuân thủ quy tắc hiệu lực của container |
| Lặp duyệt mảng rồi chèn/xóa tùy ý ngay trong vòng | Bỏ sót hoặc xử lý lặp phần tử | Thiết kế lại vòng lặp, dùng chỉ số và cập nhật có kiểm soát |
| Nhầm “đã tìm được vị trí nhanh” với “chèn nhanh” | Đánh giá sai độ phức tạp tổng thể | Tính cả phần tử cần dịch, không chỉ tìm chỉ số |
| Dùng xóa không giữ thứ tự trong dữ liệu cần thứ tự | Sai yêu cầu nghiệp vụ | Chỉ dùng swap-with-last khi thứ tự không quan trọng |

### Thử nghiệm các trường hợp biên

Một triển khai chèn/xóa đáng tin cần được kiểm tra ít nhất với: mảng rỗng; một phần tử; chèn đầu/giữa/cuối; xóa đầu/giữa/cuối; hết capacity; phần tử trùng nhau; phần tử `None` được phép trong dữ liệu; chèn/xóa liên tiếp; và các chỉ số `-1`, `size`, `size + 1` theo quy tắc API đã chọn.

Trong ví dụ cấp thấp, nên kiểm tra thêm không truy cập trước/sau vùng nhớ, không rò rỉ tài nguyên khi resize thất bại và không để trạng thái `size` thay đổi nếu thao tác chèn bị từ chối.

## 11. Quy trình phân tích bài toán

Khi gặp yêu cầu chèn hoặc xóa phần tử trong dãy:

1. **Chốt yêu cầu thứ tự.** Nếu thứ tự không quan trọng, cân nhắc xóa bằng phần tử cuối.
2. **Xác định vị trí và tần suất.** Chèn/xóa cuối, đầu hay giữa? Bao nhiêu lần trên mỗi lượt xử lý?
3. **Tách thời gian tìm vị trí và thời gian cập nhật.** Tìm bằng chỉ số, tìm giá trị, hay tìm nhị phân có độ phức tạp riêng; dịch chuyển là chi phí bổ sung.
4. **Tính số phần tử phải dịch.** Chèn: `n - i`; xóa giữ thứ tự: `n - i - 1`.
5. **Xem capacity và bộ nhớ đỉnh.** Thao tác có gây resize, tạo bản sao hay giải phóng nhiều tham chiếu không?
6. **Đảm bảo bất biến.** Chỉ số hợp lệ, hướng dịch đúng, `size` cập nhật đúng, và mọi phần tử còn lại giữ thứ tự mong đợi.
7. **Chọn cấu trúc theo mẫu thao tác.** Mảng động cho truy cập chỉ số và thêm cuối; deque cho đầu/cuối; danh sách liên kết khi đã có nút/iterator thích hợp; cây/bảng băm khi cần thao tác theo khóa.

## 12. Bài tập tự kiểm tra

1. Mảng động có `size = 6`, `capacity = 10`. Nếu chèn `99` tại `index = 2`, phải dịch bao nhiêu phần tử? Mô tả thứ tự các ô được ghi.
2. Với mảng `[5, 10, 15, 20, 25]`, hãy mô phỏng xóa chỉ số `1`. Sau khi xóa, `size` là bao nhiêu? Cần dịch mấy phần tử?
3. Giải thích tại sao vòng lặp dịch sang phải **bắt đầu từ `index`** làm hỏng dữ liệu trong vùng nguồn và đích chồng lấn. Cho một ví dụ cụ thể.
4. Chèn vào **cuối** mảng đang đầy capacity có còn `O(1)` ở lần thao tác đó không? Vì sao độ phức tạp **amortized** cho một chuỗi thêm cuối có thể vẫn là `O(1)`?
5. Một ứng dụng xóa phần tử đầu mảng động `m` lần liên tiếp trên dữ liệu ban đầu có `m` phần tử. Hãy ước lượng số lần dịch tổng cộng và giải thích khi nào `deque` thích hợp hơn.
6. Tự viết hàm `insert_many(buffer, size, index, values)` để chèn `k` phần tử bằng **một lần dịch đoạn đuôi**, khi đã đủ capacity. Phân tích thời gian theo `n`, `i` và `k`.
7. Một tập phần tử không cần giữ thứ tự; ứng dụng biết chính xác vị trí cần xóa. Hãy viết thao tác xóa nhanh bằng cách thay bằng phần tử cuối. Bất biến nào được giữ và tính chất nào bị từ bỏ?
8. Một mảng sắp xếp có thể tìm vị trí chèn bằng `O(log n)`. Vì sao đây **không** phải thuật toán chèn `O(log n)` đối với mảng động thông thường?

### Gợi ý đáp án ngắn cho ba câu đầu

- **Câu 1:** `n - i = 6 - 2 = 4` phần tử; dịch lần lượt từ ô 5 → 6, 4 → 5, 3 → 4, 2 → 3, rồi ghi `99` vào ô 2.
- **Câu 2:** `size` giảm từ 5 còn 4; phải dịch `5 - 1 - 1 = 3` phần tử, kết quả là `[5, 15, 20, 25]`.
- **Câu 3:** Khi ghi từ trái sang phải, ô nguồn kế tiếp có thể đã bị thay bởi giá trị vừa sao chép, nên nhiều ô lặp cùng một giá trị và mất giá trị ban đầu.

## 13. Ghi nhớ

Chèn vào mảng động tại `index = i` phải **dịch `n - i` phần tử sang phải theo chiều từ cuối về đầu**. Xóa ở `i` mà vẫn giữ thứ tự phải **dịch `n - i - 1` phần tử sang trái theo chiều từ đầu về cuối**. Nếu đủ capacity, cả hai thao tác dùng `O(1)` bộ nhớ tạm và có thời gian xấu nhất `O(n)`. Capacity dự phòng và chiến lược mở rộng giúp thao tác **thêm cuối** đạt `O(1)` amortized, nhưng không loại bỏ chi phí dịch chuyển ở giữa. Hãy lựa chọn cấu trúc dựa trên **bất biến cần giữ**, tần suất thao tác và giới hạn thời gian/bộ nhớ của bài toán.
