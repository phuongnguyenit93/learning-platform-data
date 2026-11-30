# Biến đổi Fenwick để cập nhật đoạn và truy vấn tổng

Fenwick tree (còn gọi là **Binary Indexed Tree — BIT**) thường được giới thiệu với hai thao tác: cộng một giá trị vào một vị trí và tính tổng tiền tố. Bằng cách đổi góc nhìn từ mảng giá trị sang **mảng hiệu**, ta có thể dùng Fenwick để cập nhật cả một đoạn. Nếu duy trì thêm một Fenwick thứ hai, ta còn trả lời được tổng trên một đoạn sau các lần cập nhật đoạn.

Có ba mô hình cần phân biệt:

- **Cập nhật một điểm, truy vấn tổng đoạn:** Fenwick chuẩn.
- **Cập nhật cộng một đoạn, truy vấn một điểm:** một Fenwick trên mảng hiệu.
- **Cập nhật cộng một đoạn, truy vấn tổng đoạn:** hai Fenwick trên mảng hiệu có trọng số.

Bài học thuộc chương **Truy vấn đoạn** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; nhấn mạnh bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này tập trung vào **biến đổi Fenwick để cập nhật đoạn và truy vấn tổng**, gồm mảng hiệu, suy dẫn công thức hai BIT, chỉ số biên `r+1`, cài đặt Python, ví dụ tính tay và các giới hạn của kỹ thuật.

Sau bài học, bạn có thể:

- Nhắc lại cách Fenwick hỗ trợ cập nhật điểm và truy vấn tổng tiền tố.
- Biến cập nhật cộng trên đoạn thành hai cập nhật điểm trên mảng hiệu.
- Dùng một BIT để cập nhật đoạn và truy vấn giá trị tại một điểm.
- Dùng hai BIT để cập nhật đoạn và truy vấn tổng tiền tố/tổng đoạn.
- Tự suy ra công thức `prefix_sum(p) = p * sum(B1,p) - sum(B2,p)`.
- Xử lý đúng chỉ số 1-based và cập nhật tại vị trí `n+1`.
- Phân tích thời gian `O(log n)` và bộ nhớ `O(n)`.
- Nhận biết khi nào Fenwick phù hợp và khi nào nên chọn segment tree.

## 1. Fenwick chuẩn: cập nhật điểm, truy vấn tổng

Fenwick tree lưu các tổng của những đoạn con có độ dài là lũy thừa của hai. Nó không lưu mọi tổng đoạn; thay vào đó, mỗi ô đại diện cho một đoạn xác định bởi chỉ số và phép `lowbit`.

Với chỉ số 1-based:

`lowbit(i) = i & -i`

Hai thao tác cơ bản:

- `add(i, delta)`: cộng `delta` vào phần tử tại vị trí `i`.
- `prefix_sum(i)`: tính tổng các phần tử từ `1` đến `i`.

Tổng đoạn được tính bằng hiệu hai tổng tiền tố:

`range_sum(l, r) = prefix_sum(r) - prefix_sum(l-1)`.

### 1.1. Cập nhật và truy vấn

Khi cập nhật vị trí `i`, Fenwick đi qua các nút cha bằng cách cộng `lowbit(i)`:

`i += i & -i`

Khi truy vấn tổng tiền tố, Fenwick đi ngược qua các đoạn đã lưu bằng cách trừ `lowbit(i)`:

`i -= i & -i`

```text
add(i, delta):
    while i <= n:
        bit[i] += delta
        i += lowbit(i)

prefix_sum(i):
    result = 0
    while i > 0:
        result += bit[i]
        i -= lowbit(i)
    return result
```

Mỗi thao tác thăm `O(log n)` ô. Fenwick chuẩn rất phù hợp khi cập nhật điểm và truy vấn tổng đoạn.

## 2. Mảng hiệu: biến cập nhật đoạn thành cập nhật điểm

Giả sử mảng gốc là `A[1..n]`. Định nghĩa mảng hiệu `D`:

- `D[1] = A[1]`.
- Với `i > 1`: `D[i] = A[i] - A[i-1]`.

Ta có thể khôi phục phần tử gốc bằng tổng tiền tố:

`A[p] = D[1] + D[2] + ... + D[p]`.

Nói cách khác, `A[p]` chính là `prefix_sum(D,p)`.

