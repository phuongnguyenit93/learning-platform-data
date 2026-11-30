# Lỗi vượt biên, lệch một đơn vị và nhầm độ dài với chỉ số cuối

> **Học phần:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Phạm vi:** Xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị. Học bất biến, thao tác và độ phức tạp về thời gian, bộ nhớ để lựa chọn cấu trúc phù hợp với từng bài toán.  
> **Chương:** Mảng

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện **lỗi truy cập vượt biên (out-of-bounds)**, **lỗi lệch một đơn vị (off-by-one)** và lỗi đồng nhất **độ dài n** với **chỉ số cuối n − 1**.
2. Suy luận điều kiện hợp lệ cho đọc/ghi phần tử và cho khoảng chỉ số **[left, right)**.
3. Sửa vòng lặp, thao tác với phần tử cuối, phân đoạn và tìm kiếm để không bỏ sót hoặc truy cập ngoài mảng.
4. Phân biệt cách Python, C++ xử lý chỉ số sai, đặc biệt với **chỉ số âm**, **slicing**, **std::vector::operator[]** và **std::vector::at**.
5. Dùng bất biến và bộ trường hợp biên để kiểm tra tính đúng, đồng thời hiểu chi phí thời gian, bộ nhớ của việc duyệt và kiểm tra ranh giới.

## 1. Một phép truy cập sai có thể xuất hiện ngay trong vòng lặp đơn giản

Giả sử có các điểm số được lưu theo thứ tự:

~~~text
Mảng scores:    [ 72 | 85 | 90 | 66 ]
Chỉ số:            0    1    2    3
Ranh giới:       0    1    2    3    4

Độ dài n = 4
Chỉ số cuối = 3 = n - 1
Ranh giới sau phần tử cuối = 4 = n
~~~

Một lỗi thường gặp:

~~~python
scores = [72, 85, 90, 66]
n = len(scores)

# Sai: range(n + 1) cho các chỉ số 0, 1, 2, 3, 4.
for i in range(n + 1):
    print(scores[i])  # i == 4 sẽ gây IndexError
~~~

Người viết muốn xử lý **n phần tử** nên vô tình cho vòng lặp chạy tới **chỉ số n**. Nhưng với mảng đánh chỉ số từ 0, phần tử hợp lệ chỉ có ở **0, 1, ..., n − 1**. Bản sửa:

~~~python
for i in range(n):
    print(scores[i])
~~~

Lỗi này rất phổ biến vì có hai đại lượng liên quan nhưng không giống nhau: **số phần tử** và **chỉ số của phần tử cuối**.

## 2. Ba khái niệm phải phân biệt

### 2.1. Độ dài n là số phần tử

Với mảng đánh chỉ số từ 0:

| Số phần tử n | Chỉ số phần tử hợp lệ | Chỉ số cuối | Ranh giới ngay sau cuối |
| ---: | --- | --- | ---: |
| 0 | Không có | Không tồn tại | 0 |
| 1 | 0 | 0 | 1 |
| 2 | 0, 1 | 1 | 2 |
| 4 | 0, 1, 2, 3 | 3 | 4 |
| n > 0 | 0 đến n − 1 | n − 1 | n |

**Điều kiện đọc/ghi phần tử:** 

~~~text
0 <= i < n
~~~

**Điều kiện tồn tại phần tử cuối:** 

~~~text
n > 0
Chỉ khi đó mới được đọc a[n - 1].
~~~

Với mảng rỗng, n = 0 và biểu thức **n − 1 = −1** không tạo ra một “phần tử cuối” hợp lệ theo quy tắc chỉ số không âm. Ở Python, **a[-1]** trên list rỗng cũng gây **IndexError**.

### 2.2. Ranh giới n không phải là phần tử a[n]

Có **n phần tử** nhưng có **n + 1 ranh giới** từ 0 đến n. Ranh giới n dùng hợp lệ trong các trường hợp như:

