# Phân biệt số phần tử đang dùng với dung lượng đã cấp phát

> **Chương:** Mảng động  
> **Học phần:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

Một mảng động (*dynamic array*) có thể đang chứa **3 phần tử** nhưng đã dành sẵn bộ nhớ cho **8 phần tử**. Hai con số này phản ánh hai khía cạnh khác nhau: dữ liệu mà người dùng thực sự có thể truy cập và lượng chỗ trống mà cấu trúc đã chuẩn bị cho các lần thêm tiếp theo. Nhầm lẫn chúng dễ dẫn đến truy cập vượt giới hạn, kết quả tính toán sai hoặc cấp phát bộ nhớ không cần thiết.

Bài học tập trung vào sự khác biệt giữa **`size` (số phần tử đang dùng)** và **`capacity` (dung lượng đã cấp phát)**, cách chúng thay đổi sau mỗi thao tác, những bất biến cần giữ, và ảnh hưởng tới thời gian, bộ nhớ. Đây cũng là cơ sở để dùng mảng động trong stack, queue, heap, bảng băm và danh sách kề của đồ thị khi học về cấu trúc dữ liệu.

## 1. Một mảng động có hai giới hạn

Xét một mảng động lưu dãy giá trị logic `[10, 20, 30]`. Cách biểu diễn thường có một bộ đệm và hai số:

- **`size`**: số phần tử đang thuộc dãy logic, bằng `3`.
- **`capacity`**: số slot bộ đệm có thể chứa trước khi cần cấp phát thêm, bằng `8`.
- **Số slot dự trữ còn trống**: `capacity - size = 8 - 3 = 5`.

```text
Chỉ số slot:     0     1     2     3     4     5     6     7
Bộ đệm:       [ 10 | 20 | 30 |  · |  · |  · |  · |  · ]
               └─ phần tử logic ─┘ └─ dung lượng dự trữ ───┘

size = 3
capacity = 8
Chỉ số được đọc/ghi theo hợp đồng mảng: 0, 1, 2
```

Ký hiệu `·` trong sơ đồ chỉ **slot chưa thuộc dãy logic**, không nhất thiết là một giá trị thật đang được lưu hoặc một đối tượng đã được khởi tạo. Ngay cả khi bộ đệm vật lý đã đủ chỗ, người dùng **không được** xem `A[3]` là một phần tử đã tồn tại.

Trong mô hình đánh số từ `0`, miền chỉ số logic là:

```text
I = {0, 1, ..., size - 1}
```

Nếu `size = 0`, miền này rỗng. Nếu `capacity = 8` nhưng `size = 0`, mảng **vẫn rỗng**; tám slot chỉ là khả năng chứa phần tử về sau.

### 1.1. Bất biến cốt lõi

Đối với mảng động thông thường, hai số phải thỏa:

```text
0 ≤ size ≤ capacity
capacity ≥ 0
```

Ngoài ra, bộ đệm phải có đủ không gian cho `capacity` slot; các vị trí `0..size-1` phải biểu diễn những phần tử logic hợp lệ theo kiểu dữ liệu và hợp đồng API.

Nếu `size > capacity`, số phần tử khai báo nhiều hơn số slot có sẵn: trạng thái biểu diễn **không hợp lệ**. Ngược lại, `size < capacity` là trạng thái bình thường của mảng động, không phải dữ liệu bị thiếu.

### 1.2. Độ dài không phải số byte đang chiếm

`size` và `capacity` thường tính bằng **số phần tử hoặc số slot**, không trực tiếp bằng byte. Giả sử mỗi slot có kích thước `w` byte, riêng vùng lưu slot có thể cần xấp xỉ:

```text
allocated_slot_bytes = capacity × w
logical_slot_bytes   = size × w
reserved_slot_bytes  = (capacity - size) × w
```

Đây là mô hình đơn giản. Bộ nhớ thực tế còn có metadata, căn chỉnh, overhead của bộ cấp phát; với mảng chứa **tham chiếu**, kích thước các đối tượng được tham chiếu còn là câu chuyện riêng. Một con số `capacity = 100` không có nghĩa quá trình đã cấp đúng `100 byte`.

## 2. Nhìn qua từng thao tác