### 2.1. Vì sao cập nhật đoạn chỉ đổi hai vị trí?

Giả sử cộng `x` vào mọi phần tử trong đoạn `[l,r]`.

Trong mảng hiệu:

- `D[l] += x`: giá trị từ vị trí `l` trở đi tăng thêm `x`.
- `D[r+1] -= x`: từ vị trí sau `r`, phần tăng thêm phải kết thúc.

Các hiệu ở giữa không đổi vì cả hai phần tử kề nhau cùng tăng `x`:

`(A[i] + x) - (A[i-1] + x) = A[i] - A[i-1]`.

Vì vậy:

```text
range_add(l, r, x):
    D[l]     += x
    D[r + 1] -= x
```

Một cập nhật trên `r-l+1` phần tử đã trở thành hai cập nhật điểm.

### 2.2. Dùng một Fenwick

Ta xây Fenwick trên mảng hiệu `D`.

- Cập nhật cộng `x` vào `[l,r]`: gọi `add(l,+x)` và `add(r+1,-x)`.
- Lấy giá trị tại `p`: gọi `prefix_sum(p)` trên BIT của `D`.

Do `A[p] = Σ D[i]` với `i <= p`, một BIT là đủ để truy vấn một điểm.

| Thao tác | Cách thực hiện | Độ phức tạp |
| --- | --- | --- |
| Cộng `x` vào `[l,r]` | Hai lần `add` tại `l` và `r+1` | `O(log n)` |
| Đọc `A[p]` | `prefix_sum(p)` trên `D` | `O(log n)` |

### 2.3. Ví dụ

Cho mảng ban đầu:

`A = [2, 4, 1, 5, 3]`.

Mảng hiệu tương ứng:

`D = [2, 2, -3, 4, -2]`.

Cộng `3` vào đoạn `[2,4]`:

- `D[2] += 3`, nên `D[2] = 5`.
- `D[5] -= 3`, nên `D[5] = -5`.

Mảng hiệu mới:

`D = [2, 5, -3, 4, -5]`.

Lấy tổng tiền tố của `D` đến vị trí `3`:

`A[3] = 2 + 5 - 3 = 4`.

Mảng mới là `[2, 7, 4, 8, 3]`, nên giá trị tại vị trí `3` đúng là `4`.

## 3. Từ cập nhật đoạn/truy vấn điểm đến cập nhật đoạn/truy vấn tổng

Một BIT trên `D` trả lời được `A[p]`, nhưng nếu cần tổng đoạn thì phải tính:

`A[1] + A[2] + ... + A[p]`.

Mỗi `A[j]` lại là một tổng tiền tố của `D`. Ta cần biến tổng của các tổng tiền tố thành một biểu thức chỉ gồm một vài truy vấn BIT.

Đây là lý do dùng **hai Fenwick tree**.

### 3.1. Suy dẫn công thức tổng tiền tố

Từ định nghĩa mảng hiệu:

`A[j] = Σ D[i]` với `1 <= i <= j`.

Tổng tiền tố của mảng gốc đến `p`:

`S(p) = A[1] + A[2] + ... + A[p]`.

Thay biểu thức của `A[j]`:

```text
S(p)
 = D[1]
 + (D[1] + D[2])
 + (D[1] + D[2] + D[3])
 + ...
 + (D[1] + ... + D[p])
```

Đếm số lần mỗi `D[i]` xuất hiện:

- `D[1]` xuất hiện `p` lần.
- `D[2]` xuất hiện `p-1` lần.
- `D[3]` xuất hiện `p-2` lần.
- `D[p]` xuất hiện `1` lần.

Do đó:

```text
S(p) = p*D[1] + (p-1)*D[2] + ... + 1*D[p]
     = Σ (p-i+1) * D[i], i=1..p
```

Tách hệ số:

`p-i+1 = p-(i-1)`.

Suy ra:

```text
S(p)
 = p * Σ D[i] - Σ (i-1)*D[i]
       i<=p           i<=p
```

Ta chỉ cần duy trì hai tổng tiền tố:

- `B1(p) = Σ D[i]`.
- `B2(p) = Σ (i-1) * D[i]`.

Vậy:

`S(p) = p * B1(p) - B2(p)`.

### 3.2. Ý nghĩa của hai BIT