- Mô tả đoạn chứa toàn bộ mảng **[0, n)**.
- Chèn một phần tử vào cuối mảng động tại **vị trí chèn n**.
- Làm điểm kết thúc của vùng tìm kiếm hoặc là giá trị “không tìm thấy” nếu hợp đồng hàm quy định như vậy.
- Làm chỉ số của phần tử **prefix[n]** trong một **mảng tổng tiền tố riêng biệt dài n + 1**.

Không được từ đó suy ra rằng **a[n]** tồn tại trong mảng gốc. Mỗi biểu thức truy cập phải được kiểm tra theo **độ dài của đúng mảng mà nó truy cập**.

### 2.3. Size khác capacity

Trong mảng động, **size** là số phần tử đã tồn tại; **capacity** là dung lượng lưu trữ mà cấu trúc có thể dành sẵn trước khi phải mở rộng.

~~~text
size = 3; capacity = 6

Phần tử logic:      [A] [B] [C]
Vùng dự trữ:                    [?] [?] [?]
Chỉ số logic:       0   1   2
Ranh giới cuối:                 3
~~~

Vùng dự trữ không tự tạo phần tử ở chỉ số 3, 4, 5. Trong **std::vector** của C++, nếu **v.size() == 3** nhưng **v.capacity() == 6**, việc đọc **v[3]** vẫn ngoài miền phần tử hợp lệ.

## 3. Lỗi vượt biên (out-of-bounds) là gì?

**Truy cập vượt biên** xảy ra khi cố đọc/ghi phần tử ở vị trí ngoài tập chỉ số hợp lệ của cấu trúc. Các nguyên nhân thường gặp:

- Dùng **i = n** để đọc phần tử cuối.
- Dùng **i = −1** trong ngôn ngữ không hỗ trợ chỉ số âm, hoặc vô tình dùng chỉ số âm trong thuật toán quy định chỉ số không âm.
- Tính sai **left**, **right**, **mid**, **offset + count** hoặc chỉ số sau khi thêm/xóa phần tử.
- Dùng giá trị trả về **n** của thuật toán tìm kiếm như thể nó luôn là chỉ số phần tử.
- Dùng **capacity** thay cho **size** để xác định miền phần tử hiện có.

### Hậu quả phụ thuộc ngôn ngữ và API

| Ngữ cảnh | Điều thường xảy ra khi đọc ngoài phạm vi | Điều cần lưu ý |
| --- | --- | --- |
| **Python list[i]** | Phát sinh **IndexError** nếu chỉ số không thuộc khoảng được Python chấp nhận | Chỉ số âm hợp lệ trong một phạm vi riêng, ví dụ −1 trỏ đến phần tử cuối nếu list không rỗng |
| **Python list[left:right]** | Nhiều đầu mút ngoài giới hạn được **chặn/chuẩn hóa**, cho ra kết quả có thể ngắn hơn dự kiến | Slicing có thể **che giấu lỗi tính ranh giới** |
| **C++ std::vector::at(i)** | Phát sinh ngoại lệ **std::out_of_range** khi i không hợp lệ | Có kiểm tra giới hạn tại lúc truy cập |
| **C++ std::vector::operator[](i)** | Không tự bảo đảm kiểm tra giới hạn; nếu i không hợp lệ, chương trình có **hành vi không xác định** | Không thể dựa vào việc “chạy thử thấy vẫn ổn” để khẳng định đúng |

Với một số ngôn ngữ hoặc cách cài đặt cấp thấp, truy cập vượt biên có thể làm hỏng bộ nhớ, trả giá trị sai hoặc gây crash. Trong C++, **undefined behavior** còn có nghĩa là trình biên dịch không phải bảo đảm một kết quả cụ thể nào cho đoạn chương trình không hợp lệ.

## 4. Lỗi lệch một đơn vị (off-by-one) khác gì vượt biên?

**Lệch một đơn vị** là lỗi đặt giới hạn **thừa hoặc thiếu đúng một vị trí**. Nó có thể gây truy cập vượt biên, nhưng **không phải lúc nào cũng vượt biên**.

Ví dụ cần tính tổng cả bốn phần tử:

~~~python
a = [10, 20, 30, 40]
n = len(a)

total = 0
for i in range(n - 1):  # Sai logic: chỉ duyệt 0, 1, 2
    total += a[i]