Hãy theo dõi một mảng động bắt đầu với `size = 0`, `capacity = 4`; bộ đệm đã được chuẩn bị bốn slot:

| Thời điểm | Dãy phần tử logic | `size` | `capacity` | Slot trống |
|---|---|---:|---:|---:|
| Khởi tạo | `[]` | 0 | 4 | 4 |
| Thêm `A` | `[A]` | 1 | 4 | 3 |
| Thêm `B` | `[A, B]` | 2 | 4 | 2 |
| Thêm `C` | `[A, B, C]` | 3 | 4 | 1 |
| Thêm `D` | `[A, B, C, D]` | 4 | 4 | 0 |
| Thêm `E` và mở rộng lên 8 | `[A, B, C, D, E]` | 5 | 8 | 3 |
| Bỏ phần tử cuối | `[A, B, C, D]` | 4 | 8 | 4 |

Các giá trị `capacity` ở đây đến từ **một chính sách tăng dung lượng minh họa**: khi đầy, tăng gấp đôi. Mọi thư viện không bắt buộc tăng đúng gấp đôi; điều cần giữ là `capacity ≥ size` sau khi thao tác thành công.

Từ bảng trên có ba quy tắc dễ ghi nhớ:

1. **Thêm phần tử làm `size` tăng 1** nếu thao tác thành công; `capacity` có thể giữ nguyên nếu còn chỗ hoặc tăng khi phải mở rộng.
2. **Xóa phần tử làm `size` giảm 1**, nhưng `capacity` không bắt buộc giảm theo. Giữ lại bộ đệm giúp lần thêm sau tránh cấp phát.
3. **Dự trữ thêm bộ nhớ có thể làm `capacity` tăng mà `size` vẫn giữ nguyên**. Việc này không tự tạo thêm phần tử logic.

## 3. Ba thao tác thường bị nhầm: `append`, `reserve`, `resize`

Để tách ý nghĩa, ta xét các tên thao tác phổ biến, theo mô hình gần với `std::vector` trong C++. Những thư viện khác có thể dùng tên khác hoặc không hỗ trợ toàn bộ thao tác.

### 3.1. `append(x)` / `push_back(x)`: thêm một phần tử

Giả sử trước khi gọi có `size = n`, dãy logic `[a0, a1, ..., a(n-1)]`. Nếu thêm `x` thành công, kết quả phải là:

```text
size' = n + 1
A'    = [a0, a1, ..., a(n-1), x]
capacity' ≥ size'
```

Khi `n < capacity`, mảng thường chỉ ghi vào slot `n`, không cần cấp lại. Khi `n = capacity`, phải bảo đảm chỗ cho phần tử mới: cấp lại bộ đệm lớn hơn hoặc dùng cơ chế mở rộng phù hợp của hệ thống. Hợp đồng về **nội dung dãy** không phụ thuộc vào địa chỉ vật lý của bộ đệm.

### 3.2. `reserve(k)`: yêu cầu đủ chỗ, không thêm phần tử

Ý nghĩa của `reserve(k)` đối với `std::vector`: bảo đảm dung lượng sau thao tác thành công **ít nhất** bằng `k`, trong khi giữ nguyên `size` và thứ tự/giá trị các phần tử hiện có.

```text
Trước reserve(8):
size = 3, capacity = 3
[ A | B | C ]

Sau reserve(8):
size = 3, capacity ≥ 8
[ A | B | C | · | · | · | · | · | ... ]
```

`reserve(8)` **không có nghĩa** `size = 8`, và cũng không bảo đảm capacity bằng **đúng** `8`: thư viện có thể cấp nhiều hơn. Nếu `k ≤ capacity`, `std::vector::reserve(k)` không giảm dung lượng.

Việc dự trữ trước hữu ích khi biết gần đúng số lượng phần tử sẽ thêm, vì có thể giảm số lần cấp lại bộ đệm. Nhưng dự trữ quá lớn sẽ giữ nhiều bộ nhớ chưa sử dụng.

### 3.3. `resize(k)`: thay đổi số phần tử logic

`resize(k)` thay đổi **`size` thành `k`** theo hợp đồng container:

