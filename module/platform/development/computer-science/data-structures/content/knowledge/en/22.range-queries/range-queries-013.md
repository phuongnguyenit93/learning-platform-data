# Lan truyền lười (lazy propagation) cho cập nhật đoạn

Một mảng có thể cần hỗ trợ hai thao tác rất thường gặp: **cộng một giá trị vào mọi phần tử trong một đoạn** và **tính tổng của một đoạn bất kỳ**. Nếu cập nhật trực tiếp từng phần tử, một lần cập nhật có thể tốn thời gian tỷ lệ với độ dài đoạn. Nếu dùng prefix sum tĩnh, truy vấn tổng rất nhanh nhưng một cập nhật lại làm nhiều prefix phía sau thay đổi. **Segment tree kết hợp lazy propagation** giải quyết cả hai yêu cầu trong `O(log n)` cho mỗi thao tác.

Ý tưởng của lazy propagation là trì hoãn việc đẩy cập nhật xuống các nút con. Khi một cập nhật phủ trọn đoạn mà một node quản lý, ta cập nhật ngay thông tin tổng ở node đó và ghi lại một **lazy tag**. Chỉ khi một thao tác sau này cần đi sâu vào một phần của đoạn, tag mới được truyền xuống các con. Nhờ vậy, ta không cần chạm tới từng lá cho mỗi cập nhật đoạn.

Bài thuộc chương **Truy vấn đoạn** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; đồng thời học bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này tập trung vào **lazy propagation cho cập nhật đoạn**, với ví dụ chính là range add và range sum, sau đó mở rộng sang range assignment và cách kết hợp nhiều loại tag.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao segment tree thông thường cần lazy propagation khi cập nhật cả một đoạn.
2. Mô tả bất biến của node: tổng tại node đã phản ánh các cập nhật áp dụng lên toàn đoạn, dù con có thể chưa nhận tag.
3. Phân biệt `apply`, `push` và `pull`.
4. Cài đặt range add và range sum trên đoạn nửa mở `[l, r)`.
5. Giải thích vì sao cập nhật và truy vấn đều có độ phức tạp `O(log n)` với segment tree chuẩn.
6. Kết hợp range assignment và range addition bằng cách soạn thảo (compose) lazy tags đúng thứ tự.
7. Nhận diện các phép cập nhật có thể áp dụng lazy tag đơn giản và các phép cần cấu trúc nâng cao hơn.
8. Xử lý đoạn rỗng, mảng rỗng, số âm và biên chỉ số.
9. So sánh lazy segment tree với prefix sum, difference array và Fenwick tree.
10. Phát hiện các lỗi thường gặp khi đẩy tag, cập nhật tổng hoặc hợp nhất kết quả con.

## 2. Bài toán: cập nhật và truy vấn tổng đoạn

Cho mảng:

```text
A = [2, 1, 3, 4, 5]
```

Ứng dụng cần hỗ trợ:

- `range_add(1, 4, 10)`: cộng `10` vào các phần tử có chỉ số `1`, `2`, `3`.
- `range_sum(0, 5)`: lấy tổng toàn mảng.
- `range_add(2, 5, -2)`: trừ `2` khỏi các phần tử ở đoạn cuối.
- `range_sum(1, 4)`: lấy tổng một đoạn bất kỳ.

Nếu cập nhật trực tiếp:

```text
for i in range(left, right):
    A[i] += delta
```

thì một cập nhật đoạn dài `k` tốn `O(k)`, tối đa `O(n)`. Segment tree thường giải quyết truy vấn tổng đoạn trong `O(log n)`, nhưng nếu mỗi lần range update vẫn đi tới từng lá thì lợi thế đó mất đi. Lazy propagation cho phép lưu cập nhật ở các node đại diện cho đoạn lớn.

## 3. Segment tree quản lý những đoạn nào?

Segment tree là cây nhị phân mà mỗi node quản lý một đoạn liên tiếp của mảng. Bài này dùng quy ước nửa mở:

\[
[l,r)=\{l,l+1,\ldots,r-1\}.
\]

Node quản lý đoạn `[l,r)`:

- Nếu `r-l=1`, node là lá, đại diện cho `A[l]`.
- Nếu `r-l>1`, chia tại `mid=(l+r)//2`.
- Con trái quản lý `[l,mid)`.
- Con phải quản lý `[mid,r)`.

Ví dụ với `n=5`:

```text
                         [0,5)
                       /       \
                  [0,2)         [2,5)
                  /   \         /    \
              [0,1) [1,2)   [2,3)  [3,5)
                                      / \
                                  [3,4) [4,5)
```