Ta dùng:

- Fenwick thứ nhất lưu giá trị `D[i]`.
- Fenwick thứ hai lưu giá trị `(i-1) * D[i]`.

Khi một phần tử mảng hiệu `D[i]` thay đổi một lượng `delta`, ta cập nhật đồng thời:

- BIT 1 tại `i` thêm `delta`.
- BIT 2 tại `i` thêm `(i-1) * delta`.

Khi cộng `x` vào đoạn `[l,r]`, mảng hiệu đổi ở hai vị trí:

| Vị trí | Thay đổi `D` | BIT 1 | BIT 2 |
| ---: | ---: | ---: | ---: |
| `l` | `+x` | `+x` | `+(l-1)x` |
| `r+1` | `-x` | `-x` | `-rx` |

Sau đó:

- Tổng tiền tố đến `p`: `prefix_sum(p) = p * query(BIT1,p) - query(BIT2,p)`.
- Tổng đoạn `[l,r]`: `prefix_sum(r) - prefix_sum(l-1)`.

Mỗi BIT vẫn chỉ cần cập nhật điểm và truy vấn tổng tiền tố.

## 4. Cài đặt Fenwick cơ bản

Trước tiên, cài đặt Fenwick 1-based. Trong bài này, cấu trúc có thể nhận cập nhật tại `n+1` để lưu thay đổi kết thúc đoạn ở cuối mảng. Vì vậy ta cấp sức chứa `n+1`, nhưng các truy vấn dữ liệu gốc chỉ đến `n`.

```python
class Fenwick:
    def __init__(self, size: int):
        if size < 0:
            raise ValueError("size must be non-negative")
        self.n = size
        self.bit = [0] * (size + 1)

    def add(self, index: int, delta: int) -> None:
        if not 1 <= index <= self.n:
            raise IndexError("Fenwick index out of range")

        while index <= self.n:
            self.bit[index] += delta
            index += index & -index

    def prefix_sum(self, index: int) -> int:
        if not 0 <= index <= self.n:
            raise IndexError("Fenwick prefix out of range")

        result = 0
        while index > 0:
            result += self.bit[index]
            index -= index & -index
        return result
```

Với `Fenwick(n+1)`, mảng `bit` có `n+2` ô theo chỉ số Python. Ô Fenwick tại chỉ số `n+1` có thể nhận delta của biên phải; `prefix_sum(p)` với `p <= n` không đọc phần tử ở vị trí `n+1`.

## 5. Cài đặt một BIT: cập nhật đoạn, truy vấn điểm

Lớp sau lưu mảng hiệu:

```python
class RangeAddPointQuery:
    def __init__(self, n: int):
        if n < 0:
            raise ValueError("n must be non-negative")
        self.n = n
        # Dùng n+1 để nhận cập nhật tại r+1 khi r == n.
        self.bit = Fenwick(n + 1)

    def range_add(self, left: int, right: int, delta: int) -> None:
        if not 1 <= left <= right <= self.n:
            raise IndexError("invalid range")

        self.bit.add(left, delta)
        self.bit.add(right + 1, -delta)

    def point_query(self, index: int) -> int:
        if not 1 <= index <= self.n:
            raise IndexError("index out of range")
        return self.bit.prefix_sum(index)
```

Lớp này giả định mảng ban đầu toàn số `0`. Nếu có mảng ban đầu khác `0`, cần nạp mảng hiệu ban đầu vào BIT trước khi thực hiện truy vấn.

Ví dụ:

```python
values = RangeAddPointQuery(5)
values.range_add(2, 4, 3)
values.range_add(3, 5, -1)

assert [values.point_query(i) for i in range(1, 6)] == [
    0, 3, 2, 2, -1
]
```

## 6. Cài đặt hai BIT: cập nhật đoạn, truy vấn tổng đoạn

Ta đóng gói hai Fenwick trong một lớp. Hàm nội bộ `_add_difference(i, delta)` cập nhật `D[i]` và đồng thời cập nhật BIT có trọng số.

