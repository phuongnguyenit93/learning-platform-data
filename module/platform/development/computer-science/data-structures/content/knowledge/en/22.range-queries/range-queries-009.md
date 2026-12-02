# Truy vấn đoạn, tìm theo tổng tích lũy và điều kiện cần

> **Học phần:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Phạm vi:** Xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị. Học bất biến, thao tác và độ phức tạp về thời gian, bộ nhớ để lựa chọn cấu trúc phù hợp với từng bài toán.  
> **Chương:** Truy vấn đoạn

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Biểu diễn tổng tích lũy bằng mảng tổng tiền tố (prefix sum).
2. Tính tổng trên một đoạn bằng hiệu của hai tổng tiền tố.
3. Phân biệt chỉ số phần tử với chỉ số ranh giới của đoạn nửa mở.
4. Tìm vị trí đầu tiên mà tổng tích lũy đạt hoặc vượt một ngưỡng bằng binary search khi điều kiện đơn điệu được thỏa mãn.
5. Nêu các điều kiện cần để truy vấn có lời giải và để binary search là hợp lệ.
6. Giải thích vì sao số âm có thể phá tính đơn điệu của tổng tiền tố.
7. Dùng hash map để đếm đoạn con có tổng bằng K trong trường hợp tổng có thể âm.
8. Chọn prefix sum, Fenwick tree hoặc segment tree theo kiểu truy vấn và cập nhật.

## 1. Bài toán truy vấn đoạn

Cho mảng số:

~~~text
A = [3, 1, 4, 2, 5]
~~~

Một truy vấn đoạn có thể hỏi:

- Tổng các phần tử từ vị trí l đến r.
- Tổng tích lũy đã đạt ngưỡng X ở vị trí nào?
- Có đoạn con nào có tổng bằng K không?
- Có bao nhiêu đoạn con có tổng bằng K?

Nếu mỗi truy vấn tổng phải cộng lại từng phần tử, một truy vấn có thể tốn O(n). Với q truy vấn trên mảng tĩnh, cách làm trực tiếp có thể tốn O(qn).

Ta có thể tiền xử lý **tổng tiền tố** để trả lời tổng đoạn trong O(1). Khi các phần tử không âm, tổng tiền tố còn có tính đơn điệu, cho phép tìm vị trí đạt ngưỡng bằng binary search.

Điều cần nhớ: mỗi kỹ thuật có điều kiện áp dụng riêng. Prefix sum vẫn tính tổng đúng khi có số âm, nhưng binary search trên tổng tiền tố chỉ hợp lệ khi dãy tổng tiền tố có thứ tự đơn điệu.

## 2. Quy ước chỉ số: dùng đoạn nửa mở [l, r)

Trong bài này, đoạn [l, r) bao gồm các phần tử:

~~~text
A[l], A[l+1], ..., A[r-1]
~~~

Đầu trái l được lấy, đầu phải r không được lấy.

Với mảng có n phần tử:

- Chỉ số phần tử hợp lệ: 0 đến n-1.
- Chỉ số ranh giới hợp lệ: 0 đến n.
- Đoạn toàn mảng là [0, n).
- Đoạn rỗng tại vị trí k là [k, k).

Ví dụ:

~~~text
A = [3, 1, 4, 2, 5]
     0  1  2  3  4

[1, 4) = [1, 4, 2]
~~~

Độ dài đoạn [l, r) là r-l. Quy ước này giúp công thức tổng đoạn ngắn gọn và xử lý tự nhiên đoạn rỗng.

## 3. Tổng tiền tố (prefix sum)

Định nghĩa mảng P có n+1 phần tử:

~~~text
P[0] = 0
P[k+1] = P[k] + A[k], với 0 <= k < n
~~~

Nói cách khác:

~~~text
P[k] = A[0] + A[1] + ... + A[k-1]
~~~

P[k] là tổng của k phần tử đầu tiên. P[0] là tổng của đoạn rỗng, bằng 0.

Với:

~~~text
A = [3, 1, 4, 2, 5]
~~~

