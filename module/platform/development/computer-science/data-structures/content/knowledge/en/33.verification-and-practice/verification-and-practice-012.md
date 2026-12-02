# Kiểm chứng và thực hành

## Thực hành truy vấn khoảng, tiền tố và phiên bản dữ liệu lịch sử

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES (Cấu trúc dữ liệu)**, ta học cách chọn mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị dựa trên bất biến, thao tác cùng chi phí thời gian và bộ nhớ. Với dữ liệu dạng dãy, nhiều bài toán không cần đọc từng phần tử mỗi lần truy vấn. Ta có thể tổ chức thông tin tiền tố, cây Fenwick, cây đoạn hoặc cấu trúc persistent để trả lời truy vấn khoảng nhanh hơn và giữ lại các trạng thái cũ.

Bài này tập trung vào cách thiết kế và kiểm chứng ba nhóm thao tác: tính tổng hoặc đại lượng trên một khoảng, cập nhật dữ liệu và truy vấn trạng thái tại một phiên bản lịch sử. Điểm quan trọng là xác định chính xác quy ước chỉ số, bất biến của cấu trúc, loại cập nhật được hỗ trợ và ý nghĩa của từng phiên bản.

## 1. Xác định hợp đồng truy vấn khoảng

Cho dãy `A` gồm `n` phần tử, một truy vấn khoảng yêu cầu tính đại lượng trên một đoạn liên tiếp. Ví dụ:

- Tổng các phần tử từ vị trí `l` đến `r`.
- Giá trị nhỏ nhất hoặc lớn nhất trong đoạn.
- Số phần tử thỏa một điều kiện.
- Tổng trọng số của các sự kiện trong một khoảng thời gian.
- Số lượng bản ghi có khóa nằm trong một khoảng đã sắp xếp.

Trước khi chọn cấu trúc, cần quy định rõ đoạn được biểu diễn như thế nào. Bài này dùng khoảng nửa mở `[l, r)`: lấy phần tử tại `l`, không lấy phần tử tại `r`. Điều kiện hợp lệ là:

\[
0 \le l \le r \le n.
\]

Độ dài đoạn là `r - l`. Đoạn rỗng có `l == r`; toàn bộ dãy là `[0, n)`. Quy ước nửa mở giúp nối hai đoạn liền nhau `[l, m)` và `[m, r)` mà không trùng hoặc bỏ sót phần tử.

Một API truy vấn nên định nghĩa rõ:

1. Chỉ số bắt đầu và kết thúc có hợp lệ không?
2. Truy vấn đoạn rỗng trả về gì? Với tổng, thường là phần tử đơn vị `0`; với min/max, cần quy định giá trị vô cực hoặc trả trạng thái rỗng.
3. Dãy có được cập nhật sau khi xây dựng không?
4. Truy vấn có áp dụng cho trạng thái hiện tại hay một phiên bản lịch sử?
5. Giá trị tích lũy có thể tràn kiểu số không?

## 2. Tổng tiền tố cho dữ liệu tĩnh

Nếu dãy không thay đổi sau khi xây dựng, ta có thể tạo mảng tổng tiền tố `P`:

\[
P[0] = 0, \qquad P[i+1] = P[i] + A[i].
\]

Khi đó tổng đoạn `[l, r)` là:

\[
sum(l,r) = P[r] - P[l].
\]

Ví dụ, với `A = [4, 2, 7, 1, 3]`:

| `i` | 0 | 1 | 2 | 3 | 4 | 5 |
|---|---:|---:|---:|---:|---:|---:|
| `P[i]` | 0 | 4 | 6 | 13 | 14 | 17 |

Tổng đoạn `[1, 4)` gồm `2 + 7 + 1 = 10`, cũng bằng `P[4] - P[1] = 14 - 4 = 10`.

```python
class PrefixSum:
    def __init__(self, values):
        self.prefix = [0]
        for value in values:
            self.prefix.append(self.prefix[-1] + value)

    def range_sum(self, left, right):
        if not (0 <= left <= right < len(self.prefix)):
            raise IndexError("khoảng truy vấn không hợp lệ")
        return self.prefix[right] - self.prefix[left]


data = [4, 2, 7, 1, 3]
prefix = PrefixSum(data)
assert prefix.range_sum(1, 4) == 10
assert prefix.range_sum(2, 2) == 0
assert prefix.range_sum(0, len(data)) == sum(data)
```