- Nếu `k < size`, các phần tử logic phía cuối bị loại bỏ.
- Nếu `k > size`, cấu trúc tạo thêm `k - size` phần tử theo quy tắc khởi tạo của kiểu dữ liệu/container; capacity phải đủ cho `k` phần tử.
- Nếu `k = size`, tập phần tử logic không đổi.

Với `std::vector<int>`, gọi `resize(5)` từ dãy `[10, 20]` tạo thêm ba giá trị `int` khởi tạo bằng `0`:

```text
Trước: size = 2, giá trị [10, 20]
Sau:   size = 5, giá trị [10, 20, 0, 0, 0]
```

Chính sự khác nhau giữa **dự trữ chỗ** và **tạo phần tử** là lý do `reserve` và `resize` không thể dùng thay nhau.

### 3.4. `pop_back`, `clear` và thu hồi dung lượng

Với `std::vector`:

- `pop_back()` bỏ một phần tử cuối khi mảng không rỗng; `size` giảm 1, còn `capacity` giữ nguyên.
- `clear()` loại bỏ tất cả phần tử logic, đưa `size` về 0; `capacity` vẫn giữ nguyên.
- `shrink_to_fit()` là **yêu cầu** giảm dung lượng đã dự trữ, có thể không được thực hiện. Không được dựa vào nó để bảo đảm một giá trị capacity cụ thể.

Trong cấu trúc mảng động khác, chính sách tự thu nhỏ sau xóa có thể khác. Nếu muốn phân tích chi phí, phải nêu rõ chính sách cấp phát/thu hồi đang giả định.

### 3.5. Bảng đối chiếu hợp đồng

| Thao tác | `size` sau thành công | `capacity` sau thành công | Nội dung logic |
|---|---|---|---|
| `append(x)` | Tăng 1 | Giữ nguyên nếu còn chỗ, nếu đầy cần tăng | Thêm `x` vào cuối. |
| `reserve(k)` | Giữ nguyên | Ít nhất `max(k, capacity_old)` theo `std::vector` | Không thêm/xóa phần tử. |
| `resize(k)` | Bằng `k` | Đủ chứa `k`; thường không giảm khi thu nhỏ | Thêm phần tử mới hoặc bỏ phần tử cuối. |
| `set(i, x)` | Giữ nguyên | Giữ nguyên | Chỉ đổi phần tử tại `i`. |
| `pop_back()` | Giảm 1 | Giữ nguyên theo `std::vector` | Bỏ phần tử cuối. |
| `clear()` | Về 0 | Giữ nguyên theo `std::vector` | Trở thành dãy rỗng. |

Các hợp đồng trên giả định thao tác hoàn tất bình thường. Ngoại lệ do cấp phát thất bại, giá trị đầu vào không hợp lệ hoặc lỗi khác phải được xử lý theo cam kết của API cụ thể.

## 4. Ví dụ C++: đọc đúng `size()` và `capacity()`

`std::vector` cho phép quan sát trực tiếp sự khác nhau giữa hai giá trị:

```cpp
#include <cassert>
#include <vector>

int main() {
    std::vector<int> numbers;
    assert(numbers.size() == 0);

    numbers.reserve(8);
    assert(numbers.size() == 0);       // chưa thêm phần tử nào
    assert(numbers.capacity() >= 8);   // đã dự trữ ít nhất 8 slot

    numbers.push_back(10);
    numbers.push_back(20);
    assert(numbers.size() == 2);
    assert(numbers[0] == 10);
    assert(numbers[1] == 20);

    // Sai: numbers[2] không hợp lệ vì size() vẫn là 2.
    // Dù capacity() >= 8, không được truy cập slot dự trữ bằng operator[].

    numbers.resize(4);
    assert(numbers.size() == 4);
    assert(numbers[2] == 0);
    assert(numbers[3] == 0);

    auto kept_capacity = numbers.capacity();
    numbers.clear();
    assert(numbers.size() == 0);
    assert(numbers.capacity() == kept_capacity);
}
```

Trong C++, dùng `numbers[2]` khi `size()==2` là truy cập ngoài phạm vi hợp lệ và dẫn tới **hành vi không xác định** (*undefined behavior*). Bộ nhớ đã được dự trữ không biến slot ở đó thành phần tử đã được xây dựng của `vector`. Nếu muốn API kiểm tra cận và ném `std::out_of_range`, có thể sử dụng `numbers.at(i)` thay vì `operator[]`.