print(total)            # 60, trong khi đúng phải là 100
~~~

Ở đây không có IndexError; chương trình chỉ **bỏ sót phần tử cuối**. Đây là lỗi off-by-one **âm thầm** và đôi khi nguy hiểm hơn lỗi gây crash vì kết quả trông vẫn hợp lý.

Bản đúng:

~~~python
total = 0
for i in range(n):
    total += a[i]

assert total == 100
~~~

| Biểu hiện | Nguyên nhân điển hình | Kết quả |
| --- | --- | --- |
| Duyệt **0..n** thay vì **0..n−1** | Dùng điều kiện i ≤ n | Chạm **a[n]**, có thể vượt biên |
| Duyệt **0..n−2** thay vì **0..n−1** | Dùng i < n−1 | Bỏ sót phần tử cuối |
| Lấy **[left, right)** nhưng lại đọc a[right] | Nhầm right là phần tử cuối | Lấy thêm một phần tử, hoặc vượt biên nếu right = n |
| Chọn **[left, right]** nhưng đếm right−left | Quên cộng một cho đoạn đóng | Đếm thiếu một phần tử |
| Cắt **a[0:k+1]** khi chỉ cần k phần tử đầu | Nhầm số lượng k với chỉ số cuối k | Lấy thừa một phần tử |

**Câu hỏi cốt lõi:** “Giới hạn này là chỉ số phần tử cuối đã lấy, hay là ranh giới đầu tiên **không** được lấy?”

## 5. Khoảng nửa kín [left, right) giúp giảm lỗi

Đối với mảng dài n, ta dùng quy ước:

~~~text
0 <= left <= right <= n
Các chỉ số được chọn: left, left+1, ..., right-1
Số phần tử được chọn: right - left
~~~

Ví dụ:

~~~text
a = [ 4, 8, 12, 16, 20 ]
      0  1   2   3   4     <- chỉ số phần tử

[1, 4)  => chỉ số 1, 2, 3 => [8, 12, 16]
[0, 5)  => toàn bộ mảng   => [4, 8, 12, 16, 20]
[3, 3)  => đoạn rỗng     => []
[5, 5)  => đoạn rỗng tại ranh giới cuối
~~~

**right có thể bằng n**, vì nó là **ranh giới**, còn nếu muốn đọc phần tử a[i] thì vẫn phải có **i < n**.

### Chuyển từ đoạn đóng sang nửa kín

Một đặc tả nói “lấy các phần tử từ chỉ số l **đến hết chỉ số r**” nghĩa là đoạn đóng **[l, r]**, với **0 ≤ l ≤ r < n**. Để biểu diễn bằng đoạn nửa kín, chuyển thành **[l, r + 1)**.

Ví dụ, các phần tử từ chỉ số 2 đến hết chỉ số 4 là:

~~~python
a = [10, 20, 30, 40, 50, 60]
l, r_inclusive = 2, 4
segment = a[l:r_inclusive + 1]
assert segment == [30, 40, 50]
~~~

Ngược lại, nếu đầu vào đã là **right_exclusive = 5**, **không cộng thêm 1** lần nữa.

### Chia hai đoạn không bỏ sót, không trùng

Với **0 ≤ k ≤ n**, hai đoạn **[0, k)** và **[k, n)** ghép thành **[0, n)**:

~~~python
a = [10, 20, 30, 40, 50]
k = 2
first = a[:k]        # [10, 20]
second = a[k:]       # [30, 40, 50]
assert first + second == a
~~~

Nếu vô tình dùng **a[:k + 1]** và **a[k:]**, phần tử ở chỉ số k sẽ bị lặp. Nếu dùng **a[:k]** và **a[k + 1:]**, phần tử ấy sẽ bị bỏ sót.

## 6. Ba mẫu vòng lặp thường gây sai

### Mẫu 1 — Duyệt từ đầu đến cuối

~~~python
def print_all(a):
    for i in range(len(a)):  # 0 <= i < n
        print(a[i])
~~~

Với mảng rỗng, **range(0)** không tạo chỉ số nào, vì thế không phát sinh truy cập sai. Với mảng một phần tử, vòng lặp chạy đúng một lần tại i = 0.