Ta có:

~~~text
index: 0  1  2  3  4  5
P:     0  3  4  8 10 15
~~~

### 3.1. Vì sao mảng P có n+1 phần tử?

Mảng A có n phần tử nhưng có n+1 ranh giới:

~~~text
| A[0] | A[1] | A[2] | ... | A[n-1] |
0      1      2      3          n
~~~

P[k] lưu tổng trước ranh giới k. Nhờ vậy, tổng đoạn [l, r) là hiệu P[r] và P[l], kể cả khi l = 0.

### 3.2. Tạo prefix sum

~~~python
def build_prefix_sum(values):
    prefix = [0] * (len(values) + 1)

    for i, value in enumerate(values):
        prefix[i + 1] = prefix[i] + value

    return prefix


values = [3, 1, 4, 2, 5]
prefix = build_prefix_sum(values)
assert prefix == [0, 3, 4, 8, 10, 15]
~~~

Thời gian tiền xử lý O(n), bộ nhớ O(n).

## 4. Truy vấn tổng đoạn bằng hai prefix sum

Tổng đoạn [l, r) là:

~~~text
sum(A[l:r]) = P[r] - P[l]
~~~

Lý do: P[r] chứa tổng A[0] đến A[r-1], còn P[l] chứa phần A[0] đến A[l-1]. Lấy hiệu sẽ loại bỏ phần chung trước l, chỉ còn A[l] đến A[r-1].

Ví dụ:

~~~text
A      = [3, 1, 4, 2, 5]
P      = [0, 3, 4, 8, 10, 15]

sum([1, 4)) = P[4] - P[1]
            = 10 - 3
            = 7
~~~

### 4.1. Cài đặt

~~~python
def range_sum(prefix, left, right):
    n = len(prefix) - 1
    if not (0 <= left <= right <= n):
        raise IndexError("invalid half-open range")

    return prefix[right] - prefix[left]


assert range_sum(prefix, 1, 4) == 7
assert range_sum(prefix, 0, 5) == 15
assert range_sum(prefix, 2, 2) == 0
~~~

Mỗi truy vấn cần hai lần đọc mảng và một phép trừ: O(1).

### 4.2. Nếu đề bài dùng đoạn đóng [l, r]

Một số đề bài đánh số đoạn gồm cả hai đầu mút. Khi đó:

~~~text
sum(A[l:r+1]) = P[r+1] - P[l]
~~~

Không được lấy P[r] vì phần tử A[r] sẽ bị bỏ sót. Khi chuyển từ đoạn đóng sang đoạn nửa mở, thay [l, r] bằng [l, r+1).

### 4.3. Tổng đoạn có thể âm

Prefix sum không yêu cầu các phần tử không âm. Ví dụ:

~~~text
A = [4, -7, 3, 2]
P = [0, 4, -3, 0, 2]
~~~

Công thức P[r]-P[l] vẫn đúng. Tính đúng của prefix sum đến từ phép cộng và phép trừ, không phụ thuộc dấu của phần tử.

## 5. Điều kiện hợp lệ của một truy vấn đoạn

Trước khi tính, cần xác định đoạn có nằm trong miền chỉ số không:

~~~text
0 <= l <= r <= n
~~~

Đây là điều kiện cần cho đoạn nửa mở hợp lệ trong mảng độ dài n.

Các trường hợp:

| Điều kiện | Ý nghĩa |
| --- | --- |
| l < 0 | Đầu trái nằm ngoài mảng |
| r > n | Đầu phải vượt ranh giới cuối |
| l > r | Đoạn có thứ tự ranh giới không hợp lệ |
| l = r | Đoạn rỗng, tổng bằng 0 |
| l = 0, r = n | Toàn bộ mảng |

Trong API thực tế, nên chọn rõ cách xử lý chỉ số sai: phát sinh lỗi, trả kết quả báo lỗi hoặc kiểm tra từ caller. Không nên âm thầm kẹp chỉ số vào miền hợp lệ vì điều đó có thể che giấu bug.