```python
class RangeAddRangeSum:
    def __init__(self, n: int):
        if n < 0:
            raise ValueError("n must be non-negative")
        self.n = n
        # Cả hai BIT nhận được cập nhật tại n+1.
        self.bit1 = Fenwick(n + 1)
        self.bit2 = Fenwick(n + 1)

    def _add_difference(self, index: int, delta: int) -> None:
        self.bit1.add(index, delta)
        self.bit2.add(index, (index - 1) * delta)

    def range_add(self, left: int, right: int, delta: int) -> None:
        if not 1 <= left <= right <= self.n:
            raise IndexError("invalid range")

        self._add_difference(left, delta)
        self._add_difference(right + 1, -delta)

    def prefix_sum(self, index: int) -> int:
        if not 0 <= index <= self.n:
            raise IndexError("prefix out of range")

        sum_d = self.bit1.prefix_sum(index)
        weighted_sum_d = self.bit2.prefix_sum(index)
        return index * sum_d - weighted_sum_d

    def range_sum(self, left: int, right: int) -> int:
        if not 1 <= left <= right <= self.n:
            raise IndexError("invalid range")

        return self.prefix_sum(right) - self.prefix_sum(left - 1)

    def point_query(self, index: int) -> int:
        return self.range_sum(index, index)
```

Các chỉ số công khai của mảng là 1-based. Nếu ứng dụng đang dùng chỉ số 0-based, hãy chuyển `left` và `right` sang 1-based tại biên API một cách nhất quán.

### 6.1. Kiểm tra bằng ví dụ

```python
tree = RangeAddRangeSum(5)

tree.range_add(2, 4, 3)
tree.range_add(3, 5, -1)

# Mảng logic sau hai cập nhật: [0, 3, 2, 2, -1]
assert tree.point_query(1) == 0
assert tree.point_query(2) == 3
assert tree.point_query(3) == 2
assert tree.point_query(4) == 2
assert tree.point_query(5) == -1

assert tree.prefix_sum(4) == 7
assert tree.range_sum(3, 5) == 3
assert tree.range_sum(1, 5) == 6
assert tree.range_sum(2, 2) == 3
```

### 6.2. Tính tay một truy vấn

Sau hai cập nhật:

- Cộng `3` vào `[2,4]`.
- Cộng `-1` vào `[3,5]`.

Mảng logic là:

`A = [0, 3, 2, 2, -1]`.

Mảng hiệu, tính cả vị trí kết thúc `n+1`, là:

`D = [0, 3, -1, 0, -3, 1]`.

Để tính tổng tiền tố đến `p=4`:

- `B1(4) = D[1]+D[2]+D[3]+D[4] = 2`.
- `B2(4) = 0*D[1] + 1*D[2] + 2*D[3] + 3*D[4] = 1`.
- `S(4) = 4*2 - 1 = 7`.

Đúng với `0+3+2+2 = 7`.

Tổng đoạn `[3,5]`:

`S(5) - S(2) = 6 - 3 = 3`.

## 7. Vì sao phải cập nhật tại `r+1`?

Mảng hiệu mô tả nơi một thay đổi bắt đầu và nơi thay đổi đó kết thúc.

Khi cộng `x` vào `[l,r]`:

- Từ `l`, mọi giá trị được cộng thêm `x`.
- Sau `r`, giá trị không còn được cộng thêm `x`.

Do đó phải đặt `-x` tại `r+1`. Nếu quên cập nhật này, mọi phần tử sau `r` cũng bị tăng sai.

Ví dụ `n=5`, cộng `2` vào `[2,4]`:

```text
Mảng gốc:
index:  1  2  3  4  5
value:  0  0  0  0  0

Mảng sau:
value:  0  2  2  2  0

Mảng hiệu thay đổi:
D[2] += 2
D[5] -= 2
```

Nếu `r=n`, vị trí `r+1=n+1` nằm ngoài miền phần tử của mảng gốc nhưng vẫn cần cho công thức hiệu. Vì thế code cấp Fenwick có sức chứa `n+1`. Truy vấn chỉ đọc đến `n`, nên sentinel `n+1` không làm thay đổi tổng các phần tử hợp lệ.

## 8. Khởi tạo từ một mảng có sẵn

Các lớp ở trên bắt đầu với mảng toàn `0`. Nếu có mảng ban đầu `A`, có thể xây mảng hiệu:

- `D[1] = A[1]`.
- `D[i] = A[i] - A[i-1]`.

Sau đó nạp `D[i]` vào BIT 1 và `(i-1)D[i]` vào BIT 2.