Mỗi node lưu tổng các phần tử trong đoạn nó quản lý. Không nhất thiết cây phải có số lá là lũy thừa của hai; cách chia đoạn đệ quy vẫn xử lý được mọi `n`.

## 4. Vì sao cập nhật đoạn cần lazy propagation?

Giả sử node quản lý `[0,8)` và ta muốn cộng `5` vào toàn bộ đoạn đó. Nếu cập nhật từng lá, phải chạm tám phần tử. Nhưng node cha đã lưu tổng của cả đoạn, nên tổng mới chỉ cần:

\[
\operatorname{sum}'=\operatorname{sum}+5\cdot 8.
\]

Ta có thể cập nhật tổng ở node cha ngay lập tức, rồi ghi lại rằng mỗi phần tử trong đoạn còn phải nhận thêm `5` khi có thao tác đi xuống các con.

Đó chính là lazy tag:

```text
Node [0,8):
    sum  = sum cũ + 5 * 8
    lazy = 5

Các node con chưa cần cập nhật ngay.
```

Khi một truy vấn hoặc cập nhật sau này chỉ chạm `[0,3)`, ta phải đẩy tag `5` xuống hai con trước khi xử lý riêng một nhánh. Nếu không, dữ liệu con sẽ cũ và kết quả có thể sai.

## 5. Bất biến cốt lõi của lazy segment tree

Với bài toán range add/range sum, mỗi node `v` quản lý đoạn `[l,r)` và lưu:

- `sum[v]`: tổng **đúng hiện tại** của mọi phần tử trong `[l,r)`, đã bao gồm tất cả cập nhật được áp dụng lên node.
- `lazy[v]`: lượng cộng đã được phản ánh trong `sum[v]` nhưng chưa được truyền xuống các node con.

Bất biến quan trọng:

**`sum[v]` luôn đúng cho toàn bộ đoạn node quản lý. Tag `lazy[v]` chỉ biểu thị công việc còn chờ truyền xuống con; nó không có nghĩa tổng tại node chưa được cập nhật.**

Nếu node là lá, không có con để truyền tiếp. Nếu node có hai con và chưa có tag chờ, tổng node bằng tổng hai con:

\[
sum[v]=sum[left(v)]+sum[right(v)].
\]

Nếu `lazy[v]` khác `0`, tổng node đã bao gồm phần cộng chờ đó, trong khi tổng hai con có thể chưa bao gồm. Sau khi `push`, các con được cập nhật và tag ở cha được xóa; tổng cha vẫn đúng.

Phân biệt rõ điều này giúp tránh lỗi phổ biến: cập nhật tag nhưng quên cập nhật `sum`, hoặc cập nhật `sum` hai lần khi đẩy tag.

## 6. Ba thao tác nội bộ: apply, push và pull

Lazy propagation thường xoay quanh ba thao tác:

| Thao tác | Vai trò |
|---|---|
| `apply(node, segment, delta)` | Áp dụng cập nhật lên toàn bộ đoạn node quản lý |
| `push(node, segment)` | Truyền tag đang chờ từ node xuống các con |
| `pull(node)` | Tính lại thông tin node từ các con sau khi chúng đã được cập nhật |

### 6.1. Apply

Nếu cộng `delta` cho mọi phần tử trong đoạn dài `len=r-l`, tổng tăng `delta*len`:

\[
\boxed{sum[v]\mathrel{+}=delta\cdot(r-l)}
\]

Đồng thời:

\[
\boxed{lazy[v]\mathrel{+}=delta.}
\]

Không cần duyệt từng phần tử hoặc từng con.

### 6.2. Push

Nếu node có tag `lazy[v]=d` và có hai con:

- Gọi `apply` cho con trái với độ dài đoạn trái.
- Gọi `apply` cho con phải với độ dài đoạn phải.
- Đặt `lazy[v]=0`.

Tag được truyền đúng một lần xuống mỗi con. Tổng của node cha không cần thay đổi vì tổng hai con sau khi nhận tag vẫn bằng tổng đã lưu ở cha.

### 6.3. Pull

Sau khi đệ quy cập nhật một hoặc cả hai con, tính lại:

\[
\boxed{sum[v]=sum[left(v)]+sum[right(v)].}
\]

Chỉ gọi `pull` sau khi các con đã phản ánh đầy đủ cập nhật liên quan. Nếu node vẫn còn tag chưa push, không được tùy tiện ghi đè tổng cha bằng tổng con cũ.

## 7. Mã giả cho apply, push và pull

Với node quản lý `[l,r)`:

```text
APPLY(v, l, r, delta):
    sum[v] += delta * (r - l)
    lazy[v] += delta

PUSH(v, l, r):
    if r - l == 1:
        return

    if lazy[v] == 0:
        return

    mid = (l + r) // 2
    d = lazy[v]

    APPLY(left(v), l, mid, d)
    APPLY(right(v), mid, r, d)

    lazy[v] = 0

PULL(v):
    sum[v] = sum[left(v)] + sum[right(v)]
```

Độ dài đoạn của từng con được truyền riêng vào `APPLY`, vì khi `n` không phải lũy thừa của hai, hai đoạn con có thể có độ dài khác nhau.

## 8. Cập nhật đoạn: range add

Ta muốn cộng `delta` vào mọi phần tử trong đoạn truy vấn `[ql,qr)`.

Tại node quản lý `[l,r)`:

1. Nếu hai đoạn không giao nhau, không làm gì.
2. Nếu `[l,r)` nằm hoàn toàn trong `[ql,qr)`, gọi `apply` rồi dừng ở node này.
3. Nếu chỉ giao một phần, gọi `push` để đồng bộ các con.
4. Đệ quy cập nhật hai con.
5. Gọi `pull` để tính lại tổng node cha.

Mã giả:

```text
RANGE-ADD(v, l, r, ql, qr, delta):
    if qr <= l or r <= ql:
        return

    if ql <= l and r <= qr:
        APPLY(v, l, r, delta)
        return

    PUSH(v, l, r)
    mid = (l + r) // 2

    RANGE-ADD(left(v), l, mid, ql, qr, delta)
    RANGE-ADD(right(v), mid, r, ql, qr, delta)

    PULL(v)
```

Điểm quyết định hiệu quả: khi một node được phủ hoàn toàn, thuật toán dừng ngay tại node đó thay vì tiếp tục xuống từng lá.

## 9. Truy vấn tổng đoạn: range sum

Truy vấn tổng đoạn `[ql,qr)` cũng có ba trường hợp:

1. Không giao: trả `0`, phần tử trung hòa của phép cộng.
2. Được phủ hoàn toàn: trả `sum[v]`.
3. Giao một phần: `push` trước, sau đó cộng kết quả hai con.

Mã giả:

```text
RANGE-SUM(v, l, r, ql, qr):
    if qr <= l or r <= ql:
        return 0

    if ql <= l and r <= qr:
        return sum[v]

    PUSH(v, l, r)
    mid = (l + r) // 2

    left_sum = RANGE-SUM(left(v), l, mid, ql, qr)
    right_sum = RANGE-SUM(right(v), mid, r, ql, qr)

    return left_sum + right_sum
```

Vì `push` đã truyền tag xuống con và xóa tag ở cha nhưng không làm thay đổi tổng cha, không cần `pull` chỉ để trả lời truy vấn. Với tổng đoạn, `push` bảo toàn tổng node.

## 10. Ví dụ từng bước

Cho:

```text
A = [2, 1, 3, 4, 5]
```

Thực hiện `range_add(1, 4, 10)`, tức cộng `10` vào `[1,4)`:

```text
A mới = [2, 11, 13, 14, 5]
Tổng toàn mảng = 45
```

Segment tree không nhất thiết cập nhật ngay từng lá. Một số node con đại diện cho đoạn con được phủ hoàn toàn sẽ nhận tag `+10`; các node con sâu hơn có thể chưa đổi.

Tiếp theo, truy vấn `range_sum(0, 3)`. Nếu node đang giữ tag bao phủ một đoạn lớn hơn, thuật toán phải `push` trước khi đi xuống nhánh giao một phần. Sau khi nhận tag, các tổng con phản ánh giá trị mới và truy vấn trả:

\[
2+11+13=\boxed{26}.
\]

Cuối cùng, `range_add(2, 5, -2)` tạo:

```text
A cuối = [2, 11, 11, 12, 3]
Tổng toàn mảng = 39
sum(1,4) = 11 + 11 + 12 = 34
```

Các kết quả không phụ thuộc việc tag đã được đẩy xuống hết hay chưa. Chúng phụ thuộc vào bất biến: tổng node luôn đúng cho đoạn mà nó quản lý.

## 11. Cài đặt Python: range add và range sum

Đoạn code sau dùng cây đệ quy với đoạn nửa mở `[left,right)`. Mỗi node lưu tổng và một lượng cộng còn chờ:

```python
class LazyRangeSum:
    def __init__(self, values):
        self.n = len(values)
        capacity = max(1, 4 * self.n)
        self.tree = [0] * capacity
        self.lazy = [0] * capacity

        if self.n:
            self._build(1, 0, self.n, values)

    def _build(self, node, left, right, values):
        if right - left == 1:
            self.tree[node] = values[left]
            return

        mid = (left + right) // 2
        self._build(node * 2, left, mid, values)
        self._build(node * 2 + 1, mid, right, values)
        self._pull(node)

    def _apply(self, node, left, right, delta):
        self.tree[node] += delta * (right - left)
        self.lazy[node] += delta

    def _push(self, node, left, right):
        if right - left == 1 or self.lazy[node] == 0:
            return

        mid = (left + right) // 2
        delta = self.lazy[node]
        self._apply(node * 2, left, mid, delta)
        self._apply(node * 2 + 1, mid, right, delta)
        self.lazy[node] = 0

    def _pull(self, node):
        self.tree[node] = (
            self.tree[node * 2] + self.tree[node * 2 + 1]
        )

    def _check_range(self, left, right):
        if not (0 <= left <= right <= self.n):
            raise IndexError("invalid half-open range")

    def range_add(self, left, right, delta):
        self._check_range(left, right)
        if left == right:
            return
        self._range_add(1, 0, self.n, left, right, delta)

    def _range_add(self, node, left, right, ql, qr, delta):
        if qr <= left or right <= ql:
            return

        if ql <= left and right <= qr:
            self._apply(node, left, right, delta)
            return

        self._push(node, left, right)
        mid = (left + right) // 2
        self._range_add(node * 2, left, mid, ql, qr, delta)
        self._range_add(node * 2 + 1, mid, right, ql, qr, delta)
        self._pull(node)

    def range_sum(self, left, right):
        self._check_range(left, right)
        if left == right:
            return 0
        return self._range_sum(1, 0, self.n, left, right)

    def _range_sum(self, node, left, right, ql, qr):
        if qr <= left or right <= ql:
            return 0

        if ql <= left and right <= qr:
            return self.tree[node]

        self._push(node, left, right)
        mid = (left + right) // 2
        return (
            self._range_sum(node * 2, left, mid, ql, qr)
            + self._range_sum(node * 2 + 1, mid, right, ql, qr)
        )

    def total(self):
        return 0 if self.n == 0 else self.tree[1]
```

Các phương thức công khai kiểm tra biên trước khi gọi đệ quy. Mảng rỗng vẫn hỗ trợ truy vấn `[0,0)` trả `0`; cập nhật trên đoạn rỗng là no-op.

## 12. Sử dụng và kiểm tra bằng ví dụ

```python
values = [2, 1, 3, 4, 5]
st = LazyRangeSum(values)

print(st.range_sum(0, 5))  # 15

st.range_add(1, 4, 10)
print(st.range_sum(0, 5))  # 45
print(st.range_sum(0, 3))  # 26

st.range_add(2, 5, -2)
print(st.range_sum(0, 5))  # 39
print(st.range_sum(1, 4))  # 34
print(st.range_sum(2, 2))  # 0
```

Khi kiểm tra cài đặt, nên so sánh với một mảng thường được cập nhật trực tiếp trên các test nhỏ:

```python
values = [2, 1, 3, 4, 5]
st = LazyRangeSum(values)
plain = values[:]

operations = [
    ("add", 1, 4, 10),
    ("add", 2, 5, -2),
    ("add", 0, 2, 3),
]

for kind, left, right, delta in operations:
    st.range_add(left, right, delta)
    for i in range(left, right):
        plain[i] += delta

    for ql in range(len(plain) + 1):
        for qr in range(ql, len(plain) + 1):
            assert st.range_sum(ql, qr) == sum(plain[ql:qr])
```

Đây là cách kiểm tra đối chiếu (differential testing): dùng một mảng làm oracle cho cấu trúc tối ưu trên dữ liệu nhỏ.

## 13. Độ phức tạp của lazy propagation

Với segment tree nhị phân cân bằng trên `n` phần tử:

| Thao tác | Độ phức tạp |
|---|---:|
| Build | `O(n)` |
| Range add | `O(log n)` |
| Range sum | `O(log n)` |
| Bộ nhớ | `O(n)` |

Vì sao range update/query là `O(log n)`?

- Một đoạn liên tiếp có thể được phân rã thành `O(log n)` node chuẩn (canonical segments) trong segment tree.
- Chỉ một số đường biên phải đi sâu qua các mức; mỗi mức có số node biên hằng số.
- Khi node được phủ hoàn toàn, lazy tag cho phép dừng ở đó thay vì đi xuống các lá.
- `apply`, `push` và `pull` đều tốn `O(1)` cho mỗi node.

Nếu bỏ lazy propagation và cập nhật từng lá, range update có thể tốn `O(n)` trong trường hợp xấu.

## 14. Vì sao push trước khi đi xuống một phần?