## 6. Tổng tích lũy và tính đơn điệu

Ta muốn tìm ranh giới nhỏ nhất k sao cho:

~~~text
P[k] >= X
~~~

Đây là bài toán tìm **vị trí đầu tiên tổng tích lũy đạt ngưỡng X**.

Nếu mọi phần tử A[i] đều không âm:

~~~text
A[i] >= 0
~~~

thì:

~~~text
P[i+1] = P[i] + A[i] >= P[i]
~~~

Do đó P là dãy **không giảm** (monotone non-decreasing).

Ví dụ:

~~~text
A = [2, 0, 3, 1]
P = [0, 2, 2, 5, 6]
~~~

Các giá trị có thể bằng nhau khi A[i] = 0, nhưng không giảm. Ta có thể dùng lower_bound để tìm vị trí đầu tiên P[k] >= X.

### 6.1. Phân biệt không giảm và tăng nghiêm ngặt

- Nếu A[i] >= 0, P không giảm.
- Nếu A[i] > 0 với mọi i, P tăng nghiêm ngặt.

Binary search lower_bound chỉ cần tính không giảm; không cần mọi giá trị phải khác nhau.

### 6.2. Vì sao số âm phá điều kiện?

Nếu A[i] có thể âm, P có thể giảm:

~~~text
A = [5, -8, 6]
P = [0, 5, -3, 3]
~~~

Với X = 4, điều kiện P[k] >= 4 đúng ở k = 1 rồi sai ở k = 2. Giá trị tổng tiền tố có thể quay xuống dưới ngưỡng sau khi đã vượt.

Một phản ví dụ rõ hơn:

~~~text
A = [5, -2, 4]
P = [0, 5, 3, 7]
X = 4
~~~

Mẫu đúng/sai của điều kiện P[k] >= 4 là:

~~~text
k:        0  1  2  3
P[k]:     0  5  3  7
đạt X?:   F  T  F  T
~~~

Điều kiện không còn có dạng một đoạn False rồi một đoạn True. Binary search không thể dựa vào một predicate không đơn điệu như vậy.

## 7. Tìm vị trí đầu tiên tổng tích lũy đạt ngưỡng

Với P không giảm, ta dùng binary search tìm lower_bound:

~~~python
def first_prefix_at_least(prefix, target):
    """Trả k nhỏ nhất sao cho prefix[k] >= target; None nếu không có.

    Tiền điều kiện: prefix không giảm (ví dụ mọi phần tử gốc không âm).
    """
    n = len(prefix) - 1
    if target <= prefix[0]:
        return 0
    if target > prefix[n]:
        return None

    left, right = 0, n + 1
    while left < right:
        mid = (left + right) // 2
        if prefix[mid] >= target:
            right = mid
        else:
            left = mid + 1

    return left
~~~

Ví dụ:

~~~python
values = [2, 0, 3, 1]
prefix = build_prefix_sum(values)

assert prefix == [0, 2, 2, 5, 6]
assert first_prefix_at_least(prefix, 1) == 1
assert first_prefix_at_least(prefix, 2) == 1
assert first_prefix_at_least(prefix, 3) == 3
assert first_prefix_at_least(prefix, 6) == 4
assert first_prefix_at_least(prefix, 7) is None
assert first_prefix_equal(prefix, 2) == 1
assert first_prefix_equal(prefix, 4) is None
~~~

Chú ý: hàm trả về **chỉ số ranh giới k**, không phải chỉ số phần tử. Nếu muốn tìm phần tử đầu tiên khiến tổng tích lũy đạt ngưỡng, vị trí phần tử là k-1 (khi k > 0).

### 7.1. Bất biến của binary search

Trong vòng lặp, ta duy trì:

- Mọi vị trí nhỏ hơn left đều có P[k] < target.
- Mọi vị trí từ right trở đi đều có P[k] >= target.

Mỗi lần:

- Nếu P[mid] >= target, đáp án không nằm bên phải mid; thu hẹp right = mid.
- Nếu P[mid] < target, mid không thể là đáp án; chuyển left = mid + 1.