Vì `prefix` có `n + 1` phần tử, điều kiện `right < len(prefix)` tương đương `right <= n`. Truy vấn mất `O(1)` thời gian sau khi tiền xử lý `O(n)`; bộ nhớ phụ là `O(n)`. Nếu thay đổi một phần tử `A[i]`, mọi tổng tiền tố từ `P[i+1]` trở đi đều thay đổi, nên cập nhật một điểm theo cách trực tiếp có thể tốn `O(n)`.

### 2.1. Khi nào tổng tiền tố phù hợp?

Tổng tiền tố phù hợp khi:

- Dữ liệu gần như tĩnh hoặc chỉ được xây dựng một lần.
- Có nhiều truy vấn tổng đoạn.
- Cần câu trả lời nhanh và không cần cập nhật điểm thường xuyên.

Nếu dãy có `q` truy vấn và không cập nhật, cách tính trực tiếp từng đoạn có thể tốn `O(qn)` trong trường hợp mỗi truy vấn dài `O(n)`. Tổng tiền tố giảm tổng chi phí xuống `O(n + q)`.

### 2.2. Tiền tố không chỉ dùng cho tổng

Kỹ thuật tiền tố áp dụng cho các đại lượng có thể trừ hai tiền tố để thu được đại lượng trên đoạn, ví dụ:

- Tổng số lần xuất hiện của một ký tự trong chuỗi.
- Tổng số giá trị thỏa điều kiện đã được biến thành `0/1`.
- Tổng chi phí hoặc số sự kiện theo ngày.

Ví dụ, đặt `B[i] = 1` nếu `A[i]` thỏa điều kiện, ngược lại bằng `0`. Tổng tiền tố của `B` cho biết số phần tử thỏa điều kiện trong đoạn. Tuy nhiên, min/max không thể lấy bằng hiệu hai tiền tố; cần cấu trúc khác như sparse table cho dữ liệu tĩnh hoặc segment tree cho dữ liệu có cập nhật.

## 3. Mảng hiệu cho nhiều cập nhật đoạn

Nếu cần thực hiện nhiều cập nhật cộng cùng một giá trị lên cả đoạn, có thể dùng **mảng hiệu**. Đặt:

\[
D[0] = A[0], \qquad D[i] = A[i] - A[i-1] \quad (i > 0).
\]

Khi cộng `x` vào đoạn `[l, r)`, chỉ cần:

\[
D[l] \mathrel{+}= x, \qquad D[r] \mathrel{-}= x \quad \text{nếu } r < n.
\]

Sau khi áp dụng nhiều cập nhật, khôi phục dãy bằng tổng tiền tố của `D`. Mỗi cập nhật tốn `O(1)`; khôi phục toàn dãy tốn `O(n)`. Cách này phù hợp khi ta gom nhiều cập nhật rồi mới cần đọc kết quả, nhưng không phù hợp nếu cần truy vấn tổng đoạn ngay sau mỗi cập nhật mà không có cấu trúc phụ.

Ví dụ: ban đầu `A = [2, 2, 2, 2, 2]`, cộng `3` vào `[1, 4)`. Mảng hiệu ban đầu là `[2, 0, 0, 0, 0]`; sau cập nhật trở thành `[2, 3, 0, 0, -3]`. Lấy tổng tiền tố ta được `[2, 5, 5, 5, 2]`.

## 4. Cây Fenwick cho cập nhật điểm và truy vấn tiền tố

Cây Fenwick (Binary Indexed Tree, BIT) duy trì các tổng của những đoạn có độ dài là lũy thừa của hai, được xác định bằng bit thấp nhất khác 0 của chỉ số. Nó hỗ trợ:

- Cộng `delta` vào một vị trí: `O(log n)`.
- Tính tổng tiền tố `[0, r)`: `O(log n)`.
- Tính tổng đoạn `[l, r)`: hiệu của hai tổng tiền tố, `O(log n)`.
- Bộ nhớ: `O(n)`.

### 4.1. Ý tưởng chỉ số 1-based

Trong Fenwick tree, thường dùng chỉ số nội bộ bắt đầu từ 1. Phần tử ở vị trí `i` trong dãy gốc được cập nhật tại `i + 1`. Với chỉ số nội bộ `i`, số vị trí thấp nhất đang bật được tính bằng:

\[
lowbit(i) = i \mathbin{\&} (-i).
\]

Nút `i` lưu tổng của một đoạn kết thúc tại `i`, có độ dài `lowbit(i)`. Khi truy vấn tiền tố, ta lần lượt trừ `lowbit(i)` để đi qua các đoạn không chồng lấp. Khi cập nhật, ta cộng `lowbit(i)` để đến các nút cần chứa thay đổi đó.