Với `std::vector`, `capacity()` mô tả dung lượng vùng lưu dành cho các phần tử, còn `size()` đếm các đối tượng đang thuộc vector. Chi tiết này đặc biệt quan trọng đối với những kiểu đối tượng có constructor/destructor: `reserve` không xây dựng thêm `k - size` đối tượng, còn `resize` khi tăng size sẽ tạo các phần tử mới theo quy tắc của container.

## 5. Ví dụ Python: tự mô phỏng một mảng động

Python `list` tự quản lý bộ đệm, nhưng **không có API công khai `capacity()`** như `std::vector`. Hàm `len(a)` trả về số phần tử logic, còn việc cấp phát dư bao nhiêu là chi tiết cài đặt. Để nhìn rõ hai con số và các bước thay đổi, ta xây dựng một mô hình nhỏ có trường `_size` và mảng slot nội bộ:

```python
class DynamicIntArray:
    def __init__(self, initial_capacity: int = 0) -> None:
        if initial_capacity < 0:
            raise ValueError("capacity must be non-negative")
        self._slots: list[int | None] = [None] * initial_capacity
        self._size = 0

    @property
    def size(self) -> int:
        return self._size

    @property
    def capacity(self) -> int:
        return len(self._slots)

    def reserve(self, minimum_capacity: int) -> None:
        if minimum_capacity < 0:
            raise ValueError("capacity must be non-negative")
        if minimum_capacity > self.capacity:
            self._slots.extend(
                [None] * (minimum_capacity - self.capacity)
            )

    def append(self, value: int) -> None:
        if self._size == self.capacity:
            self.reserve(max(1, self.capacity * 2))
        self._slots[self._size] = value
        self._size += 1

    def get(self, index: int) -> int:
        if not 0 <= index < self._size:
            raise IndexError("index outside logical size")
        result = self._slots[index]
        assert result is not None  # bất biến: các slot logic chứa int
        return result

    def pop(self) -> int:
        if self._size == 0:
            raise IndexError("array is empty")
        self._size -= 1
        result = self._slots[self._size]
        self._slots[self._size] = None
        assert result is not None
        return result


a = DynamicIntArray(2)
assert (a.size, a.capacity) == (0, 2)

a.append(10)
a.append(20)
assert (a.size, a.capacity) == (2, 2)

a.reserve(8)
assert (a.size, a.capacity) == (2, 8)

a.append(30)
assert (a.size, a.capacity) == (3, 8)
assert [a.get(i) for i in range(a.size)] == [10, 20, 30]

assert a.pop() == 30
assert (a.size, a.capacity) == (2, 8)
```

Trong ví dụ này, `_slots` là một **Python list gồm cả các giá trị `None` đại diện cho slot trống**, nên `len(_slots)` đóng vai trò capacity của **mô hình tự cài đặt**. Điều này không có nghĩa `list` thông thường của Python bộc lộ capacity theo cách ấy. Hơn nữa, `_slots` chứa các **tham chiếu Python**, không phải bộ đệm số nguyên thô.

Đường thực thi minh họa:

```text
Tạo a với capacity 2:
size = 0, capacity = 2  → [ ·  | ·  ]

append(10), append(20):
size = 2, capacity = 2  → [ 10 | 20 ]

reserve(8):
size = 2, capacity = 8  → [ 10 | 20 | · | · | · | · | · | · ]

append(30):
size = 3, capacity = 8  → [ 10 | 20 | 30 | · | · | · | · | · ]

pop():
size = 2, capacity = 8  → [ 10 | 20 | · | · | · | · | · | · ]
```

**Tại sao phải đặt `_slots[self._size] = None` sau `pop`?** Trong mô hình Python, slot chứa tham chiếu đến đối tượng. Xóa tham chiếu ở phần không còn thuộc dãy logic giúp đối tượng không bị giữ lại chỉ vì vẫn nằm trong bộ đệm dự trữ. Đồng thời `_size` mới quyết định chỉ số nào được truy cập; giá trị `None` chỉ là cách biểu diễn slot trống trong ví dụ.