Khi left = right, đó là vị trí đầu tiên thỏa điều kiện.

### 7.2. Điều kiện cần để có kết quả

Với P[0] = 0 và A[i] >= 0:

- Nếu target <= 0, ranh giới nhỏ nhất thỏa là 0.
- Nếu target > P[n], không có ranh giới nào thỏa.
- Nếu 0 < target <= P[n], chắc chắn tồn tại một ranh giới k trong [1, n] có P[k] >= target vì P không giảm và P[n] đạt ngưỡng.

Đây là các điều kiện cần/đủ cho câu hỏi “đạt ít nhất target” trong mô hình này.

Nếu câu hỏi là “tổng tích lũy bằng chính xác target”, điều kiện 0 <= target <= P[n] chỉ là điều kiện cần, chưa đủ. Ví dụ P = [0, 2, 2, 5], target = 4 nằm trong [0, 5] nhưng không xuất hiện trong P.

### 7.3. Tìm tổng tích lũy bằng chính xác X

Ta tìm lower_bound rồi kiểm tra lại:

~~~python
def first_prefix_equal(prefix, target):
    index = first_prefix_at_least(prefix, target)
    if index is None:
        return None
    if prefix[index] != target:
        return None
    return index
~~~

Với dãy không giảm, nếu target tồn tại thì lower_bound trả vị trí xuất hiện đầu tiên. Nếu có nhiều số 0, tổng tiền tố có thể lặp lại; lower_bound vẫn chọn lần xuất hiện đầu tiên.

## 8. Từ ranh giới tiền tố sang chỉ số phần tử

Giả sử A là mảng tần suất không âm:

~~~text
A = [2, 0, 3, 1]
P = [0, 2, 2, 5, 6]
~~~

Ta muốn tìm phần tử đầu tiên mà khi cộng từ trái sang phải, tổng đạt ít nhất 4.

Lower_bound trả k = 3 vì P[3] = 5 là giá trị đầu tiên đạt ngưỡng 4. Phần tử vừa được cộng là:

~~~text
index = k - 1 = 2
A[index] = 3
~~~

Nếu dùng chỉ số 1-based, vị trí phần tử là k.

### 8.1. Mảng tần suất và chọn phần tử theo thứ tự

Một ứng dụng là chọn phần tử thứ X trong một tập giá trị rời rạc đã nén tọa độ. Mỗi A[i] là số lượng phần tử có giá trị ở tọa độ i. Prefix sum cho biết số lượng phần tử trong các tọa độ đầu.

Nếu X nằm trong [1, tổng số lượng], vị trí đầu tiên P[k] >= X xác định tọa độ chứa phần tử thứ X.

Điều kiện cần:

~~~text
1 <= X <= P[n]
~~~

Nếu tổng số lượng bằng 0, không có phần tử nào để chọn.

## 9. Hai con trỏ cho tổng đoạn khi phần tử không âm

Ngoài binary search trên prefix sum, tính không âm còn cho phép dùng **two pointers / sliding window** để tìm đoạn con có tổng đạt ngưỡng hoặc bằng K trong một số bài toán.

Vì khi mở rộng đầu phải, tổng không giảm; khi tăng đầu trái, tổng không tăng. Tính đơn điệu này giúp mỗi con trỏ chỉ đi qua mảng tối đa một lần.

Ví dụ tìm một đoạn không rỗng có tổng bằng K:

~~~python
def find_subarray_sum_nonnegative(values, target):
    left = 0
    current = 0

    for right, value in enumerate(values):
        current += value

        while left <= right and current > target:
            current -= values[left]
            left += 1

        if current == target and left <= right:
            return (left, right + 1)

    return None
~~~

Độ phức tạp O(n) thời gian, O(1) bộ nhớ phụ. Hàm trả đoạn nửa mở [left, right+1).

**Điều kiện quan trọng:** mọi phần tử phải không âm. Nếu có số âm, tăng right có thể làm tổng giảm và tăng left có thể làm tổng tăng; quy tắc co cửa sổ không còn đúng.