```python
class FenwickTree:
    def __init__(self, values):
        self.n = len(values)
        self.tree = [0] * (self.n + 1)
        for index, value in enumerate(values):
            self.add(index, value)

    def add(self, index, delta):
        if not (0 <= index < self.n):
            raise IndexError("chỉ số cập nhật không hợp lệ")
        i = index + 1
        while i <= self.n:
            self.tree[i] += delta
            i += i & -i

    def prefix_sum(self, right):
        # Tổng trên đoạn [0, right).
        if not (0 <= right <= self.n):
            raise IndexError("biên truy vấn không hợp lệ")
        result = 0
        i = right
        while i > 0:
            result += self.tree[i]
            i -= i & -i
        return result

    def range_sum(self, left, right):
        if not (0 <= left <= right <= self.n):
            raise IndexError("khoảng truy vấn không hợp lệ")
        return self.prefix_sum(right) - self.prefix_sum(left)


values = [4, 2, 7, 1, 3]
bit = FenwickTree(values)
assert bit.range_sum(1, 4) == 10
bit.add(2, 5)  # A[2] tăng từ 7 lên 12.
assert bit.range_sum(1, 4) == 15
```

Trong `prefix_sum(right)`, `right` là biên loại trừ theo quy ước nửa mở. Giá trị `right` được dùng trực tiếp làm chỉ số nội bộ vì Fenwick lưu chỉ số 1-based: tổng `[0, right)` tương ứng với tổng các nút từ `right` đi xuống.

### 4.2. Những giới hạn cần nhớ

Fenwick tree ở dạng cơ bản rất phù hợp cho tổng và phép cộng điểm. Nó không trực tiếp hỗ trợ mọi phép toán đoạn. Công thức lấy đoạn bằng hiệu hai tiền tố dựa trên phép cộng và phép trừ. Với min/max, không thể lấy `min(prefix(r), prefix(l))` để ra min đoạn.

Nếu cần thay giá trị tại `i` từ `old` thành `new`, phải biết giá trị cũ để tính `delta = new - old`, hoặc lưu thêm mảng gốc. Nếu chỉ có thao tác cộng điểm, không cần đọc lại giá trị cũ.

## 5. Segment tree cho truy vấn tổng quát hơn

Segment tree (cây đoạn) chia dãy thành các đoạn con. Mỗi nút lưu kết quả tổng hợp của đoạn mà nó quản lý. Với tổng, nút cha lưu tổng của hai nút con. Với min, nút cha lưu giá trị nhỏ hơn; với max, lưu giá trị lớn hơn.

Với cây cân bằng theo cách chia đôi:

- Xây dựng: `O(n)`.
- Truy vấn một đoạn: `O(log n)` với phép gộp có tính kết hợp.
- Cập nhật một điểm: `O(log n)`.
- Bộ nhớ: `O(n)`; cách cấp phát phổ biến dùng mảng khoảng `4n` nút hoặc dạng lặp có `2n` nút.

### 5.1. Bất biến của segment tree

Mỗi nút đại diện cho một đoạn `[left, right)`. Nút lá đại diện cho một phần tử. Nút trong lưu phép gộp kết quả hai con:

\[
tree[v] = combine(tree[2v], tree[2v+1]).
\]

Phép `combine` cần có tính kết hợp để việc chia đoạn theo nhiều cách vẫn cho cùng kết quả:

\[
combine(combine(a,b),c) = combine(a,combine(b,c)).
\]

Ví dụ, phép cộng, min, max và phép nối chuỗi có tính kết hợp. Với tổng, phần tử đơn vị là `0`; với min trên miền số hữu hạn, có thể dùng giá trị dương vô cùng hoặc một giá trị sentinel phù hợp với kiểu dữ liệu. Phải chọn phần tử đơn vị đúng để đoạn rỗng không làm sai kết quả.

### 5.2. Truy vấn và cập nhật

Khi truy vấn `[ql, qr)`:

1. Nếu đoạn nút nằm hoàn toàn ngoài truy vấn, trả về phần tử đơn vị.
2. Nếu đoạn nút nằm hoàn toàn trong truy vấn, trả về giá trị nút.
3. Nếu giao nhau một phần, truy vấn hai con rồi gộp kết quả.

Khi cập nhật điểm `i`, đi từ gốc xuống lá chứa `i`, thay giá trị lá rồi tính lại các nút cha trên đường đi. Chỉ `O(log n)` nút cần thay đổi.

### 5.3. Khi nào dùng lazy propagation?