## 6. Khi nào `capacity` thực sự tăng?

Một mảng động có thể phát triển theo nhiều chính sách. Tại thời điểm thêm phần tử khi `size == capacity`, cần có **ít nhất một slot mới** trước khi hoàn thành. Một chính sách điển hình là:

```text
if size == capacity:
    new_capacity = max(1, 2 * capacity)
    allocate a new buffer of new_capacity slots
    copy/move existing size elements into new buffer
    replace old buffer

store new element at index size
size += 1
```

Với quy tắc minh họa này, một chuỗi các lần thêm bắt đầu từ mảng rỗng có thể làm capacity đi qua các mức:

```text
0 → 1 → 2 → 4 → 8 → 16 → 32 → ...
```

Trong những lần `size < capacity`, `append` không cần thay đổi capacity. **Chỉ khi đã đầy** mới có thể phát sinh việc cấp lại bộ đệm. Bởi vậy capacity tăng theo từng đợt, còn size tăng một đơn vị sau mỗi lần append thành công.

### 6.1. Vì sao không mở rộng thêm đúng một slot mỗi lần?

Giả sử bắt đầu từ mảng rỗng và luôn tăng capacity từ `k` lên `k+1` khi đầy. Để thêm `n` phần tử, các lần mở rộng có thể phải sao chép lần lượt `0, 1, 2, ..., n-1` phần tử:

```text
Tổng số phần tử được sao chép ≈ 0 + 1 + ... + (n - 1)
                                  = n(n - 1)/2
                                  = Θ(n²)
```

Nếu tăng theo cấp số nhân, chẳng hạn nhân đôi, tổng số phần tử được sao chép qua các lần mở rộng trước khi đạt `n` phần tử bị chặn bởi tổng hình học:

```text
1 + 2 + 4 + 8 + ... < 2n
```

Nên tổng công cho `n` lần thêm (không tính xử lý đặc biệt của giá trị) là `O(n)`, dẫn tới **chi phí khấu hao `O(1)` cho một lần append**. Tuy vậy, một lần append đúng lúc đầy vẫn có thể tốn **`O(n)`** vì phải sao chép/chuyển các phần tử cũ.

Đây là lý do capacity dư không hoàn toàn là lãng phí: nó thường được đánh đổi để giảm số lần mở rộng.

### 6.2. Thời gian và bộ nhớ cần tính riêng

| Hành động | Thời gian theo số phần tử `n` | Ảnh hưởng bộ nhớ |
|---|---|---|
| Đọc `size` hoặc `capacity` đã lưu | `O(1)` | `O(1)` |
| Đọc/ghi phần tử tại chỉ số `i < size` | `O(1)` | `O(1)` phụ trợ |
| Thêm cuối khi còn chỗ | `O(1)` | Không cần cấp lại bộ đệm |
| Thêm cuối khi đầy | `O(n)` tại lần cấp lại | Phải tạo vùng mới đủ lớn; đỉnh bộ nhớ tạm thời có thể cao hơn |
| `reserve(k)` khi `k > capacity` | `O(n)` nếu cần chuyển `n` phần tử cũ | Tăng dung lượng lưu |
| Xóa cuối không thu nhỏ bộ đệm | `O(1)` | `capacity` vẫn giữ nguyên |
| Duyệt đủ `size` phần tử | `O(n)` | `O(1)` nếu không tạo thêm dãy |

Bộ nhớ bộ đệm tỉ lệ với **`capacity`**, thường được mô tả là `O(capacity)` slot. Khi thuật toán sử dụng chính sách mở rộng theo cấp số nhân và không dự trữ quá mức, capacity thường cùng bậc với size tại các thời điểm có phần tử, nên có thể mô tả bộ nhớ là `O(n)` theo số phần tử. Nhưng nếu gọi `reserve(1_000_000)` cho mảng chỉ có 3 phần tử thì lượng bộ nhớ dự trữ **không còn phản ánh chỉ riêng `n=3`**; cần ghi rõ tham số capacity trong phân tích.

## 7. Các tình huống biên và lỗi thiết kế thường gặp

### 7.1. Mảng rỗng vẫn có thể đã cấp bộ đệm

```text
Trường hợp A: size = 0, capacity = 0
Trường hợp B: size = 0, capacity = 16
```