### Mẫu 2 — Duyệt từ cuối về đầu

~~~python
def print_reverse(a):
    n = len(a)
    for i in range(n - 1, -1, -1):
        print(a[i])
~~~

Với n = 0, **range(-1, -1, -1)** là rỗng. Với n = 3, dãy chỉ số là **2, 1, 0**.

**Cảnh báo riêng cho C++:** Nếu dùng kiểu không dấu **std::size_t**, vòng lặp kiểu **i >= 0** luôn đúng vì i không bao giờ âm. Một cách tránh underflow dễ đọc là duyệt **i** từ n về 1 rồi truy cập **a[i − 1]**:

~~~cpp
#include <cstddef>
#include <vector>

void visit_reverse(const std::vector<int>& a) {
    for (std::size_t i = a.size(); i > 0; --i) {
        int value = a[i - 1];
        // Xử lý value ở đây.
        (void)value;
    }
}
~~~

Vòng lặp này không truy cập khi mảng rỗng và không phụ thuộc việc biểu diễn **−1** bằng kiểu số nguyên không dấu.

### Mẫu 3 — Duyệt một đoạn con

~~~python
def sum_range(a, left, right):
    n = len(a)
    if not (0 <= left <= right <= n):
        raise ValueError("invalid [left, right) for this array")

    total = 0
    for i in range(left, right):
        total += a[i]
    return total


assert sum_range([2, 4, 6, 8], 1, 3) == 10
assert sum_range([2, 4, 6, 8], 4, 4) == 0
~~~

Điều kiện **i < right**, kết hợp **right ≤ n**, bảo đảm **i < n**. Nếu đổi thành **i ≤ right** sẽ thêm một chỉ số không thuộc đoạn. Đặc biệt, khi **right = n**, truy cập ấy sẽ vượt biên.

## 7. Trường hợp đặc biệt: mảng rỗng, một phần tử và chỉ số âm

### Mảng rỗng

~~~python
empty = []
assert len(empty) == 0

# empty[0]        # IndexError
# empty[-1]       # IndexError
assert empty[0:0] == []
~~~

Đọc phần tử cuối chỉ hợp lệ nếu có ít nhất một phần tử:

~~~python
def last_value(a):
    if not a:
        raise ValueError("array must not be empty")
    return a[len(a) - 1]
~~~

Không nên cho rằng **n − 1** luôn là chỉ số hợp lệ; điều đó chỉ đúng khi **n > 0**.

### Mảng một phần tử

~~~python
a = ["only"]
n = len(a)              # 1
assert a[0] == "only"
assert a[n - 1] == "only"
# a[1]                  # IndexError
~~~

Trường hợp n = 1 thường phơi bày lỗi “bỏ phần tử cuối” vì vòng lặp sai **range(n − 1)** không chạy lần nào.

### Chỉ số âm trong Python

Python hỗ trợ đánh chỉ số từ cuối:

~~~python
a = ["A", "B", "C"]
assert a[-1] == "C"
assert a[-3] == "A"
# a[-4]                 # IndexError
~~~

Trong Python, miền chỉ số truy cập bằng số nguyên còn bao gồm **−n ≤ i < 0**, nhưng khi thiết kế thuật toán dựa trên **chỉ số không âm**, nên kiểm tra **0 ≤ i < n**. Nếu một phép tính bị lỗi tạo **i = −1**, Python có thể âm thầm trả về phần tử cuối thay vì báo lỗi.

~~~python
def get_at_nonnegative_index(a, i):
    if not (0 <= i < len(a)):
        raise IndexError("nonnegative index out of range")
    return a[i]
~~~

Điều kiện này hữu ích khi giao diện của thuật toán **không cho phép chỉ số âm**, dù ngôn ngữ có hỗ trợ.

## 8. Python slicing có thể che giấu lỗi vượt ranh giới

**a[left:right]** của Python dùng đầu phải không bao gồm, nhưng nhiều đầu mút ngoài phạm vi được tự điều chỉnh theo quy tắc slicing:

~~~python
a = [10, 20, 30]

assert a[0:3] == [10, 20, 30]
assert a[0:100] == [10, 20, 30]  # Không báo lỗi
assert a[100:100] == []          # Không báo lỗi
# a[100]                         # IndexError nếu truy cập phần tử
~~~

Ví dụ muốn lấy **10 phần tử** từ một danh sách chỉ có 3 phần tử. Nếu viết **a[0:10]**, kết quả là 3 phần tử, không có ngoại lệ. Điều này **đúng theo API của Python**, nhưng có thể **sai theo yêu cầu nghiệp vụ** nếu hệ thống bắt buộc phải lấy đủ 10 phần tử.

Một hàm cắt đoạn có kiểm tra hợp đồng rõ ràng:

~~~python
def strict_slice(a, left, right):
    n = len(a)
    if not (0 <= left <= right <= n):
        raise ValueError("segment boundaries must satisfy 0 <= left <= right <= n")
    return a[left:right]


assert strict_slice([10, 20, 30], 1, 3) == [20, 30]
# strict_slice([10, 20, 30], 0, 10)  # ValueError
~~~

Đối với **list**, slicing tạo **một list mới**, tốn thời gian và bộ nhớ tỷ lệ với số phần tử sao chép vào list mới, thường là **O(k)** với k là độ dài đoạn. Việc kiểm tra chỉ số bằng các phép so sánh là **O(1)**; nó không làm thay đổi bậc chi phí tạo lát cắt.

## 9. C++: kiểm tra chỉ số và rủi ro với số nguyên không dấu

Trong C++, cần đặc biệt cẩn trọng vì **std::vector::operator[]** không cung cấp bảo đảm kiểm tra biên:

~~~cpp
#include <stdexcept>
#include <vector>

int safe_last(const std::vector<int>& a) {
    if (a.empty()) {
        throw std::invalid_argument("array is empty");
    }
    return a.at(a.size() - 1);
}

int main() {
    std::vector<int> a{10, 20, 30};
    int x = safe_last(a);  // 30
    (void)x;

    // a.at(a.size());    // Ném std::out_of_range.
    // a[a.size()];       // Truy cập ngoài biên: undefined behavior.
}
~~~

**a.at(i)** kiểm tra chỉ số khi truy cập. **a[i]** có thể nhanh và phổ biến trong vòng lặp mà lập luận chỉ số đã rõ, nhưng người viết phải bảo đảm **i < a.size()**.

### Bẫy underflow với a.size() − 1

**a.size()** có kiểu không dấu. Nếu a rỗng thì **a.size() − 1** không trở thành số nguyên âm theo cách toán học; phép trừ không dấu sẽ cho giá trị lớn do quy tắc số học modulo của kiểu. Truy cập bằng kết quả đó là sai.

Mẫu đúng luôn kiểm tra **empty()** trước khi lấy phần tử cuối hoặc chỉ số cuối:

~~~cpp
if (!a.empty()) {
    auto last_index = a.size() - 1;
    int last = a.at(last_index);
    (void)last;
}
~~~

Với mảng động, việc **reserve(capacity)** chỉ đặt trước khả năng cấp phát; cần **resize(size)** hoặc **push_back/emplace_back** để tạo phần tử trước khi truy cập chúng theo chỉ số hợp lệ.

## 10. Tìm kiếm có thể trả n: phải coi đó là ranh giới

Một số hàm tìm kiếm trả **n** khi không thấy phần tử. Đây là quy ước tiện lợi vì n nằm ngay sau vị trí cuối, nhưng **không phải chỉ số phần tử hợp lệ**.

~~~python
def find_index(a, target):
    for i in range(len(a)):
        if a[i] == target:
            return i
    return len(a)  # sentinel: không tìm thấy


a = [7, 9, 11]
found = find_index(a, 9)
assert found == 1
assert a[found] == 9

missing = find_index(a, 20)
assert missing == len(a)
# a[missing]  # Sai: IndexError
~~~

Mã gọi phải kiểm tra trước khi truy cập:

~~~python
position = find_index(a, 20)
if position < len(a):
    print("Tìm thấy:", a[position])