Với target = 0 và cho phép phần tử bằng 0, hàm trên tìm đoạn không rỗng đầu tiên có tổng 0. Nếu bài toán cho phép đoạn rỗng, cần định nghĩa riêng vì đoạn rỗng luôn có tổng 0.

## 10. Đếm đoạn con có tổng bằng K khi có số âm

Nếu mảng có số âm, prefix sum vẫn dùng được, nhưng không còn đơn điệu. Ta không thể dùng lower_bound hoặc sliding window chỉ dựa vào tính không âm.

Ta có:

~~~text
sum(A[i:j]) = P[j] - P[i]
~~~

Muốn tổng đoạn bằng K:

~~~text
P[j] - P[i] = K
P[i] = P[j] - K
~~~

Khi duyệt ranh giới j từ trái sang phải, ta cần đếm xem trước đó đã có bao nhiêu prefix sum bằng P[j]-K.

### 10.1. Cài đặt bằng hash map

~~~python
from collections import defaultdict


def count_subarrays_sum_k(values, target):
    frequency = defaultdict(int)
    frequency[0] = 1

    prefix = 0
    answer = 0

    for value in values:
        prefix += value
        answer += frequency[prefix - target]
        frequency[prefix] += 1

    return answer
~~~

Ví dụ:

~~~python
assert count_subarrays_sum_k([1, -1, 1], 1) == 3
assert count_subarrays_sum_k([1, 2, 3], 3) == 2
assert count_subarrays_sum_k([1, -1, 0], 0) == 3
~~~

Thời gian O(n) trung bình, bộ nhớ O(n). Hash map lưu số lần xuất hiện của từng tổng tiền tố đã gặp.

### 10.2. Vì sao phải khởi tạo frequency[0] = 1?

Nếu một đoạn bắt đầu từ index 0 có tổng bằng K, ta cần tính prefix trước đoạn đó là P[0] = 0. Khởi tạo frequency[0] = 1 giúp đếm các đoạn đầu mảng mà không cần xử lý trường hợp riêng.

### 10.3. Phân biệt hai bài toán

| Bài toán | Điều kiện | Kỹ thuật |
| --- | --- | --- |
| Tìm ranh giới đầu tiên P[k] >= X | A[i] >= 0 để P không giảm | Binary search lower_bound |
| Tìm đoạn con tổng K | Không cần điều kiện dấu | Prefix sum + hash map |
| Tìm đoạn con tổng K bằng sliding window | A[i] >= 0 | Two pointers |
| Tổng đoạn [l, r) bất kỳ | Không cần điều kiện dấu | P[r] - P[l] |

## 11. Prefix sum khi dữ liệu thay đổi

Mảng prefix sum rất phù hợp khi dữ liệu gần như tĩnh:

- Xây dựng O(n).
- Mỗi truy vấn tổng O(1).

Nhưng nếu thay A[i] thành giá trị mới, nhiều prefix ở phía sau sẽ thay đổi:

~~~text
P[k] thay đổi với mọi k > i
~~~

Do đó cập nhật một phần tử có thể tốn O(n) nếu sửa toàn bộ prefix array.

### 11.1. Fenwick tree (Binary Indexed Tree)

Fenwick tree hỗ trợ:

- Cập nhật một phần tử: O(log n).
- Tính tổng prefix: O(log n).
- Tính tổng đoạn bằng hiệu hai prefix: O(log n).

Đây là lựa chọn tốt khi có nhiều point update và prefix/range sum query.

### 11.2. Segment tree

Segment tree lưu thông tin tổng cho các đoạn con:

- Cập nhật một phần tử: O(log n).
- Truy vấn tổng đoạn: O(log n).
- Có thể mở rộng cho min, max, gcd hoặc các phép gộp kết hợp được.

### 11.3. Bảng chọn cấu trúc