Giả sử node cha quản lý `[0,8)` có `lazy=5`. Tổng cha đã tăng `5*8`, nhưng hai node con chưa nhận phần cộng:

```text
                [0,8)
              sum đã đúng
              lazy = +5
              /       \
         [0,4)         [4,8)
       sum cũ          sum cũ
```

Nếu truy vấn riêng `[0,2)` mà không push, thuật toán sẽ đọc tổng con cũ và trả kết quả thiếu `5` cho mỗi phần tử của đoạn. Do đó phải push trước khi xử lý một phần của node.

Ngược lại, nếu truy vấn lấy toàn bộ `[0,8)`, có thể trả `sum` ở cha ngay mà không push. Tổng cha đã đúng; truyền tag xuống không cần thiết cho truy vấn đó.

Quy tắc ngắn gọn:

- **Full cover:** dùng thông tin ở node hiện tại.
- **Partial cover:** push trước khi đi sâu.
- **Sau khi cập nhật con:** pull để cập nhật cha.

## 15. Mở rộng: range assignment và range addition

Ngoài cộng một giá trị, ứng dụng có thể cần gán tất cả phần tử trong một đoạn thành `x`:

- `range_add(l,r,d)`: `A[i] ← A[i]+d`.
- `range_assign(l,r,x)`: `A[i] ← x`.

Cả hai đều có thể hỗ trợ bằng lazy propagation cho truy vấn tổng. Nhưng tag không còn là một số cộng đơn lẻ; ta cần biểu diễn và **soạn thảo thứ tự cập nhật**.

Một cách lưu tag:

```text
has_set[v]   // có một phép gán đang chờ hay không
set_value[v] // giá trị cần gán
add_value[v] // lượng cộng đang chờ
```

Ta dùng quy ước: nếu `has_set[v]` là true, `set_value[v]` đã bao gồm mọi phép cộng đến sau phép gán; khi đó `add_value[v]` được giữ bằng `0`.

### Áp dụng phép gán

Với đoạn dài `len`:

\[
sum[v]=x\cdot len.
\]

Đặt:

```text
has_set[v] = true
set_value[v] = x
add_value[v] = 0
```

Phép gán mới ghi đè mọi tag cũ vì tất cả giá trị trong đoạn sẽ trở thành `x`.

### Áp dụng phép cộng

Với lượng cộng `d`:

\[
sum[v]\mathrel{+}=d\cdot len.
\]

Nếu node đang có phép gán chờ, cộng trực tiếp vào giá trị gán:

```text
if has_set[v]:
    set_value[v] += d
else:
    add_value[v] += d
```

Như vậy, `set(5)` rồi `add(3)` tương đương `set(8)`.

## 16. Thứ tự soạn thảo lazy tags

Các cập nhật không giao hoán; đổi thứ tự có thể đổi kết quả:

| Cập nhật theo thứ tự | Kết quả cuối trên mỗi phần tử |
|---|---|
| `add(3)` rồi `add(2)` | Cộng tổng cộng `5` |
| `set(5)` rồi `add(2)` | Gán thành `7` |
| `add(2)` rồi `set(5)` | Gán thành `5` |
| `set(5)` rồi `set(9)` | Gán thành `9` |

Với cách lưu `has_set`, `set_value`, `add_value` ở trên:

- `apply_set(x)` thay thế tag trước đó: bật `has_set`, đặt `set_value=x`, xóa `add_value`.
- `apply_add(d)` tăng `set_value` nếu đã có set; nếu không thì cộng vào `add_value`.
- Khi push, truyền phép set xuống con trước (nếu có), rồi truyền phép add (nếu có), sau đó xóa tag ở cha.

Do quy ước đã gộp phép cộng vào `set_value` khi `has_set=true`, hai loại tag không cần cùng tồn tại ở một node trong cách cài đặt này. Nếu dùng một biểu diễn khác cho phép cả hai tag cùng chờ, thứ tự push phải giữ nguyên thứ tự hàm hợp thành.

## 17. Cài đặt tag cho range assign + range add + range sum

Phần mở rộng dưới đây cho thấy cách quản lý tag; cấu trúc cây và quy tắc chia đoạn giống ví dụ trước:

```text
APPLY-SET(v, l, r, x):
    sum[v] = x * (r - l)
    has_set[v] = true
    set_value[v] = x
    add_value[v] = 0

APPLY-ADD(v, l, r, d):
    sum[v] += d * (r - l)
    if has_set[v]:
        set_value[v] += d
    else:
        add_value[v] += d

PUSH(v, l, r):
    if r - l == 1:
        return

    mid = (l + r) // 2

    if has_set[v]:
        APPLY-SET(left(v), l, mid, set_value[v])
        APPLY-SET(right(v), mid, r, set_value[v])
        has_set[v] = false

    if add_value[v] != 0:
        d = add_value[v]
        APPLY-ADD(left(v), l, mid, d)
        APPLY-ADD(right(v), mid, r, d)
        add_value[v] = 0
```