Cả hai đều biểu diễn **dãy rỗng**. Trường hợp B khác ở chỗ có thể thêm tới 16 phần tử mà chưa cần mở rộng bộ đệm. Do đó điều kiện “mảng rỗng” phải dựa vào **`size == 0`**, không phải `capacity == 0`.

### 7.2. Có chỗ trống vật lý không có nghĩa có phần tử logic

Nếu `size=3`, `capacity=10`, các chỉ số `3..9` thuộc **vùng dự trữ**, nhưng không thuộc miền hợp lệ của thao tác đọc/ghi phần tử. Muốn ghi phần tử mới tại cuối, phải thông qua thao tác tăng size và bảo toàn bất biến, chẳng hạn `append` hoặc `resize`.

Đây là nguyên nhân phổ biến của lỗi:

```cpp
std::vector<int> v;
v.reserve(10);
// v[0] = 42;    // SAI: size() vẫn bằng 0, truy cập ngoài phạm vi
v.push_back(42); // ĐÚNG: size() trở thành 1
```

### 7.3. Sau khi bộ đệm được cấp lại, vị trí vật lý có thể thay đổi

Khi `std::vector` cấp lại dung lượng, các con trỏ, tham chiếu hoặc iterator tới phần tử trong vùng bộ đệm cũ **có thể trở nên không hợp lệ** theo quy tắc của container. Nếu `reserve(k)` dẫn tới cấp lại, các iterator và tham chiếu tới phần tử đều bị vô hiệu hóa. Vì vậy:

- Giá trị logic và thứ tự có thể vẫn giữ nguyên sau `reserve`.
- Nhưng **địa chỉ vật lý** của các phần tử có thể thay đổi.
- Không nên tiếp tục dùng con trỏ hoặc iterator cũ khi quy tắc vô hiệu hóa của API cho biết chúng đã hết hiệu lực.

Một ví dụ dễ nhớ: số phần tử `size` không đổi sau `reserve`, nhưng điều đó **không chứng minh** các con trỏ tới phần tử vẫn hợp lệ.

### 7.4. Xóa phần tử không nhất thiết trả bộ nhớ cho hệ thống ngay

Nếu xóa nhiều phần tử rồi `size` giảm mạnh trong khi `capacity` vẫn lớn, chương trình có thể giữ bộ đệm để tái sử dụng. Đây là lựa chọn hữu ích khi số phần tử liên tục tăng rồi giảm; ngược lại có thể không phù hợp khi dữ liệu vĩnh viễn ít đi và bộ nhớ đang bị giới hạn.

Việc thu nhỏ có thể đòi cấp lại và chuyển phần tử, nên không nên thu nhỏ bộ đệm sau **mỗi** lần xóa: trong một số cách cài đặt, việc liên tục tăng–giảm gần ngưỡng có thể gây cấp phát lặp lại (*thrashing*). Các cấu trúc có hỗ trợ tự thu nhỏ thường cần chính sách ngưỡng riêng.

### 7.5. Phân biệt giới hạn số phần tử với khả năng cấp phát thành công

`capacity` mô tả chỗ đã cấp **hiện tại**. Nó không bảo đảm bộ nhớ hệ thống sẽ luôn đủ cho lần mở rộng sau, cũng không nhất thiết bằng kích thước lớn nhất container có thể hỗ trợ. Ví dụ, `std::vector::max_size()` là một giới hạn liên quan tới số phần tử có thể biểu diễn/cấp phát về mặt API, khác với capacity hiện tại. Vẫn có thể gặp lỗi cấp phát khi yêu cầu dung lượng lớn.

## 8. Ứng dụng trong các cấu trúc dữ liệu khác