Nếu cần cập nhật cả một đoạn, ví dụ cộng `x` vào mọi phần tử trong `[l, r)`, cập nhật từng lá sẽ tốn `O(n)`. **Lazy propagation** lưu cập nhật trì hoãn ở nút đại diện cho đoạn lớn. Khi cần đi xuống con, ta đẩy cập nhật xuống để giữ bất biến.

Với segment tree hỗ trợ range add và range sum, một cập nhật đoạn và truy vấn tổng đoạn thường tốn `O(log n)`. Tuy nhiên, lazy propagation cần định nghĩa rõ cách cập nhật ảnh hưởng đến giá trị tổng của đoạn. Cộng `x` cho đoạn dài `len` làm tổng tăng `x * len`. Không thể áp dụng cùng công thức này cho mọi phép gộp; phải suy ra quy tắc cập nhật tương thích với phép gộp.

## 6. Chọn cấu trúc cho truy vấn khoảng

| Nhu cầu | Cấu trúc phù hợp | Xây dựng | Truy vấn đoạn | Cập nhật |
|---|---|---:|---:|---:|
| Dãy tĩnh, tổng đoạn | Tổng tiền tố | `O(n)` | `O(1)` | Thay một điểm thường `O(n)` nếu dựng lại |
| Nhiều cập nhật cộng điểm, tổng đoạn | Fenwick tree | `O(n log n)` với cách thêm từng phần tử trong ví dụ | `O(log n)` | Cộng một điểm `O(log n)` |
| Min/max/tổng với cập nhật điểm | Segment tree | `O(n)` | `O(log n)` | `O(log n)` |
| Cập nhật đoạn và truy vấn tổng/min/max phù hợp | Segment tree có lazy propagation | `O(n)` | Thường `O(log n)` | Thường `O(log n)` |
| Dữ liệu tĩnh, truy vấn min/max nhiều | Sparse table | `O(n log n)` | `O(1)` cho phép gộp idempotent như min/max | Không phù hợp cập nhật điểm |
| Truy vấn trạng thái cũ sau nhiều cập nhật | Persistent segment tree hoặc cấu trúc persistent tương ứng | Tùy cấu trúc | Thường `O(log n)` | Tạo phiên bản mới, thường `O(log n)` nút mới cho cập nhật điểm |

Không chọn cấu trúc chỉ dựa trên một thao tác. Hãy ước lượng số lần xây dựng, truy vấn, cập nhật, số phiên bản cần giữ và giới hạn bộ nhớ. Nếu chỉ có vài truy vấn trên dãy nhỏ, quét trực tiếp `O(n)` có thể đơn giản và nhanh hơn cấu trúc phức tạp.

## 7. Phiên bản dữ liệu lịch sử

Trong nhiều bài toán, ta không chỉ cần trạng thái hiện tại mà còn cần hỏi dữ liệu ở thời điểm trước. Ví dụ:

- Tổng doanh thu từ ngày `l` đến `r` tại cuối ngày thứ `t`.
- Số lượng phần tử nhỏ hơn `x` trong mảng sau lần cập nhật thứ `k`.
- Trạng thái bảng điểm trước một lần sửa.
- Dữ liệu của nhánh thử nghiệm được tạo từ một phiên bản gốc.

Một cách đơn giản là sao chép toàn bộ mảng cho mỗi phiên bản. Nếu có `q` cập nhật trên `n` phần tử, cách này có thể cần `O(nq)` bộ nhớ. **Persistent data structure** giữ lại các phiên bản cũ bằng cách chia sẻ phần cấu trúc không thay đổi và chỉ tạo nút mới trên vùng bị ảnh hưởng.

### 7.1. Ý tưởng path copying

Với segment tree, một cập nhật điểm chỉ ảnh hưởng đến các nút trên đường từ gốc đến lá tương ứng. Persistent segment tree tạo bản sao các nút trên đường đó, còn các cây con không đổi được chia sẻ với phiên bản trước.

Giả sử `root[k]` là gốc của phiên bản `k`. Khi cập nhật vị trí `i` từ phiên bản `k`, ta tạo một gốc mới `root[k+1]`. Gốc cũ vẫn trỏ đến cây cũ và không bị sửa đổi. Do chiều cao cây là `O(log n)`, một cập nhật tạo `O(log n)` nút mới.

```mermaid
flowchart TD
    R0[Root phiên bản 0] --> A0[Nút trái cũ]
    R0 --> B0[Nút phải cũ]
    R1[Root phiên bản 1] --> A1[Nút trái mới]
    R1 --> B0
    A1 --> C1[Nhánh có cập nhật]
    A1 --> D0[Nhánh con không đổi]
```