| Tình huống | Cấu trúc nên cân nhắc |
| --- | --- |
| Mảng tĩnh, rất nhiều truy vấn tổng đoạn | Prefix sum |
| Có point update và prefix/range sum | Fenwick tree |
| Có point update và nhiều loại range aggregate | Segment tree |
| Tìm ngưỡng trên tổng tiền tố, mảng không âm và tĩnh | Prefix sum + binary search |
| Tìm ngưỡng sau các cập nhật thường xuyên | Fenwick tree có tìm kth/lower_bound hoặc segment tree |
| Đếm đoạn con tổng K khi có số âm | Prefix sum + hash map |

## 12. Tìm theo tổng tích lũy trên Fenwick tree

Khi mảng lưu tần suất không âm và có cập nhật, ta vẫn muốn tìm vị trí chứa phần tử thứ X mà không dựng lại prefix array.

Fenwick tree có thể tìm index nhỏ nhất sao cho prefix sum >= X bằng cách đi theo các bit của chỉ số, thường gọi là **binary lifting trên Fenwick tree**.

Điều kiện cần:

- Các tần suất không âm để prefix sum không giảm.
- X phải thỏa 1 <= X <= tổng toàn bộ.
- Fenwick tree được xây từ đúng các tần suất hiện tại.

Nếu có tần suất âm, diễn giải “phần tử thứ X” không còn hợp lệ và prefix không đơn điệu.

### 12.1. Fenwick tree hỗ trợ chọn phần tử thứ X

Phiên bản dưới đây lưu tần suất không âm. Chỉ số bên ngoài là 0-based; mảng BIT nội bộ là 1-based.

~~~python
class FenwickFrequency:
    def __init__(self, frequencies):
        self.values = list(frequencies)
        if any(
            not isinstance(value, int)
            or isinstance(value, bool)
            or value < 0
            for value in self.values
        ):
            raise ValueError("frequencies must be non-negative integers")

        self.n = len(self.values)
        self.bit = [0] * (self.n + 1)

        # Build O(n) từ dưới lên.
        for i, value in enumerate(self.values, start=1):
            self.bit[i] += value
            parent = i + (i & -i)
            if parent <= self.n:
                self.bit[parent] += self.bit[i]

    def add(self, index, delta):
        if not 0 <= index < self.n:
            raise IndexError("index out of range")
        if not isinstance(delta, int) or isinstance(delta, bool):
            raise TypeError("delta must be an integer")
        if self.values[index] + delta < 0:
            raise ValueError("frequency cannot become negative")

        self.values[index] += delta
        i = index + 1
        while i <= self.n:
            self.bit[i] += delta
            i += i & -i

    def prefix_sum(self, end):
        """Tổng frequencies[0:end]."""
        if not 0 <= end <= self.n:
            raise IndexError("invalid prefix boundary")

        total = 0
        i = end
        while i > 0:
            total += self.bit[i]
            i -= i & -i
        return total

    def range_sum(self, left, right):
        if not 0 <= left <= right <= self.n:
            raise IndexError("invalid half-open range")
        return self.prefix_sum(right) - self.prefix_sum(left)

    def find_by_order(self, target):
        """Trả index 0-based chứa phần tử thứ target; None nếu ngoài miền."""
        if not isinstance(target, int) or isinstance(target, bool):
            raise TypeError("target must be an integer")
        total = self.prefix_sum(self.n)
        if target < 1 or target > total:
            return None

        index = 0
        accumulated = 0
        step = 1 << (self.n.bit_length() - 1)

        while step:
            candidate = index + step
            if (
                candidate <= self.n
                and accumulated + self.bit[candidate] < target
            ):
                index = candidate
                accumulated += self.bit[candidate]
            step >>= 1

        # index là số phần tử có prefix sum còn nhỏ hơn target,
        # đồng thời chính là index 0-based của phần tử được chọn.
        return index
~~~

Ví dụ:

~~~python
fenwick = FenwickFrequency([2, 0, 3, 1])