Cách đơn giản nhất là gọi `_add_difference(i, D[i])` cho từng vị trí. Việc này tốn `O(n log n)`. Nếu cần tối ưu khởi tạo, có thể xây từng mảng Fenwick từ mảng giá trị tương ứng trong `O(n)` bằng quy trình build tuyến tính.

Pseudocode build tuyến tính cho một Fenwick:

```text
build(bit, values[1..n]):
    bit[1..n] = values[1..n]
    for i = 1..n:
        parent = i + lowbit(i)
        if parent <= n:
            bit[parent] += bit[i]
```

Áp dụng hai lần:

- `values1[i] = D[i]`.
- `values2[i] = (i-1) * D[i]`.

Nếu muốn lưu cả cập nhật tại `n+1`, có thể xây trên kích thước `n+1` với `D[n+1] = -A[n]`. Phần tử này không ảnh hưởng truy vấn tiền tố đến `n`, nhưng giữ đầy đủ ranh giới của mảng hiệu.

## 9. Bảng độ phức tạp

Gọi `n` là số phần tử của mảng:

| Cấu trúc | Thao tác | Độ phức tạp |
| --- | --- | --- |
| Fenwick chuẩn | Cập nhật điểm | `O(log n)` |
| Fenwick chuẩn | Tổng tiền tố | `O(log n)` |
| Fenwick chuẩn | Tổng đoạn | `O(log n)` |
| Một BIT trên mảng hiệu | Cập nhật cộng đoạn | `O(log n)` |
| Một BIT trên mảng hiệu | Truy vấn điểm | `O(log n)` |
| Hai BIT trên mảng hiệu | Cập nhật cộng đoạn | `O(log n)` |
| Hai BIT trên mảng hiệu | Tổng tiền tố | `O(log n)` |
| Hai BIT trên mảng hiệu | Tổng đoạn | `O(log n)` |

Hai BIT dùng hai mảng có kích thước tuyến tính, nên bộ nhớ là `O(n)`. Hằng số bộ nhớ lớn gần gấp đôi so với một BIT, nhưng vẫn thường gọn hơn segment tree có nhiều nút và metadata.

Khởi tạo bằng cách chèn từng phần tử hiệu tốn `O(n log n)`; build Fenwick tuyến tính có thể giảm phần khởi tạo xuống `O(n)`.

## 10. Giới hạn và các biến thể khác

### 10.1. Kỹ thuật này phù hợp với phép cộng

Các công thức dựa trên tính chất cộng và phép trừ để khôi phục tổng đoạn từ hai tổng tiền tố. Không thể thay phép cộng bằng `min`, `max`, `gcd` hoặc một phép gộp bất kỳ rồi giữ nguyên công thức hai BIT.

Fenwick có thể hỗ trợ một số phép toán khác trong những điều kiện riêng, nhưng biến thể cập nhật đoạn/truy vấn tổng ở bài này dựa trên tổng cộng.

### 10.2. Cập nhật cộng đoạn không phải gán đoạn

`range_add(l,r,x)` có nghĩa cộng thêm `x` vào mọi phần tử. Nó không có nghĩa gán tất cả phần tử trong đoạn bằng `x`.

Gán đoạn có thể cần biết giá trị cũ của từng phần tử hoặc một cấu trúc hỗ trợ lazy propagation với phép gán. Hai BIT trên mảng hiệu không trực tiếp cung cấp phép gán đoạn tổng quát trong `O(log n)`.

### 10.3. Truy vấn min/max đoạn

Hai BIT ở đây duy trì tổng. Nếu cần:

- Cộng đoạn, lấy min/max đoạn.
- Gán đoạn, lấy tổng đoạn.
- Nhiều loại cập nhật lazy phức tạp.

Segment tree có lazy propagation thường là lựa chọn phù hợp hơn vì mỗi nút lưu thông tin của đoạn và có thể trì hoãn cập nhật cho các con.

### 10.4. Chỉ số và kiểu số

- Công thức trong bài dùng chỉ số 1-based.
- Nếu API bên ngoài dùng 0-based, cộng `1` cho cả hai đầu đoạn trước khi gọi.
- Với số nguyên lớn, chọn kiểu số đủ rộng để tránh overflow.
- Với số thực, sai số làm tròn có thể tích lũy qua nhiều lần cập nhật; cần chọn kiểu số và tolerance phù hợp.
- Với `n=0`, không có đoạn hợp lệ để cập nhật hoặc truy vấn điểm; code cần từ chối các thao tác đó.