| Cấu trúc / bài toán | `size` có ý nghĩa gì? | `capacity` giúp gì? |
|---|---|---|
| **Stack dùng mảng động** | Số phần tử đang ở stack; đỉnh tại `size-1` khi không rỗng | Cho nhiều lần `push` mà không phải cấp lại. |
| **Queue dạng mảng vòng** | Số phần tử đang xếp hàng | Số slot trong vòng; thêm khi `size < capacity`, tính slot theo modulo. |
| **Binary heap bằng mảng** | Số nút thực sự thuộc heap | Chỗ cho nút mới; các công thức cha/con chỉ áp dụng cho chỉ số nhỏ hơn `size`. |
| **Bảng băm địa chỉ mở** | Số mục đang hoạt động (có thể còn phải theo dõi slot đã xóa) | Số slot/bucket hiện có, ảnh hưởng hệ số tải và chính sách rehash. |
| **Danh sách kề của đồ thị** | Số láng giềng hiện có của một đỉnh | Số slot trong mảng chứa láng giềng đã cấp sẵn. |
| **Dữ liệu log / chuỗi mẫu** | Số bản ghi đã thu thập | Giảm số lần cấp lại khi có nhiều bản ghi mới. |

**Lưu ý về bảng băm:** `size` và `capacity` có thể có định nghĩa riêng ở từng thư viện, đặc biệt khi bucket, slot đã xóa hoặc hệ số tải tham gia vào quyết định mở rộng. Bảng trên chỉ nói đến ý tưởng chung “số mục logic so với nguồn lực lưu trữ được cấp”, không khẳng định mọi API bảng băm dùng đúng các tên đó.

Với cây và danh sách liên kết dựa trên nút, số nút logic cũng có thể được lưu thành `size`, nhưng thường không có **một bộ đệm liên tiếp** với capacity chung như mảng động. Đây là một khác biệt về biểu diễn cần cân nhắc khi lựa chọn cấu trúc theo bài toán.

## 9. Quy trình suy luận khi đọc hoặc tự cài đặt mảng động

Trước mỗi thay đổi, hãy xác định:

1. **Miền phần tử hợp lệ:** `0 ≤ index < size`. Một slot được cấp nhưng chưa thuộc miền này không được xem là phần tử.
2. **Bất biến bộ đệm:** `0 ≤ size ≤ capacity`; các phần tử trong miền logic đã được khởi tạo hợp lệ.
3. **Hợp đồng thao tác:** thao tác sẽ đổi `size`, `capacity`, hay cả hai? Những phần tử cũ nào phải giữ nguyên?
4. **Điểm phát sinh cấp phát:** nếu `size == capacity` trước `append`, cách nào bảo đảm có chỗ để thêm?
5. **Chi phí:** thao tác chỉ ghi một slot hay cần cấp lại/sao chép nhiều phần tử? Có tăng đỉnh bộ nhớ tạm thời không?
6. **Quy tắc lỗi và tham chiếu:** nếu cấp phát thất bại, mảng phải xử lý ra sao theo API? Con trỏ/iterator cũ còn hợp lệ không?

Ví dụ, khi hệ thống biết sẽ thu thập khoảng `50_000` bản ghi, có thể chủ động `reserve(50_000)` trước khi thêm để giảm cấp phát trong quá trình thu thập. Nhưng `reserve` không thay đổi số bản ghi, vì vậy vòng lặp đọc dữ liệu vẫn phải chạy tới `size`, không chạy tới `capacity`.

## 10. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “`size = 3, capacity = 8` nghĩa là có 8 phần tử, 5 phần tử còn rỗng.” | Chỉ có **3 phần tử logic**; 5 slot còn lại là dung lượng dự trữ. |
| “Mảng rỗng thì `capacity` phải bằng 0.” | Mảng rỗng khi `size = 0`, capacity có thể lớn hơn 0. |
| “Gọi `reserve(100)` sẽ tạo 100 phần tử.” | Nó dành chỗ cho ít nhất 100 phần tử ở `std::vector`; `size` không đổi. |
| “Gọi `resize(100)` chỉ đặt trước bộ nhớ.” | Nó đổi số phần tử logic thành 100 và có thể xây dựng thêm phần tử mới. |
| “Có slot được cấp thì có thể đọc bằng chỉ số.” | Chỉ các chỉ số `0..size-1` mới hợp lệ theo hợp đồng. |
| “`pop_back` luôn trả bộ nhớ cho hệ thống.” | Với `std::vector`, capacity được giữ nguyên sau `pop_back`. |
| “`capacity` là số byte đã cấp.” | Thông thường là **số slot phần tử**; số byte còn phụ thuộc kích thước slot và overhead. |
| “`append` luôn mất `O(1)`.” | `O(1)` **khấu hao** với chính sách tăng theo cấp số nhân; riêng lần cấp lại có thể `O(n)`. |
| “`size` không đổi thì địa chỉ phần tử không đổi.” | `reserve` có thể cấp lại và làm mất hiệu lực tham chiếu/iterator cũ. |
| “Python `list` có `capacity()` giống `std::vector`.” | Python `list` chỉ cung cấp `len` cho số phần tử; capacity không phải API công khai. |