Sơ đồ minh họa nguyên tắc chia sẻ: phiên bản mới có đường dẫn mới đến phần được cập nhật, còn nhánh không đổi vẫn dùng chung nút với phiên bản cũ. Trong triển khai thực tế, cần bảo đảm các nút đã tạo không bị sửa tại chỗ sau khi được nhiều phiên bản cùng tham chiếu.

### 7.2. Cài đặt persistent segment tree cho tổng đoạn

Ví dụ Python dưới đây dùng nút bất biến về mặt logic. Mỗi lần cập nhật tạo các nút mới trên đường đi; các nút ở nhánh không đổi được tái sử dụng.

```python
class Node:
    __slots__ = ("total", "left", "right")

    def __init__(self, total, left=None, right=None):
        self.total = total
        self.left = left
        self.right = right


def build(values, left, right):
    if right - left == 1:
        return Node(values[left])
    mid = (left + right) // 2
    a = build(values, left, mid)
    b = build(values, mid, right)
    return Node(a.total + b.total, a, b)


def update(node, left, right, index, value):
    if right - left == 1:
        return Node(value)
    mid = (left + right) // 2
    if index < mid:
        new_left = update(node.left, left, mid, index, value)
        return Node(new_left.total + node.right.total,
                    new_left, node.right)
    new_right = update(node.right, mid, right, index, value)
    return Node(node.left.total + new_right.total,
                node.left, new_right)


def range_sum(node, left, right, ql, qr):
    if qr <= left or right <= ql:
        return 0
    if ql <= left and right <= qr:
        return node.total
    mid = (left + right) // 2
    return (
        range_sum(node.left, left, mid, ql, qr)
        + range_sum(node.right, mid, right, ql, qr)
    )


values = [4, 2, 7, 1, 3]
root0 = build(values, 0, len(values))
root1 = update(root0, 0, len(values), 2, 12)

assert range_sum(root0, 0, 5, 1, 4) == 10
assert range_sum(root1, 0, 5, 1, 4) == 15
assert range_sum(root0, 0, 5, 0, 5) == 17
assert range_sum(root1, 0, 5, 0, 5) == 22
```

Mã giả định dãy không rỗng khi gọi `build`; với `n == 0`, cần biểu diễn phiên bản rỗng riêng hoặc dùng một sentinel root. `update` giả định `0 <= index < n`, còn `range_sum` giả định `0 <= ql <= qr <= n`. API hoàn chỉnh phải kiểm tra các điều kiện này trước khi đi xuống cây.

Mỗi phiên bản được đại diện bằng một root. Ta có thể lưu `roots = [root0, root1, ...]`; truy vấn phiên bản `k` bằng `roots[k]` mà không khôi phục dữ liệu. Nếu một phiên bản mới được tạo từ phiên bản cũ bất kỳ, các phiên bản tạo thành một đồ thị phiên bản (thường là cây hoặc DAG chia sẻ nút), không nhất thiết chỉ là một chuỗi tuyến tính.

### 7.3. Chi phí của persistent segment tree

Với `n` phần tử ban đầu và `q` cập nhật điểm:

- Xây dựng phiên bản đầu: `O(n)` nút và `O(n)` thời gian.
- Mỗi cập nhật: tạo `O(log n)` nút mới, thời gian `O(log n)`.
- Mỗi truy vấn đoạn trên một phiên bản: `O(log n)` đối với tổng hoặc phép gộp phù hợp.
- Bộ nhớ tổng: `O(n + q log n)` nút nếu giữ tất cả phiên bản.

Đây là lợi thế so với sao chép toàn bộ mảng `O(n)` cho mỗi cập nhật. Đổi lại, mỗi nút có con trỏ hoặc tham chiếu đến nút con, việc cấp phát có thể phân mảnh và cần quản lý vòng đời của các nút được nhiều phiên bản chia sẻ.

## 8. Truy vấn lịch sử theo thời điểm

Giả sử có các phiên bản `0, 1, 2, ..., q`, trong đó phiên bản `k` là trạng thái sau `k` cập nhật. Nếu mỗi cập nhật chỉ thay một phần tử, persistent segment tree cho phép:

```text
query(version, left, right)
update(version, index, new_value) -> new_version
```

Ví dụ:

| Phiên bản | Thao tác | Dãy sau thao tác |
|---:|---|---|
| 0 | Khởi tạo | `[4, 2, 7, 1, 3]` |
| 1 | Đặt `A[2] = 12` | `[4, 2, 12, 1, 3]` |
| 2 | Đặt `A[0] = 9` từ phiên bản 1 | `[9, 2, 12, 1, 3]` |