## 11. So sánh với segment tree lazy propagation

| Tiêu chí | Hai Fenwick | Segment tree lazy |
| --- | --- | --- |
| Cập nhật cộng đoạn | `O(log n)` | `O(log n)` |
| Truy vấn tổng đoạn | `O(log n)` | `O(log n)` |
| Bộ nhớ | `O(n)` với hai BIT | Thường `O(n)` với mảng khoảng `4n` |
| Code cho range-add/range-sum | Công thức gọn sau khi suy dẫn | Cần node và lazy tag |
| Gán đoạn | Không hỗ trợ trực tiếp theo mô hình này | Hỗ trợ với lazy tag phù hợp |
| Min/max đoạn | Không hỗ trợ trực tiếp | Hỗ trợ với node và phép gộp phù hợp |
| Cập nhật điểm, truy vấn tổng | Rất tự nhiên | Làm được nhưng nhiều cấu trúc hơn |

Nếu bài toán chỉ cần cộng một đoạn và truy vấn tổng đoạn, hai Fenwick thường ngắn và nhẹ. Nếu bài toán có nhiều loại cập nhật hoặc truy vấn, segment tree linh hoạt hơn.

## 12. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách tránh |
| --- | --- | --- |
| Dùng chỉ số 0-based trực tiếp với công thức 1-based | `lowbit(0)=0`, vòng cập nhật có thể không tiến | Chuyển chỉ số sang 1-based |
| Quên cập nhật `r+1` | Giá trị tăng lan ra ngoài đoạn | Luôn thêm delta đối dấu tại `r+1` |
| BIT chỉ có sức chứa `n` | Cập nhật tại `n+1` bị bỏ hoặc lỗi | Cấp sức chứa `n+1` hoặc xử lý biên có chủ đích |
| Dùng một BIT cho range-add/range-sum | Truy vấn tổng đoạn không có đủ thông tin | Dùng hai BIT với trọng số `(i-1)` |
| Dùng sai hệ số của BIT 2 | Tổng tiền tố bị lệch theo chỉ số | Dùng `B2[i] = (i-1) * D[i]` và `p*B1-B2` |
| Cập nhật BIT 1 nhưng quên BIT 2 | Hai tổng không còn cùng biểu diễn mảng hiệu | Cập nhật cả hai trong một hàm nội bộ |
| Truy vấn `prefix_sum(0)` bằng cách truy cập BIT không kiểm soát | Có thể sai biên hoặc lỗi chỉ số | Định nghĩa rõ tổng tiền tố rỗng bằng `0` |
| Nhầm cộng đoạn với gán đoạn | Kết quả không đúng khi giá trị cũ khác nhau | Đọc đúng ngữ nghĩa cập nhật |
| Dùng Fenwick cho min/max tùy ý | Không thể khôi phục tổng đoạn theo công thức đã suy dẫn | Chọn segment tree hoặc cấu trúc phù hợp |
| Không kiểm tra `left <= right` | Cập nhật/truy vấn khoảng không hợp lệ | Validate biên ở API |

## 13. Bài tập vận dụng

**Bài 1 — Mảng hiệu.** Cho `A=[3,5,5,2,7]` theo chỉ số 1-based. Hãy tính mảng hiệu `D`.

**Bài 2 — Cập nhật đoạn.** Với `D` ở Bài 1, cộng `4` vào đoạn `[2,4]`. Hai vị trí nào của `D` thay đổi và thay đổi bao nhiêu?

**Bài 3 — Truy vấn điểm.** Vì sao một BIT trên `D` có thể trả lời giá trị `A[p]` bằng một tổng tiền tố?

**Bài 4 — Suy dẫn.** Từ `A[j]=Σ(i<=j)D[i]`, hãy giải thích vì sao `D[i]` xuất hiện `p-i+1` lần trong tổng `A[1]+...+A[p]`.

**Bài 5 — Hai BIT.** Nếu `B1` lưu `D[i]` và `B2` lưu `(i-1)D[i]`, hãy viết công thức tính tổng tiền tố `A[1..p]`.