assert fenwick.prefix_sum(3) == 5
assert fenwick.range_sum(1, 4) == 4
assert fenwick.find_by_order(1) == 0
assert fenwick.find_by_order(2) == 0
assert fenwick.find_by_order(3) == 2
assert fenwick.find_by_order(5) == 2
assert fenwick.find_by_order(6) == 3
assert fenwick.find_by_order(7) is None

fenwick.add(1, 2)
assert fenwick.find_by_order(3) == 1
~~~

Các thao tác add, prefix_sum và range_sum có thời gian O(log n). find_by_order cũng O(log n), không cần dựng lại toàn bộ prefix array.

### 12.2. Vì sao binary lifting trả đúng index?

Ta tìm số phần tử lớn nhất có tổng tần suất vẫn nhỏ hơn target. Mỗi bước thử nhảy một đoạn có độ dài là lũy thừa của hai:

- Nếu cộng đoạn thử vẫn nhỏ hơn target, ta nhận đoạn đó và tăng index.
- Nếu đã đạt hoặc vượt target, ta không nhận đoạn đó và thử bước nhỏ hơn.

Sau khi xét hết các bit, index là số vị trí đứng trước phần tử chứa thứ tự target. Vì chỉ số mảng là 0-based, index cũng chính là vị trí cần trả về.

Điều kiện tần suất không âm là bắt buộc: nếu một tần suất âm, tổng tiền tố có thể giảm và phép nhảy không còn loại trừ được các vị trí theo thứ tự.

Ví dụ:

~~~text
Giá trị nén: [10, 20, 30, 40]
Tần suất:    [ 2,  0,  3,  1]
Tổng: 6
~~~

X = 4 thuộc tọa độ 30 vì:

~~~text
prefix = [0, 2, 2, 5, 6]
vị trí đầu tiên prefix >= 4 là k = 3
tọa độ = compressed[k-1] = 30
~~~

Nếu X = 0 hoặc X > 6, truy vấn không hợp lệ theo hợp đồng chọn phần tử thứ X.

## 13. Những lỗi thường gặp

1. **Dùng P[r]-P[l-1] với prefix n+1:** dễ lệch một đơn vị; với đoạn [l, r), công thức là P[r]-P[l].
2. **Quên P[0] = 0:** truy vấn bắt đầu ở index 0 cần xử lý riêng và dễ sai.
3. **Nhầm chỉ số ranh giới với chỉ số phần tử:** lower_bound trên prefix trả k, phần tử vừa làm tổng đạt ngưỡng là k-1.
4. **Dùng binary search khi có số âm:** prefix có thể giảm, predicate không còn đơn điệu.
5. **Nhầm đạt ít nhất X với bằng X:** lower_bound chỉ tìm vị trí đầu tiên >= X; cần so sánh lại nếu muốn bằng chính xác.
6. **Không kiểm tra X vượt tổng:** nếu X > P[n], không có vị trí đạt ngưỡng.
7. **Cho rằng 0 <= X <= tổng đủ để có prefix bằng X:** có thể có khoảng trống giữa các giá trị prefix.
8. **Dùng sliding window khi có số âm:** việc mở rộng/co cửa sổ không còn thay đổi tổng theo một chiều cố định.
9. **Quên frequency[0] = 1:** bỏ sót đoạn con bắt đầu tại đầu mảng trong bài đếm tổng K.
10. **Dùng prefix array khi point update quá nhiều:** mỗi cập nhật có thể phải sửa O(n) prefix.
11. **Không quy định đoạn rỗng:** đoạn [l, l) có tổng 0; một số bài chỉ cho phép đoạn không rỗng.
12. **Bỏ qua kiểu số:** tổng có thể vượt giới hạn integer cố định ở một số ngôn ngữ; cần chọn kiểu đủ rộng.

## 14. Bài tập tự luyện

**Câu 1.** Với A = [2, 5, 1, 4], hãy dựng mảng prefix sum P.

**Câu 2.** Tính tổng đoạn [1, 4) bằng prefix sum.

**Câu 3.** Vì sao P có n+1 phần tử?

**Câu 4.** Phát biểu công thức tổng đoạn [l, r).