## 11. Câu hỏi tự luyện

**Bài 1 — Đọc trạng thái.** Mảng động có `size = 5`, `capacity = 12`. Có bao nhiêu phần tử logic, bao nhiêu slot dự trữ? Chỉ số hợp lệ nếu đánh số từ 0 là gì?

*Gợi ý:* Có 5 phần tử và 7 slot còn trống; chỉ số hợp lệ là `0..4`, không phải `0..11`.

**Bài 2 — Các bước thay đổi.** Bắt đầu với `size=2`, `capacity=4`, dãy `[A,B]`. Gọi `append(C)`, `append(D)`, `append(E)` theo chính sách nhân đôi khi đầy. Nêu `size`/`capacity` sau mỗi lời gọi.

*Gợi ý:* `(3,4)` → `(4,4)` → `(5,8)`; chỉ lần cuối cần mở rộng.

**Bài 3 — `reserve` hay `resize`?** Trong C++ có `std::vector<int> v = {1,2}`. So sánh `v.reserve(5)` với `v.resize(5)` về `size`, `capacity` và phần tử ở chỉ số `4`.

*Gợi ý:* `reserve` giữ `size=2`, nên `v[4]` không hợp lệ; `resize` đặt `size=5`, tạo các `int` mới với giá trị `0` và bảo đảm capacity đủ lớn.

**Bài 4 — Bất biến.** Một hàm tự cài đặt tăng `size` từ `capacity` lên `capacity+1` trước khi bảo đảm có bộ đệm đủ lớn. Tại thời điểm đó nó vi phạm điều kiện nào? Cần sửa thứ tự thao tác ra sao?

*Gợi ý:* Vi phạm `size ≤ capacity`; cần bảo đảm `capacity ≥ size+1` và chuẩn bị thành công slot mới trước khi hoàn tất cập nhật `size`.

**Bài 5 — Tính chi phí.** Vì sao tăng capacity thêm đúng một slot khi đầy có thể gây tổng `Θ(n²)` công sao chép sau `n` lần thêm, trong khi nhân đôi có tổng `O(n)`?

*Gợi ý:* Cộng các số phần tử sao chép theo cấp số cộng `0+1+...+(n-1)` so với cấp số nhân `1+2+4+...`.

**Bài 6 — Bộ nhớ.** Một mảng có `size=10`, `capacity=1000`, mỗi slot tham chiếu giả định chiếm 8 byte. Ước tính bộ nhớ **riêng các slot tham chiếu**; vì sao không được kết luận đây là toàn bộ bộ nhớ ứng dụng dùng?

*Gợi ý:* `1000×8=8000` byte cho vùng slot theo giả định; còn metadata, allocator, các đối tượng được tham chiếu và phần bộ nhớ khác.

**Bài 7 — Chọn cấu trúc.** Bạn viết một heap nhị phân bằng mảng động, có `size=6` và `capacity=16`. Công thức hai nút con của chỉ số `i=3` cho ra `7` và `8`. Có được xem chúng là nút của heap không?

*Gợi ý:* Không. Chỉ số nút heap phải nhỏ hơn `size=6`; capacity chỉ cho biết bộ đệm còn chỗ, không tạo ra nút logic.

---

**Điểm cần nắm:** `size` cho biết **bao nhiêu phần tử thực sự thuộc mảng**, còn `capacity` cho biết **bộ đệm đã chuẩn bị chỗ cho tối đa bao nhiêu phần tử trước lần mở rộng tiếp theo**. Luôn duy trì `0 ≤ size ≤ capacity`, kiểm tra chỉ số bằng `size`, phân biệt `reserve` với `resize`, và tính chi phí cấp phát theo `capacity` khi phân tích hiệu năng, bộ nhớ.