**Bài 6 — Cập nhật biên.** Khi cộng `x` vào `[l,r]`, các delta cần áp dụng lên BIT 1 và BIT 2 tại `l` và `r+1` là gì?

**Bài 7 — Ví dụ.** Mảng ban đầu toàn `0`, cộng `3` vào `[2,4]`, rồi cộng `-1` vào `[3,5]`. Mảng cuối và tổng `[3,5]` là bao nhiêu?

**Bài 8 — Độ phức tạp.** Vì sao range-add và range-sum đều là `O(log n)` dù dùng hai BIT?

**Bài 9 — Khởi tạo.** Nếu mảng ban đầu không phải toàn `0`, cần chuyển nó thành mảng hiệu như thế nào? Cách chèn từng phần tử hiệu có chi phí bao nhiêu?

**Bài 10 — Giới hạn.** Vì sao hai BIT này không trực tiếp hỗ trợ range assignment hoặc range minimum query?

**Bài 11 — Chọn cấu trúc.** Một bài toán cần cộng đoạn và lấy tổng đoạn, không có cập nhật gán hay truy vấn min/max. Bạn chọn hai Fenwick hay segment tree? Nêu lý do.

**Bài 12 — Biên `n+1`.** Nếu `r=n`, tại sao vẫn tạo delta tại `n+1` dù không có phần tử mảng ở vị trí đó?

<details>
<summary>Gợi ý đáp án</summary>

1. `D=[3,2,0,-3,5]`.
2. `D[2] += 4` và `D[5] -= 4`; mảng hiệu mới là `[3,6,0,-3,1]`.
3. Vì `A[p]=D[1]+...+D[p]`, chính là tổng tiền tố của mảng hiệu.
4. `D[i]` xuất hiện trong `A[i], A[i+1], ..., A[p]`, có `p-i+1` tổng chứa nó.
5. `S(p)=p*sum(B1,p)-sum(B2,p)`.
6. Tại `l`: BIT 1 thêm `x`, BIT 2 thêm `(l-1)x`. Tại `r+1`: BIT 1 thêm `-x`, BIT 2 thêm `-rx`.
7. Mảng cuối `[0,3,2,2,-1]`; tổng `[3,5]` bằng `2+2-1=3`.
8. Mỗi cập nhật gọi số hằng lần `add` trên hai BIT; mỗi truy vấn tổng gọi số hằng lần `prefix_sum`. Mỗi thao tác con là `O(log n)`.
9. `D[1]=A[1]`, `D[i]=A[i]-A[i-1]`. Chèn từng phần tử hiệu vào hai BIT tốn `O(n log n)`; có thể build tuyến tính trong `O(n)`.
10. Công thức dựa trên phép cộng và phép trừ để duy trì tổng có trọng số; min/max không có phép nghịch đảo tương ứng, còn gán đoạn cần mô hình cập nhật khác.
11. Hai Fenwick thường gọn và đơn giản hơn cho đúng hai thao tác cộng đoạn/tổng đoạn; segment tree phù hợp nếu cần mở rộng sang gán, min/max hoặc lazy update phức tạp.
12. `D[n+1] -= x` đánh dấu phần tăng thêm kết thúc ngay sau phần tử cuối. Nó giữ đúng mô hình mảng hiệu; truy vấn hợp lệ chỉ đến `n` nên delta này không ảnh hưởng kết quả hiện tại.

</details>

## 14. Ghi nhớ

**Mảng hiệu biến cập nhật cộng trên một đoạn thành hai cập nhật điểm.** Một Fenwick lưu `D` là đủ cho cập nhật đoạn và truy vấn một điểm, vì `A[p]` là tổng tiền tố của `D`.

Để truy vấn tổng đoạn, dùng hai Fenwick: BIT 1 lưu `D[i]`, BIT 2 lưu `(i-1)D[i]`. Tổng tiền tố là `p * query(BIT1,p) - query(BIT2,p)`; tổng `[l,r]` là hiệu hai tổng tiền tố. Mỗi cập nhật đoạn và truy vấn tổng đoạn đều tốn `O(log n)`, bộ nhớ `O(n)`. Hãy giữ chỉ số 1-based, xử lý delta ở `r+1`, và chọn segment tree khi cần các phép cập nhật/truy vấn rộng hơn tổng cộng.