else:
    print("Không tìm thấy")
~~~

Trong C++, **std::lower_bound** trả về một **iterator**; nếu bằng **end()** thì đó là ranh giới sau phần tử cuối, **không được dereference**. Khi chuyển iterator thành chỉ số, quy ước tương tự là kết quả có thể bằng n.

### Ví dụ lower bound với khoảng [lo, hi)

Trên mảng đã sắp xếp không giảm, tìm vị trí đầu tiên có giá trị **≥ target**:

~~~python
def lower_bound(a, target):
    lo, hi = 0, len(a)
    while lo < hi:
        mid = lo + (hi - lo) // 2
        if a[mid] < target:
            lo = mid + 1
        else:
            hi = mid
    return lo


a = [2, 4, 4, 7, 9]
assert lower_bound(a, 4) == 1
assert lower_bound(a, 8) == 4
assert lower_bound(a, 10) == len(a)
assert lower_bound([], 10) == 0
~~~

Khi vòng lặp đang chạy, **0 ≤ lo ≤ mid < hi ≤ n**, vì điều kiện **lo < hi**. Do đó **a[mid]** hợp lệ. Khi kết thúc, kết quả có thể là **n**, và mã gọi cần kiểm tra trước khi đọc **a[result]**.

## 11. Bất biến là công cụ kiểm soát lỗi

Không chỉ đọc mã và “nhìn xem có vẻ đúng”, ta có thể **phát biểu điều luôn đúng** trước mỗi lần truy cập.

Ví dụ tính tổng đoạn nửa kín:

~~~python
def checked_sum(a, left, right):
    n = len(a)
    if not (0 <= left <= right <= n):
        raise ValueError("invalid interval")

    result = 0
    i = left
    while i < right:
        # Lúc đọc a[i]: 0 <= left <= i < right <= n
        result += a[i]
        i += 1
    return result
~~~

Ta có thể chứng minh:

1. **Khởi tạo:** i = left. Với đầu vào hợp lệ, **0 ≤ left ≤ i ≤ right ≤ n**.
2. **Duy trì:** Khi vào thân vòng lặp có **i < right**, suy ra **0 ≤ i < n**, nên được đọc a[i]; sau khi tăng i, ta có **i ≤ right**.
3. **Kết thúc:** Khi **i = right**, không đọc thêm phần tử nào; đã xử lý đúng các chỉ số thuộc **[left, right)**.

Bất biến này chứng minh cả hai điều: **không vượt biên** và **không bỏ sót/lặp phần tử** nếu mỗi bước tăng i đúng một đơn vị.

### Kỹ thuật rà soát từng phép truy cập

Với biểu thức **a[index]**, hãy truy ngược:

- **n** là độ dài của **đúng mảng a** tại thời điểm truy cập chứ?
- Trước phép truy cập có chứng minh được **0 ≤ index < n** không?
- Có trường hợp **n = 0** không?
- **index** là chỉ số phần tử, hay ranh giới sau cuối?
- Vòng lặp có thay đổi độ dài mảng khiến n hoặc index cũ không còn chính xác không?
- Ngôn ngữ có quy tắc khác nhau về chỉ số âm, slicing hoặc kiểm tra giới hạn không?

## 12. Bộ trường hợp biên để phát hiện lỗi sớm

Một tập bài kiểm tra có ích cần bao gồm cả các trường hợp **không có phần tử** và **đúng một phần tử**, bên cạnh mảng thông thường:

| Tình huống | Dữ liệu gợi ý | Lỗi dễ phát hiện |
| --- | --- | --- |
| Mảng rỗng | **[]** | Đọc a[0], a[n−1], vòng lặp ngược với kiểu không dấu |
| Một phần tử | **[42]** | Bỏ sót phần tử duy nhất do i < n−1 |
| Hai phần tử | **[4, 8]** | Sai ranh giới giữa các đoạn |
| Đoạn rỗng | **[2, 2)** trong mảng đủ dài | Vẫn chạy vòng lặp một lần |
| Lấy cả mảng | **[0, n)** | Nhầm a[n] là phần tử cuối |
| Đoạn kết thúc ở n | **[n−1, n)** khi n > 0 | Bỏ sót phần tử cuối |
| Mục tiêu tìm kiếm vắng mặt | **target** không có trong mảng | Dùng sentinel n làm chỉ số |
| Chèn/xóa làm thay đổi n | Thêm/xóa ngay trước khi duyệt | Giữ lại chỉ số hoặc độ dài cũ |