Truy vấn `[1, 4)`:

- Phiên bản 0: `2 + 7 + 1 = 10`.
- Phiên bản 1: `2 + 12 + 1 = 15`.
- Phiên bản 2: `2 + 12 + 1 = 15`.

Phiên bản 2 có thể được tạo từ phiên bản 1, hoặc tạo từ phiên bản 0 với một cập nhật khác. Nếu API cho phép chọn root nguồn, ta có thể tạo nhánh thử nghiệm mà không ảnh hưởng nhánh chính.

### 8.1. Xác định ý nghĩa chỉ số phiên bản

Một lỗi phổ biến là nhầm “phiên bản trước cập nhật thứ `k`” với “phiên bản sau cập nhật thứ `k`”. Hãy quy định rõ:

- `version 0` là trạng thái ban đầu.
- Mỗi cập nhật thành công tạo một phiên bản mới.
- Cập nhật thất bại có tạo phiên bản mới không? Thông thường không.
- Truy vấn nhận chỉ số phiên bản trong miền `0..q` hay ID phiên bản riêng?
- Nếu cập nhật từ một phiên bản cũ, phiên bản mới được thêm vào cuối danh sách hay có ID theo nhánh?

Nếu cập nhật không làm thay đổi giá trị, có thể trả lại root cũ để tránh tạo nút mới, miễn là hợp đồng phiên bản cho phép hai phiên bản cùng chia sẻ hoàn toàn một trạng thái.

## 9. Những cách lưu lịch sử khác

Persistent segment tree không phải lựa chọn duy nhất. Có một số chiến lược khác:

| Cách làm | Khi phù hợp | Chi phí / giới hạn |
|---|---|---|
| Sao chép toàn bộ mảng | Dữ liệu nhỏ, số phiên bản ít, cần đơn giản | Mỗi phiên bản `O(n)` bộ nhớ và thời gian sao chép |
| Snapshot theo lô | Cần khôi phục trạng thái định kỳ, cập nhật giữa snapshot có thể phát lại | Cần lưu log và phát lại thao tác; truy vấn lịch sử có thể tốn thời gian |
| Event log | Cần lưu lịch sử thay đổi, kiểm toán hoặc tái dựng trạng thái | Phải áp dụng log từ snapshot gần nhất; cần thứ tự và định dạng sự kiện ổn định |
| Copy-on-write | Nhiều phiên bản chủ yếu đọc, ít cập nhật | Chia sẻ phần không đổi; cần quản lý tham chiếu và chi phí sao chép khi ghi |
| Persistent tree/vector | Cần truy cập nhiều phiên bản và cập nhật có cấu trúc | Tạo nút mới trên đường thay đổi; tăng chi phí con trỏ và bộ nhớ |
| Rollback / undo log | Chỉ cần quay lui theo một lịch sử thao tác có kiểm soát | Thường hoàn tác theo thứ tự ngược; không thuận tiện truy cập mọi phiên bản độc lập |

**Persistence** và **rollback** khác nhau. Persistent structure cho phép giữ và truy vấn nhiều phiên bản cũ cùng lúc. Rollback thường sửa trạng thái hiện tại bằng cách hoàn tác các thay đổi theo log; sau khi quay lui, các nhánh lịch sử khác có thể không còn được giữ nếu không lưu riêng.

## 10. Thực hành kiểm chứng truy vấn khoảng và phiên bản

Để kiểm tra cấu trúc phức tạp, hãy dùng một mô hình tham chiếu đơn giản. Với mỗi phiên bản, lưu một bản sao mảng trong test; khi cập nhật persistent tree, cập nhật bản sao tương ứng rồi so sánh truy vấn ngẫu nhiên.

### 10.1. Bộ ca kiểm thử tối thiểu