**Câu 5.** Điều kiện chỉ số nào xác định một đoạn nửa mở hợp lệ?

**Câu 6.** Nếu mọi A[i] >= 0, P có tính chất gì?

**Câu 7.** Vì sao lower_bound tìm được vị trí đầu tiên P[k] >= X?

**Câu 8.** Nếu X > P[n], kết quả tìm ngưỡng là gì?

**Câu 9.** Nếu cần tìm prefix bằng chính xác X, vì sao phải kiểm tra lại P[k] == X sau lower_bound?

**Câu 10.** Cho A = [5, -2, 4]. Vì sao binary search trên prefix không hợp lệ?

**Câu 11.** Với số âm, làm thế nào đếm số đoạn con có tổng K trong O(n) trung bình?

**Câu 12.** Vì sao khởi tạo frequency[0] = 1?

**Câu 13.** Khi nào sliding window tìm tổng K là hợp lệ?

**Câu 14.** Vì sao prefix array không phù hợp nếu có nhiều point update?

**Câu 15.** Khi nào chọn Fenwick tree thay vì prefix array?

**Câu 16.** Trong bài chọn phần tử thứ X từ mảng tần suất, điều kiện cần của X là gì?

**Câu 17.** Vì sao Fenwick tree chỉ có thể tìm phần tử thứ X bằng binary lifting khi các tần suất không âm?

<details>
<summary>Gợi ý đáp án</summary>

1. P = [0, 2, 7, 8, 12].
2. P[4]-P[1] = 12-2 = 10.
3. Có n+1 ranh giới, từ trước phần tử đầu đến sau phần tử cuối; P[0] biểu diễn tổng rỗng.
4. sum(A[l:r]) = P[r]-P[l].
5. 0 <= l <= r <= n.
6. P không giảm vì P[i+1] = P[i]+A[i] >= P[i].
7. Predicate P[k] >= X có dạng False rồi True trên dãy không giảm; lower_bound tìm ranh giới chuyển đầu tiên.
8. Không có vị trí, trả None hoặc kết quả không tồn tại.
9. Vì lower_bound tìm giá trị đầu tiên lớn hơn hoặc bằng X; có thể nhảy từ nhỏ hơn X sang lớn hơn X mà không có giá trị bằng X.
10. P = [0, 5, 3, 7] giảm từ 5 xuống 3 nên predicate đạt ngưỡng có thể đổi True về False.
11. Dùng prefix sum và hash map tần suất, tra frequency[prefix-K] khi duyệt.
12. Để đếm prefix rỗng trước index 0, nhờ đó nhận diện đoạn con bắt đầu từ đầu mảng.
13. Khi mọi phần tử không âm, để tổng thay đổi đơn điệu khi mở rộng/co cửa sổ.
14. Một cập nhật A[i] ảnh hưởng mọi P[k] với k>i, có thể cần O(n).
15. Khi có nhiều cập nhật điểm và truy vấn prefix/range sum xen kẽ.
16. 1 <= X <= tổng tần suất.
17. Vì prefix sum phải không giảm; nếu có tần suất âm, một prefix lớn có thể giảm xuống và các bước nhảy không còn loại trừ vị trí một cách đúng đắn.

</details>

## Ghi nhớ

Prefix sum đặt P[0] = 0 và P[k+1] = P[k] + A[k]. Với đoạn nửa mở [l, r), tổng là P[r]-P[l], nên tiền xử lý O(n), truy vấn O(1). Công thức này đúng cả khi mảng có số âm.

Nếu mọi phần tử không âm, P không giảm. Khi đó lower_bound tìm được ranh giới đầu tiên P[k] >= X trong O(log n); cần kiểm tra X không vượt tổng và phân biệt truy vấn “đạt ít nhất” với “bằng chính xác”. Số âm phá tính đơn điệu, nhưng bài đếm đoạn con tổng K vẫn giải được bằng prefix sum kết hợp hash map trong O(n) trung bình. Với nhiều point update, cân nhắc Fenwick tree hoặc segment tree thay prefix array tĩnh.