Ví dụ kiểm tra một hàm tính tổng đoạn:

~~~python
assert checked_sum([], 0, 0) == 0
assert checked_sum([42], 0, 1) == 42
assert checked_sum([42], 1, 1) == 0
assert checked_sum([4, 8], 0, 2) == 12
assert checked_sum([4, 8], 1, 2) == 8

try:
    checked_sum([4, 8], 0, 3)
except ValueError:
    pass  # Từ chối right > n như đặc tả.
else:
    raise AssertionError("Expected invalid interval to be rejected")
~~~

Các trường hợp trên giúp phát hiện lỗi off-by-one cơ bản. Trong phần mềm thực tế, bài kiểm tra nên tiếp tục bao gồm quy mô lớn, nhiều chuỗi cập nhật và các bất biến phù hợp với cấu trúc dữ liệu cụ thể.

## 13. Quy trình sửa một lỗi vượt biên hoặc lệch một đơn vị

**Bước 1 — Viết lại yêu cầu bằng lời.** Ví dụ “duyệt mọi phần tử đúng một lần” hay “lấy từ phần tử thứ 3 đến hết phần tử thứ 5”. Hãy xác định lời mô tả đang đếm **thứ tự từ 1** hay dùng **chỉ số từ 0**.

**Bước 2 — Ghi n và liệt kê chỉ số thực sự tồn tại.** Với n = 4: các phần tử là 0, 1, 2, 3. Chỉ số 4 là ranh giới.

**Bước 3 — Chọn một quy ước đoạn.** Ưu tiên **[left, right)**, trong đó right không được lấy. Nếu đầu vào là đoạn đóng [l, r], chuyển thành [l, r + 1) đúng một lần.

**Bước 4 — Phát biểu bất biến.** Ví dụ trước khi đọc a[i], cần có **0 ≤ i < n**. Với đoạn con, đầu vào phải thỏa **0 ≤ left ≤ right ≤ n**.

**Bước 5 — Kiểm tra trường hợp biên.** n = 0, n = 1, left = right, right = n, kết quả tìm kiếm = n và chỉ số âm theo quy ước ngôn ngữ.

**Bước 6 — Xác minh cả kết quả lẫn lỗi.** Một đoạn mã không gây crash chưa chắc đã duyệt đủ phần tử; cần so sánh giá trị mong đợi. Nếu API cần từ chối đầu vào sai, kiểm tra rằng nó **thực sự báo lỗi** thay vì âm thầm cắt ngắn.

### Ví dụ thực tế: lấy chính xác k mẫu từ vị trí start

Giả sử dữ liệu là các mẫu đo theo thời gian và người dùng cần **đúng k mẫu** bắt đầu tại chỉ số start. Hợp đồng yêu cầu **start, k không âm** và **start + k ≤ n**.

~~~python
def take_exact_samples(samples, start, count):
    n = len(samples)
    if not (0 <= start <= n and 0 <= count <= n - start):
        raise ValueError("requested samples exceed valid interval")

    end_exclusive = start + count
    return samples[start:end_exclusive]


data = [3.5, 3.6, 3.7, 3.8, 3.9]
assert take_exact_samples(data, 1, 3) == [3.6, 3.7, 3.8]
assert take_exact_samples(data, 5, 0) == []

# take_exact_samples(data, 3, 3)  # ValueError, vì 3 + 3 > 5
~~~

Điều kiện **count ≤ n − start** diễn đạt đúng giới hạn, tránh dựa vào việc slicing của Python tự chặn. Thời gian sao chép kết quả là **O(count)** và bộ nhớ danh sách kết quả là **O(count)**; kiểm tra đầu vào chỉ cần **O(1)** thao tác số học và so sánh.