| Nhóm | Đầu vào / thao tác | Điều cần xác nhận |
|---|---|---|
| Dãy rỗng | `n = 0`, truy vấn `[0,0)` | Tổng bằng 0 hoặc API trả trạng thái rỗng theo hợp đồng; không truy cập root null |
| Một phần tử | `n = 1`, truy vấn `[0,1)` | Trả đúng giá trị; cập nhật tạo phiên bản mới đúng |
| Đoạn rỗng | `[k,k)` tại đầu, giữa và cuối | Không lấy phần tử; tổng bằng phần tử đơn vị |
| Toàn dãy | `[0,n)` | Khớp tổng toàn mảng |
| Phần tử đầu/cuối | `[0,1)`, `[n-1,n)` | Không lệch chỉ số |
| Ngoài phạm vi | `l < 0`, `r > n`, `l > r` | Bị từ chối theo hợp đồng |
| Cập nhật điểm | Cập nhật vị trí `0`, `n-1` | Chỉ giá trị ở vị trí đó đổi |
| Cập nhật lặp | Cập nhật cùng vị trí nhiều lần | Phiên bản mới đúng; phiên bản cũ vẫn giữ giá trị cũ |
| Nhánh lịch sử | Tạo hai phiên bản từ cùng một root | Hai nhánh độc lập, không ghi đè nhau |
| Giá trị âm | Dãy có số âm | Tổng tiền tố và segment tree vẫn đúng nếu kiểu số hỗ trợ |
| Số lớn | Giá trị gần giới hạn kiểu | Không tràn số âm thầm; dùng kiểu đủ rộng hoặc kiểm tra tràn |

### 10.2. Đối chiếu với phép tính trực tiếp

Một test đơn giản có thể sinh dãy nhỏ và so sánh mọi truy vấn với `sum(values[left:right])`:

```python
def check_all_ranges(values, range_sum):
    n = len(values)
    for left in range(n + 1):
        for right in range(left, n + 1):
            expected = sum(values[left:right])
            actual = range_sum(left, right)
            assert actual == expected, (left, right, expected, actual)
```

Với persistent structure, chạy kiểm tra trên từng root. Sau mỗi cập nhật, xác nhận root cũ vẫn trả kết quả cũ và root mới khớp mảng tham chiếu mới.

### 10.3. Kiểm tra bất biến

- **Prefix sum:** `P[0] == 0`; `P[i+1] - P[i] == A[i]` nếu giữ mảng gốc để kiểm tra.
- **Fenwick:** mỗi nút lưu tổng đúng của đoạn mà `lowbit(i)` xác định; tổng tiền tố khớp phép cộng trực tiếp.
- **Segment tree:** giá trị nút cha bằng phép gộp hai con; lá khớp dữ liệu hiện tại.
- **Persistent segment tree:** các nút đã được chia sẻ không bị sửa tại chỗ; mỗi root đại diện cho đúng trạng thái; tổng nút mới mỗi cập nhật tỷ lệ với chiều cao cây.

### 10.4. Kiểm thử chuỗi cập nhật ngẫu nhiên

Một quy trình property-based đơn giản:

1. Sinh mảng ban đầu có kích thước nhỏ, gồm cả số âm, số 0 và số trùng.
2. Tạo cấu trúc và một bản sao tham chiếu.
3. Lặp nhiều lần: chọn ngẫu nhiên cập nhật điểm hoặc truy vấn đoạn hợp lệ.
4. Với truy vấn, tính kết quả trực tiếp trên bản sao rồi so sánh.
5. Với cập nhật persistent, chọn ngẫu nhiên một phiên bản cũ làm nguồn, tạo phiên bản mới và lưu bản sao tương ứng.
6. Cuối cùng truy vấn ngẫu nhiên mọi phiên bản đã tạo để xác nhận lịch sử không bị thay đổi.
7. Lưu seed và chuỗi thao tác nếu có lỗi để tái hiện.

Test ngẫu nhiên nên bổ sung các ca cố định cho `n = 0`, `n = 1`, cập nhật đầu/cuối và đoạn rỗng; xác suất sinh ngẫu nhiên có thể không tạo ra những tình huống quan trọng này đủ thường xuyên.

## 11. Phân tích độ phức tạp và giới hạn số học

Gọi `n` là số phần tử, `q` là số cập nhật và `h = O(log n)` là chiều cao cây cân bằng.

| Cấu trúc | Xây dựng | Truy vấn tổng đoạn | Cập nhật điểm | Bộ nhớ |
|---|---:|---:|---:|---:|
| Quét trực tiếp | `O(1)` | `O(n)` | `O(1)` | `O(1)` phụ |
| Prefix sum | `O(n)` | `O(1)` | `O(n)` nếu dựng lại | `O(n)` |
| Fenwick tree | `O(n log n)` trong cách dựng đơn giản ở ví dụ | `O(log n)` | `O(log n)` | `O(n)` |
| Segment tree | `O(n)` | `O(log n)` | `O(log n)` | `O(n)` |
| Persistent segment tree | `O(n)` | `O(log n)` mỗi phiên bản | `O(log n)` nút mới | `O(n + q log n)` nếu giữ mọi phiên bản |