`range_assign` có cấu trúc đệ quy giống `range_add`: nếu full cover thì gọi `APPLY-SET`; nếu partial cover thì `PUSH`, đệ quy hai con và `PULL`. Truy vấn tổng cũng push khi cần đi xuống một phần.

## 18. Nhìn lazy tag như một phép biến đổi

Một cách tư duy tổng quát là xem cập nhật trên từng phần tử như hàm:

\[
f(x)=a x+b.
\]

Với tổng của đoạn dài `len`:

\[
\boxed{sum'=a\cdot sum+b\cdot len.}
\]

Các thao tác:

- Cộng `d`: `a=1`, `b=d`.
- Gán `x`: `a=0`, `b=x`.
- Nhân với `c`: `a=c`, `b=0`.

Nếu tag cũ là `f(x)=a_f x+b_f` và tag mới được áp dụng sau là `g(x)=a_g x+b_g`, tag hợp thành là:

\[
g(f(x))=(a_g a_f)x+(a_g b_f+b_g).
\]

Thứ tự hợp thành rất quan trọng: tag mới được áp dụng sau phải nằm bên ngoài hàm cũ. Đây là cách tổng quát để thiết kế lazy propagation cho các phép cập nhật affine khi kiểu dữ liệu và phép gộp cho phép.

Không phải mọi phép cập nhật đều có thể biểu diễn bằng một tag hằng kích thước. Cần xác định đủ thông tin để cập nhật aggregate ở node và hợp thành tag một cách chính xác.

## 19. Những truy vấn khác: range minimum và range maximum

Lazy propagation không chỉ dành cho tổng. Với node lưu minimum:

- Cộng `d` cho mọi phần tử trong đoạn làm `min` tăng đúng `d`.
- Tag cộng vẫn có thể được lưu và đẩy xuống theo cách tương tự.

Với node lưu maximum, phép cộng đoạn cũng làm `max` tăng `d`.

Tuy nhiên, phải chọn aggregate và công thức `apply` tương ứng:

| Aggregate | Range add tác động thế nào? |
|---|---|
| Sum | `sum += d * len` |
| Minimum | `min += d` |
| Maximum | `max += d` |

Nếu node lưu nhiều thông tin (ví dụ cả sum, min, max), `apply` phải cập nhật tất cả trường theo đúng công thức.

## 20. Không phải mọi range update đều dùng lazy tag đơn giản

Ví dụ, muốn **chặn trên** mọi phần tử trong đoạn:

\[
A[i]\leftarrow\min(A[i],x)
\]

nếu node chỉ lưu tổng và độ dài, ta không thể tính tổng mới chỉ từ `sum`, `len` và `x`. Hai đoạn có cùng tổng nhưng phân bố giá trị khác nhau có thể cho tổng sau `chmin` khác nhau.

Một kỹ thuật nâng cao như **Segment Tree Beats** cần lưu thêm thông tin (chẳng hạn maximum, second maximum và số lần xuất hiện maximum) cùng điều kiện để áp dụng cập nhật nhanh ở node. Khi điều kiện không đủ, thuật toán phải đi sâu hơn.

Trước khi thiết kế lazy tag, hãy hỏi:

1. Có thể tính aggregate mới từ aggregate cũ, độ dài đoạn và tag không?
2. Có thể hợp thành hai tag thành một tag có kích thước hằng số không?
3. Khi push, có thể truyền tag xuống mỗi con mà giữ đúng ý nghĩa không?

Nếu câu trả lời là không, cần thêm metadata hoặc chọn cấu trúc khác.

## 21. Đoạn nửa mở, biên và mảng rỗng

Bài dùng đoạn `[l,r)` và yêu cầu:

\[
0\le l\le r\le n.
\]

Các trường hợp:

- `[0,n)`: toàn mảng.
- `[i,i+1)`: một phần tử.
- `[i,i)`: đoạn rỗng.
- `[0,0)`: đoạn rỗng ở đầu.
- `[n,n)`: đoạn rỗng ở cuối.

Với đoạn rỗng:

- `range_add(l,l,d)` không thay đổi dữ liệu.
- `range_sum(l,l)` trả `0`.

Mảng rỗng có `n=0`, không xây node gốc có ý nghĩa; API có thể định nghĩa `sum(0,0)=0` và update `[0,0)` là no-op. Không gọi hàm đệ quy trên một đoạn không có độ dài.

Nếu đề bài dùng chỉ số 1-based hoặc đoạn đóng, hãy chuyển đổi ở biên API. Ví dụ đoạn đóng `[L,R]` tương ứng đoạn nửa mở `[L,R+1)` sau khi chuyển về 0-based.

## 22. So sánh với prefix sum, difference array và Fenwick tree

| Cấu trúc | Truy vấn tổng đoạn | Cập nhật cộng đoạn | Mô hình phù hợp |
|---|---:|---:|---|
| Prefix sum tĩnh | `O(1)` | `O(n)` để sửa chỉ mục trong trường hợp xấu | Dữ liệu không đổi |
| Difference array | Không phải truy vấn động trực tiếp | `O(1)` cho mỗi cập nhật đoạn nếu chỉ cần dựng mảng cuối cùng | Nhiều cập nhật offline, đọc kết quả sau cùng |
| Fenwick tree đơn | `O(log n)` cho prefix/range sum | Hỗ trợ cập nhật điểm `O(log n)` | Tổng prefix và cập nhật điểm |
| Hai Fenwick tree | `O(log n)` | `O(log n)` cho range add + range sum | Cập nhật cộng đoạn, truy vấn tổng |
| Lazy segment tree | `O(log n)` | `O(log n)` cho nhiều phép cập nhật đoạn có tag phù hợp | Truy vấn và cập nhật đoạn linh hoạt |

Nếu chỉ có cập nhật đoạn offline và cuối cùng mới cần mảng kết quả, difference array thường đơn giản hơn. Nếu cần cả range add và range sum trực tuyến, hai Fenwick tree hoặc lazy segment tree đều có thể phù hợp. Lazy segment tree linh hoạt hơn khi aggregate và tag phức tạp.

## 23. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách đúng |
|---|---|---|
| Ghi tag nhưng không cập nhật sum | Node cha trả tổng cũ | `apply` phải cập nhật aggregate ngay |
| Cập nhật sum nhưng quên lưu tag | Lần đi xuống sau làm mất cập nhật ở con | Lưu lượng cập nhật chưa truyền |
| Partial update không push | Con dùng dữ liệu cũ | Push trước khi đệ quy |
| Partial query không push | Truy vấn đọc aggregate con cũ | Push trước khi đọc một phần |
| Full cover vẫn đi xuống từng lá | Mất hiệu quả `O(log n)` | Apply tag tại node phủ trọn |
| Quên pull sau khi cập nhật con | Tổng cha không khớp các con | Pull sau các nhánh update |
| Dùng độ dài đoạn sai | Tổng tăng sai khi apply | Nhân delta với `r-l` |
| Push cùng tag hai lần | Cập nhật bị nhân đôi | Xóa tag ở cha sau khi truyền |
| Pull khi tag cha chưa được push | Ghi đè tổng đúng bằng tổng con cũ | Push trước khi xử lý partial |
| Không xử lý đoạn rỗng | Gọi đệ quy với đoạn độ dài 0 | Trả no-op hoặc 0 ở API |
| Trộn inclusive và half-open | Lệch một phần tử ở biên | Chọn một quy ước xuyên suốt |
| Range set ghi đè sai thứ tự add | Kết quả phụ thuộc sai thứ tự cập nhật | Soạn thảo tag theo thứ tự thời gian |
| Dùng một lazy integer cho cả set và add | Không biểu diễn được phép gán | Dùng tag có trạng thái set hoặc phép biến đổi tổng quát |
| Nghĩ mọi update đều có lazy tag O(1) | Có thể thiếu thông tin để cập nhật aggregate | Kiểm tra khả năng map và compose |

## 24. Bài tập vận dụng

**Bài 1 — Apply.** Node quản lý 6 phần tử có tổng `20`. Cộng `4` cho toàn đoạn. Tổng mới và lazy tag là gì?

**Gợi ý:** Tổng mới `20+4·6=44`; tag cộng chờ là `4`.

**Bài 2 — Query.** Vì sao truy vấn lấy toàn bộ đoạn của một node không cần push tag?

**Gợi ý:** Aggregate ở node đã phản ánh cập nhật trên toàn đoạn; push chỉ cần khi phải đi xuống một phần.

**Bài 3 — Partial query.** Cha có `lazy=3`, con chưa nhận tag. Truy vấn một nửa đoạn con phải làm gì trước?

**Gợi ý:** Push tag xuống cả hai con rồi mới truy vấn nhánh liên quan.

**Bài 4 — Pull.** Sau khi cập nhật con trái và con phải, tổng node cha được tính thế nào?

**Gợi ý:** `sum[parent]=sum[left]+sum[right]`.

**Bài 5 — Độ dài.** Vì sao apply range add phải nhân `delta` với `r-l`?

**Gợi ý:** Có `r-l` phần tử, mỗi phần tử tăng `delta`.

**Bài 6 — Tag order.** `set(5)` rồi `add(2)` tương đương phép nào? Còn `add(2)` rồi `set(5)`?

**Gợi ý:** Lần lượt là `set(7)` và `set(5)`.

**Bài 7 — Mảng tĩnh.** Nếu chỉ có truy vấn tổng và không cập nhật, có nên dùng lazy segment tree?

**Gợi ý:** Thường không; prefix sum đơn giản hơn và trả lời `O(1)`.

**Bài 8 — Offline.** Nếu có nhiều range add nhưng chỉ cần mảng cuối cùng, cấu trúc nào có thể phù hợp?

**Gợi ý:** Difference array.

**Bài 9 — Range minimum.** Khi cộng `d` cho toàn đoạn, minimum thay đổi ra sao?

**Gợi ý:** `min += d`.

**Bài 10 — Chmin.** Vì sao chỉ lưu sum và length không đủ để cập nhật `A[i]=min(A[i],x)`?

**Gợi ý:** Cần biết phân bố giá trị; hai đoạn cùng sum/length có thể cho tổng sau chặn trên khác nhau.

**Bài 11 — Bất biến.** Nêu ý nghĩa của `lazy[v]` trong range add/range sum.

**Gợi ý:** Cập nhật đã phản ánh trong `sum[v]`, nhưng chưa được truyền xuống các node con.

**Bài 12 — Kiểm thử.** Hãy tạo test nhỏ gồm add chồng lấn, add âm, query đoạn rỗng và query toàn mảng; so sánh với mảng thường.

**Gợi ý:** Dùng một mảng làm oracle và kiểm tra mọi `[l,r)` hợp lệ sau từng cập nhật.

## 25. Checklist thiết kế lazy propagation

Trước khi triển khai, hãy xác định:

1. **Aggregate:** node lưu sum, min, max hay thông tin nào?
2. **Interval:** dùng `[l,r)` nhất quán?
3. **Apply:** cập nhật aggregate từ tag và độ dài đoạn bằng công thức nào?
4. **Tag meaning:** tag là cập nhật chưa phản ánh ở node hay đã phản ánh ở node nhưng chưa xuống con?
5. **Push:** thứ tự truyền tag xuống con có đúng?
6. **Compose:** hai cập nhật liên tiếp được hợp thành ra sao?
7. **Pull:** khi nào cần tính lại node cha?
8. **Full cover:** có dừng tại node và lưu tag?
9. **Partial cover:** có push trước khi đi sâu?
10. **Query:** aggregate tại node đã phản ánh mọi cập nhật trên đoạn chưa?
11. **Empty range:** update là no-op và sum trả phần tử trung hòa?
12. **Data type:** tổng và tích `delta × length` có thể tràn không?
13. **Workload:** prefix sum, difference array, Fenwick tree hay lazy segment tree phù hợp?
14. **Update family:** phép cập nhật có thể map aggregate và compose tag trong thời gian hằng số?
15. **Validation:** có đối chiếu với mảng thường trên test nhỏ và nhiều cập nhật chồng lấn?

## 26. Tổng kết

**Lazy propagation giúp segment tree xử lý cập nhật đoạn mà không phải đi tới từng phần tử.** Khi một node được phủ hoàn toàn, ta cập nhật aggregate của node và lưu lazy tag; khi một thao tác cần đi xuống một phần của node, ta push tag xuống con. Sau khi cập nhật con, ta pull để khôi phục aggregate của cha.

Với range add và range sum, node lưu tổng `sum` và lượng cộng chờ `lazy`. Khi cộng `d` cho đoạn dài `len`, tổng tăng `d·len`; tag tăng `d`. Nhờ phân rã đoạn chuẩn của segment tree, build tốn `O(n)`, mỗi range add và range sum tốn `O(log n)`, bộ nhớ `O(n)`.

Khi hỗ trợ cả range assignment và range addition, phải biểu diễn trạng thái tag và hợp thành cập nhật theo đúng thứ tự thời gian: phép gán mới ghi đè trạng thái trước, còn phép cộng sau gán làm tăng giá trị được gán. Với những phép cập nhật phức tạp hơn, cần kiểm tra xem aggregate có thể cập nhật từ thông tin node hiện có hay không. **Bất biến của node, công thức apply và thứ tự push tag** là ba điểm quyết định tính đúng đắn của lazy propagation.