## 14. Tự kiểm tra

**Câu 1.** Mảng a có n = 6 phần tử, đánh chỉ số từ 0. Chỉ số cuối là bao nhiêu? a[6] có hợp lệ không?

**Câu 2.** Vòng **for i in range(n + 1)** truy cập a[i] gây lỗi gì khi i đạt n? Sửa thế nào?

**Câu 3.** Vòng **for i in range(n − 1)** có luôn vượt biên không? Nó sai thế nào nếu mục tiêu là duyệt toàn bộ?

**Câu 4.** Với a = [10, 20, 30, 40, 50], muốn lấy đúng ba phần tử có chỉ số 1, 2, 3 thì dùng lát cắt nào?

**Câu 5.** Hai đoạn **[0, 3)** và **[3, 5)** có chồng lặp hoặc bỏ sót chỉ số nào của mảng dài 5 không?

**Câu 6.** Một std::vector có **size = 3** và **capacity = 10**. Có thể đọc v[7] không? Vì sao?

**Câu 7.** Vì sao **a[0:100]** của Python có thể không báo lỗi khi a chỉ có ba phần tử? Khi nào điều này nguy hiểm?

**Câu 8.** Hàm **find_index** trả n khi không tìm thấy. Điều kiện gì phải kiểm tra trước khi dùng kết quả p để đọc a[p]?

**Câu 9.** Với mảng rỗng, tại sao viết **a[n − 1]** là sai? Trong C++ với size_t, có thêm rủi ro gì?

**Câu 10.** Hãy phát biểu một bất biến bảo đảm vòng lặp duyệt **[left, right)** không đọc vượt biên.

<details>
<summary>Gợi ý đáp án</summary>

1. Chỉ số cuối là **5**; **a[6]** không hợp lệ vì 6 là ranh giới ngay sau phần tử cuối.
2. Đó là **out-of-bounds** do lỗi **off-by-one**; dùng **range(n)** nếu duyệt tất cả chỉ số.
3. Không nhất thiết vượt biên, nhưng bỏ sót **phần tử cuối** khi n > 0; với n = 1, không đọc phần tử duy nhất.
4. **a[1:4]**, tương ứng **[1, 4)** và chứa 3 phần tử.
5. Không. Hai đoạn ghép thành **[0, 5)**, mỗi chỉ số 0..4 xuất hiện đúng một lần.
6. Không. Phần tử hợp lệ chỉ ở chỉ số **0, 1, 2**; capacity là vùng dự trữ, không phải số phần tử hiện có.
7. Python slicing tự điều chỉnh đầu mút; nếu hợp đồng yêu cầu đủ số phần tử mà không kiểm tra, chương trình có thể trả dữ liệu thiếu mà không báo lỗi.
8. Kiểm tra **0 ≤ p < n** (hoặc **p != n** nếu hợp đồng bảo đảm chỉ trả 0..n).
9. Không tồn tại chỉ số cuối khi n = 0. Với **size_t** không dấu, **n − 1** bị underflow thành giá trị lớn, không phải −1.
10. Trước mỗi lần đọc, bảo đảm **0 ≤ left ≤ i < right ≤ n**; suy ra **0 ≤ i < n**.

</details>

## Ghi nhớ

Với mảng có **n** phần tử đánh chỉ số từ 0, phần tử hợp lệ thỏa **0 ≤ i < n**. Khi **n > 0**, chỉ số cuối mới bằng **n − 1**; **n** chỉ là ranh giới sau phần tử cuối, không phải vị trí có thể đọc bằng a[n].

**Off-by-one** có thể gây vượt biên hoặc âm thầm bỏ/thêm một phần tử. Để tránh lỗi, hãy phân biệt **độ dài, chỉ số, ranh giới**, dùng nhất quán **[left, right)**, kiểm tra trường hợp rỗng và phát biểu bất biến trước mọi truy cập. Việc hiểu đúng ranh giới giúp bảo đảm tính đúng và an toàn cho các thuật toán mảng, đồng thời là nền tảng khi phân tích thao tác và độ phức tạp của các cấu trúc dữ liệu khác.