Với dữ liệu có số âm, tổng tiền tố vẫn đúng vì công thức dựa trên phép cộng/trừ. Tuy nhiên, nếu kiểu số có giới hạn, tổng trung gian có thể tràn ngay cả khi kết quả cuối cùng nằm trong miền biểu diễn. Hãy chọn kiểu đủ rộng, kiểm tra tràn hoặc dùng số nguyên độ chính xác tùy ý khi cần.

Độ phức tạp `O(log n)` giả định segment tree cân bằng và phép gộp có chi phí `O(1)`. Nếu mỗi nút lưu một đối tượng lớn hoặc phép gộp tốn `O(k)`, cần nhân thêm chi phí đó. Với persistent tree, số nút mới là `O(log n)` nhưng bộ cấp phát, con trỏ và quản lý vòng đời có thể tạo chi phí thực tế đáng kể.

## 12. Lỗi thường gặp

1. **Lẫn `[l,r]` với `[l,r)`:** làm sai độ dài đoạn và truy vấn sát biên. Chọn một quy ước và dùng nhất quán.
2. **Quên tiền tố có `n + 1` phần tử:** `P[r] - P[l]` chỉ đúng theo định nghĩa này.
3. **Dùng prefix sum cho dữ liệu cập nhật thường xuyên:** một cập nhật điểm có thể buộc thay đổi nhiều tiền tố.
4. **Nhầm chỉ số 0-based và 1-based trong Fenwick:** cập nhật phải bắt đầu tại `index + 1`; truy vấn `[0,r)` bắt đầu tại `i = r`.
5. **Gọi lowbit với chỉ số 0 trong vòng cập nhật:** `i += i & -i` sẽ không tiến lên nếu `i == 0`; chỉ số nội bộ Fenwick phải bắt đầu từ 1.
6. **Dùng hiệu tiền tố cho min/max:** phép trừ không khôi phục min/max của đoạn.
7. **Sai phần tử đơn vị trong segment tree:** đoạn ngoài truy vấn có thể làm sai kết quả nếu identity không phù hợp với phép gộp.
8. **Cập nhật tại chỗ nút persistent:** làm thay đổi phiên bản cũ đang chia sẻ nút.
9. **Nhầm số phiên bản:** không quy định rõ phiên bản trước hay sau cập nhật thứ `k`.
10. **Không kiểm thử nhánh lịch sử:** cập nhật từ root cũ có thể vô tình làm thay đổi nhánh khác nếu chia sẻ nút không đúng.
11. **Không kiểm tra tràn số:** tổng lớn có thể vượt kiểu dữ liệu dù từng phần tử hợp lệ.
12. **Giữ mọi phiên bản mà không tính bộ nhớ:** persistent giảm chi phí sao chép nhưng vẫn tăng `O(log n)` nút mỗi cập nhật.

## 13. Quy trình lựa chọn và thực hành

Khi gặp bài toán truy vấn khoảng, hãy trả lời theo thứ tự:

1. Dữ liệu tĩnh hay có cập nhật? Nếu tĩnh, tổng tiền tố hoặc sparse table có thể đủ.
2. Truy vấn đại lượng nào? Tổng có thể dùng prefix/Fenwick; min/max hoặc phép gộp tổng quát thường cần segment tree.
3. Cập nhật ở một điểm hay cả đoạn? Cập nhật đoạn có thể cần lazy propagation.
4. Có cần hỏi trạng thái lịch sử không? Nếu có, cân nhắc persistent structure, snapshot hoặc event log.
5. Có cần tạo nhánh từ phiên bản cũ không? Nếu có, persistent structure phù hợp hơn rollback tuyến tính.
6. Số phiên bản và giới hạn bộ nhớ là bao nhiêu? Ước lượng số nút mới và chi phí quản lý vòng đời.
7. Quy ước chỉ số, đoạn rỗng, cập nhật lỗi và tràn số đã được định nghĩa chưa?
8. Có mô hình tham chiếu để kiểm tra truy vấn và mọi phiên bản không?

Tiền tố giúp trả lời truy vấn tổng tĩnh rất nhanh; Fenwick cân bằng giữa cập nhật điểm và truy vấn tổng; segment tree hỗ trợ nhiều phép gộp và cập nhật linh hoạt; persistent segment tree giữ các trạng thái lịch sử bằng cách chia sẻ phần không đổi. Chọn cấu trúc theo mẫu truy vấn và cập nhật thực tế, sau đó kiểm chứng bằng các ca biên và mô hình tham chiếu để bảo đảm mọi phiên bản đều giữ đúng bất biến.
