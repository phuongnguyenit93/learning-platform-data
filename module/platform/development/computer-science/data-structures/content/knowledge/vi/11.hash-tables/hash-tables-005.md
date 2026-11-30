# Va chạm và giải quyết bằng chuỗi liên kết

Giả sử một hệ thống dùng bảng băm (*hash table*) để tra cứu `studentId → score`. Hệ thống tính vị trí bucket từ khóa rồi lưu bản ghi vào mảng. Nhưng nếu hai khóa khác nhau được ánh xạ tới **cùng vị trí**, bản ghi thứ hai sẽ đi đâu? **Không được ghi đè bản ghi thứ nhất**: hiện tượng này gọi là **va chạm băm (*hash collision*)**. Một cách xử lý là cho mỗi ô của mảng chứa **đầu một chuỗi liên kết**, và lưu nhiều cặp khóa–giá trị trong cùng bucket. Kỹ thuật ấy được gọi là **separate chaining** (giải quyết va chạm bằng chuỗi liên kết riêng).

Bài thuộc chương **Bảng băm** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Trong lộ trình xây dựng nền tảng về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị, người học cần hiểu **bất biến, thao tác và độ phức tạp thời gian/bộ nhớ** để chọn cấu trúc phù hợp. Nội dung dưới đây tập trung vào sự hình thành va chạm, cách giữ các khóa cùng bucket trong danh sách liên kết, thao tác tra cứu–chèn–cập nhật–xóa, hệ số tải, mở rộng/rehash và những đánh đổi thực tế.

## 1. Từ khóa tới vị trí bucket

Một bảng băm với `m > 0` bucket thường có hai bước:

1. **Hàm băm `h(k)`** tạo ra một giá trị băm từ khóa `k`.
2. **Hàm nén chỉ số** ánh xạ giá trị băm vào mảng bucket, ví dụ:

\[
\operatorname{bucket}(k)=h(k)\bmod m.
\]

Khi `m = 5` và trong ví dụ đơn giản ta chọn `h(k) = k` với khóa nguyên không âm:

| Khóa `k` | `h(k)` | `h(k) % 5` | Bucket |
| ---: | ---: | ---: | ---: |
| 7 | 7 | 2 | 2 |
| 12 | 12 | 2 | 2 |
| 17 | 17 | 2 | 2 |
| 8 | 8 | 3 | 3 |
| 21 | 21 | 1 | 1 |

Ba khóa `7`, `12`, `17` đều tới bucket `2`. **Chúng không bằng nhau**, nhưng cùng **chỉ số lưu trữ**.

```text
                  h(k) % 5
Khóa 7  ───────────┐
Khóa 12 ───────────┼────────► bucket 2
Khóa 17 ───────────┘
```

Có hai kiểu trùng cần phân biệt:

- **Trùng giá trị băm:** `h(a) == h(b)` với `a != b`.
- **Trùng bucket sau khi nén:** `h(a) % m == h(b) % m`, dù `h(a)` và `h(b)` có thể khác nhau.

Cả hai đều có thể dẫn tới **va chạm bucket**. Một hàm băm trả về số nguyên rất lớn **không thể đảm bảo tránh va chạm** khi số bucket hữu hạn và không gian khóa lớn hơn số bucket (*nguyên lý Dirichlet/pigeonhole*).

### 1.1. Vì sao không thể coi bucket là một phần tử duy nhất?

Nếu cài đặt:

```text
index = hash(key) % m
buckets[index] = (key, value)
```

thì thêm `12` sau `7` sẽ **ghi đè** ô `2`; kết quả tra `7` bị mất dù chưa có thao tác xóa. Đây không còn là ánh xạ đúng. Cần **chính sách xử lý va chạm**: separate chaining, open addressing hoặc cách tổ chức khác. Bài này dùng separate chaining.

### 1.2. Vai trò của so sánh khóa

Trong bucket có thể chứa nhiều khóa **khác nhau**. Khi tìm `k`, không thể chỉ dựa vào chỉ số bucket hay giá trị hash; phải tiếp tục so sánh **khóa thực tế** bằng quy tắc equality đã chọn. Nếu tìm `12` trong bucket `2`, ta không được trả nhầm giá trị của `7`.

Hai khóa được xem là **bằng nhau theo map** không được xuất hiện thành hai entry độc lập; việc `put(k, newValue)` với khóa đã có là **cập nhật** entry đó, không phải thêm bản sao.

## 2. Separate chaining: mảng các đầu danh sách liên kết

Với **separate chaining dùng danh sách liên kết đơn**, mỗi bucket lưu một tham chiếu tới **nút đầu danh sách** hoặc `null` nếu chưa có phần tử. Mỗi nút lưu `key`, `value` và `next`.

```text
    Mảng bucket, m = 5

      ┌───────────────┐
 [0]  │ null          │
      ├───────────────┤
 [1]  │ head ─────────┼──► [21 | v21 | next=null]
      ├───────────────┤
 [2]  │ head ─────────┼──► [17 | v17] ─► [12 | v12] ─► [7 | v7] ─► null
      ├───────────────┤
 [3]  │ head ─────────┼──► [8  | v8  | next=null]
      ├───────────────┤
 [4]  │ null          │
      └───────────────┘
```

Ở bucket `2`, chuỗi `17 → 12 → 7` hình thành nếu lần lượt **thêm mới `7`, `12`, `17` vào đầu danh sách**. Thứ tự nút trong bucket **không quyết định** giá trị ánh xạ; điều cần giữ là mỗi entry đúng bucket và không có khóa trùng.

### 2.1. Các thành phần cần lưu

| Thành phần | Ý nghĩa | Chi phí |
| --- | --- | --- |
| `buckets` | Mảng có `m` con trỏ đầu chuỗi | `O(m)` bộ nhớ |
| `Node.key` | Khóa của entry | Theo kích thước khóa |
| `Node.value` | Giá trị tương ứng | Theo cách lưu giá trị |
| `Node.next` | Liên kết tới nút kế tiếp cùng bucket | Một tham chiếu mỗi nút |
| `size = n` | Tổng **số entry**, không phải số bucket có dữ liệu | `O(1)` metadata |

Toàn bộ cấu trúc có **`n` nút** phân bố trong `m` bucket. Một bucket có thể rỗng hoặc chứa nhiều nút; kích thước chuỗi trong các bucket không cần bằng nhau.

### 2.2. Chuỗi liên kết không phải điều bắt buộc của mọi “chaining”

Thuật ngữ *separate chaining* chỉ ý tưởng mỗi bucket có một **container riêng cho các khóa va chạm**. Container đó có thể là danh sách liên kết, mảng nhỏ hoặc cây cân bằng. Bài này chọn **danh sách liên kết đơn** vì dễ thấy bất biến, thao tác và chi phí; không nên suy ra mọi hash map của một ngôn ngữ đều cài chính xác bằng nút `next`.

## 3. Bất biến của bảng băm dùng chuỗi liên kết

Trước khi viết code, xác định điều phải đúng ở mọi trạng thái hợp lệ.

1. **Dung lượng hợp lệ:** `m = len(buckets) > 0`.
2. **Đúng bucket:** mọi nút `u` nằm trong chuỗi `buckets[i]` đều thỏa `bucket(u.key) == i`.
3. **Không mất nút:** từ đầu mỗi chuỗi có thể duyệt tới mọi entry thuộc bucket ấy.
4. **Không tạo vòng:** chuỗi liên kết đơn của từng bucket phải kết thúc ở `null`.
5. **Khóa duy nhất:** hai nút khác nhau không được chứa khóa được coi là bằng nhau theo quy tắc của map.
6. **Đúng số lượng:** `size` bằng **tổng số nút** trong tất cả chuỗi.
7. **Tra cứu nhất quán:** khóa có mặt khi và chỉ khi tìm được **một nút có khóa bằng khóa tra** trong bucket được hàm băm chỉ định.

Một bất biến bổ sung, quan trọng với mọi hash map, là:

\[
a = b \quad\Longrightarrow\quad h(a) = h(b).
\]

Hai khóa được xem là bằng nhau phải có hash bằng nhau. Chiều ngược lại **không đúng**: `h(a) == h(b)` **không** bắt buộc `a == b`. Khi dùng biểu thức `hash(k) % m`, phép so sánh khóa và hàm băm phải dùng các quy tắc tương thích.

**Khóa không được thay đổi thuộc tính ảnh hưởng tới hash/equality khi đang nằm trong bảng**, trừ khi cấu trúc có cơ chế xóa–tính lại–chèn đúng cách. Nếu hash của khóa đổi, nút cũ có thể nằm ở bucket khác vị trí cần tìm, dù liên kết `next` vẫn tồn tại.

### 3.1. Bất biến của bucket rỗng

Bucket rỗng có `buckets[i] = null`. Điều này **không đồng nghĩa cả bảng rỗng**: nhiều bucket khác vẫn có thể chứa entry. Bảng rỗng khi `size == 0`; nếu bất biến đúng thì tất cả đầu chuỗi đều là `null`.

```text
Bảng m=4, size=0             Bảng m=4, size=2
[0] null                     [0] null
[1] null                     [1] ─► [1] ─► [5] ─► null
[2] null                     [2] null
[3] null                     [3] null
```

Chỉ nhìn `buckets[0] == null` không thể suy ra bảng rỗng. Tương tự, chỉ nhìn `buckets[i] != null` không cho biết bucket chứa **bao nhiêu** entry.

## 4. Tìm kiếm: duyệt chuỗi ở đúng bucket

Với khóa `key`, tính `i = hash(key) % m`, sau đó duyệt `buckets[i]`:

```text
find(key):
    i = bucket(key)
    node = buckets[i]
    while node != null:
        if equals(node.key, key):
            return Present(node.value)
        node = node.next
    return Missing
```

Ví dụ tìm khóa `12` trong bucket `2`:

```text
buckets[2] ─► [17 | v17] ─► [12 | v12] ─► [7 | v7] ─► null
                  ≠12            =12
                                 ▲
                               trả v12
```

Không được kết luận “có khóa” chỉ vì bucket không rỗng; bucket ấy có thể chứa các khóa khác. Và cần phân biệt **thiếu khóa** với **giá trị `None/null` hợp lệ**: nếu một entry có `value = None`, tìm kiếm phải báo `Present(None)`, không phải `Missing`.

Nếu chuỗi bucket có `L` nút, tìm kiếm cần xem tối đa `L` nút; ngoài chi phí tính hash và so sánh khóa, thời gian là **`O(1+L)`**. Khi bucket rỗng, có thể kết luận không có khóa ngay sau khi xem đầu chuỗi.

## 5. Thêm mới và cập nhật giá trị

Để triển khai kiểu **map**, `put(key, value)` cần phân biệt:

- **Khóa chưa có:** thêm **một nút mới** vào bucket tương ứng, `size` tăng 1.
- **Khóa đã có:** cập nhật `node.value` của nút cũ; **không thêm nút**, `size` giữ nguyên.

```text
put(key, value):
    i = bucket(key)
    node = buckets[i]

    while node != null:
        if equals(node.key, key):
            node.value = value
            return UPDATED
        node = node.next

    newNode = Node(key, value, next=buckets[i])
    buckets[i] = newNode
    size = size + 1
    return INSERTED
```

Với danh sách liên kết đơn, **chèn nút đã được cấp phát vào đầu chuỗi** cần số lần gán tham chiếu hằng số. Nhưng nếu yêu cầu **không có khóa trùng**, ta vẫn phải **tìm khóa trước khi chèn**, mất `O(L)` ở bucket có `L` nút. Do đó không được nói mọi lần `put` có kiểm tra trùng đều `O(1)` trường hợp xấu nhất chỉ vì thao tác nối đầu danh sách là `O(1)`.

### 5.1. Ví dụ phân biệt thêm mới và cập nhật

```text
m=5; bucket(7)=bucket(12)=bucket(17)=2

put(7, "A")
bucket[2]: [7:"A"] → null; size=1

put(12, "B")
bucket[2]: [12:"B"] → [7:"A"] → null; size=2

put(17, "C")
bucket[2]: [17:"C"] → [12:"B"] → [7:"A"] → null; size=3

put(12, "B2")
bucket[2]: [17:"C"] → [12:"B2"] → [7:"A"] → null; size=3
```

Thao tác cuối **không** tạo thêm nút `12`, mà chỉ đổi giá trị từ `"B"` sang `"B2"`. Nếu cho phép hai nút khóa `12` cùng tồn tại, `find(12)` có thể trả kết quả phụ thuộc thứ tự duyệt và vi phạm ý nghĩa của map.

## 6. Xóa entry: xử lý đúng đầu, giữa và cuối chuỗi

Muốn xóa khóa `key`, ta tìm trong bucket tương ứng và giữ cả hai tham chiếu:

- `current`: nút đang xét.
- `previous`: nút đứng ngay trước `current`, hoặc `null` nếu đang ở đầu chuỗi.

```text
delete(key):
    i = bucket(key)
    previous = null
    current = buckets[i]

    while current != null:
        if equals(current.key, key):
            if previous == null:
                buckets[i] = current.next
            else:
                previous.next = current.next

            size = size - 1
            tách current khỏi chuỗi; giải phóng nếu phù hợp quyền sở hữu
            return DELETED

        previous = current
        current = current.next

    return MISSING
```

Các trường hợp cần chú ý:

| Trạng thái | Cập nhật liên kết | `size` |
| --- | --- | --- |
| Bucket rỗng | Không sửa | Giữ nguyên |
| Không có khóa cần xóa trong bucket | Không sửa | Giữ nguyên |
| Xóa nút đầu | `buckets[i] = oldHead.next` | Giảm 1 |
| Xóa nút giữa | `previous.next = current.next` | Giảm 1 |
| Xóa nút cuối | `previous.next = null` (nếu không phải đầu) | Giảm 1 |
| Xóa nút duy nhất | `buckets[i] = null` | Giảm 1 |

Ví dụ, trước khi xóa `12`:

```text
buckets[2] → [17] → [12] → [7] → null
              ↑      ↑
           previous current

Sau:       → [17] ────────→ [7] → null
```

Nếu chỉ giải phóng `current` mà không nối lại `previous.next`, danh sách có thể chứa **con trỏ treo** hoặc làm mất các nút phía sau. Nếu đặt nhầm `buckets[i]=current.next` khi xóa nút giữa, các nút trước đó sẽ biến mất khỏi đường duyệt.

## 7. Cài đặt minh họa bằng Python: bảng băm nguyên với linked-list buckets

Ví dụ dưới đây dùng **khóa nguyên `int` thực sự** (không nhận `bool`, dù trong Python `bool` kế thừa `int`) và chỉ số **`key % bucket_count`** để học rõ cơ chế va chạm. Nó không phải hash map tổng quát cho mọi loại khóa, cũng không phải hàm băm phù hợp chống đầu vào đối kháng. Giá trị được phép là **`None`**. Khi hệ số tải vượt `0.75`, bảng tăng gấp đôi số bucket rồi **rehash**.

```python
class _Node:
    def __init__(self, key: int, value, next_node=None):
        self.key = key
        self.value = value
        self.next = next_node


class ChainedHashMap:
    def __init__(self, bucket_count: int = 4):
        if type(bucket_count) is not int or bucket_count <= 0:
            raise ValueError("bucket_count phải là số nguyên dương")
        self._buckets = [None] * bucket_count
        self._size = 0

    def __len__(self):
        return self._size

    @property
    def bucket_count(self):
        return len(self._buckets)

    @property
    def load_factor(self):
        return self._size / self.bucket_count

    def _index(self, key: int):
        if type(key) is not int:
            raise TypeError("ví dụ này chỉ nhận khóa int")
        return key % self.bucket_count

    def find(self, key: int):
        """Trả (found, value) để phân biệt thiếu khóa với Present(None)."""
        index = self._index(key)
        node = self._buckets[index]
        while node is not None:
            if node.key == key:
                return (True, node.value)
            node = node.next
        return (False, None)

    def _rehash(self, new_count: int):
        """Đổi số bucket, di chuyển nút bằng cách nối lại các next."""
        if new_count <= 0:
            raise ValueError("new_count phải dương")
        new_buckets = [None] * new_count

        for old_head in self._buckets:
            node = old_head
            while node is not None:
                next_node = node.next    # Lưu đường đi cũ trước
                new_index = node.key % new_count
                node.next = new_buckets[new_index]
                new_buckets[new_index] = node
                node = next_node

        self._buckets = new_buckets
        # self._size giữ nguyên: không tạo/xóa entry.

    def put(self, key: int, value):
        """True nếu chèn khóa mới; False nếu cập nhật khóa đã có."""
        index = self._index(key)
        node = self._buckets[index]
        while node is not None:
            if node.key == key:
                node.value = value
                return False
            node = node.next

        # Dự trữ thêm bucket trước lần chèn gây vượt ngưỡng 0.75.
        if self._size + 1 > 0.75 * self.bucket_count:
            self._rehash(self.bucket_count * 2)
            index = self._index(key)      # Chỉ số có thể đã đổi!

        self._buckets[index] = _Node(
            key, value, self._buckets[index]
        )
        self._size += 1
        return True

    def delete(self, key: int):
        """Trả (found, old_value); không được nhầm old_value=None."""
        index = self._index(key)
        previous = None
        current = self._buckets[index]

        while current is not None:
            if current.key == key:
                if previous is None:
                    self._buckets[index] = current.next
                else:
                    previous.next = current.next

                self._size -= 1
                current.next = None
                return (True, current.value)

            previous = current
            current = current.next

        return (False, None)

    def buckets_view(self):
        """Chụp dữ liệu để học/kiểm thử, không trả nút nội bộ."""
        result = []
        for head in self._buckets:
            chain = []
            node = head
            while node is not None:
                chain.append((node.key, node.value))
                node = node.next
            result.append(chain)
        return result

    def validate(self):
        """Kiểm tra bất biến: O(m+n); chỉ gọi khi debug/test."""
        seen = set()
        count = 0
        m = self.bucket_count
        assert m > 0

        for index, head in enumerate(self._buckets):
            node = head
            while node is not None:
                assert node.key % m == index
                assert node.key not in seen
                seen.add(node.key)
                count += 1
                assert count <= self._size  # Phát hiện chu trình/lệch size
                node = node.next

        assert count == self._size
        return True
```

### 7.1. Chạy ví dụ có va chạm, khóa trùng và rehash

```python
table = ChainedHashMap(bucket_count=4)

assert table.put(1, "A") is True
assert table.put(5, None) is True
assert table.put(9, "C") is True
assert len(table) == 3
assert table.load_factor == 0.75

# Cả 1, 5, 9 đều ở bucket 1 khi m=4.
assert table.buckets_view()[1] == [
    (9, "C"), (5, None), (1, "A")
]

assert table.find(5) == (True, None)  # Có khóa, giá trị None
assert table.find(13) == (False, None) # Chưa có khóa 13

assert table.put(5, "B") is False     # Cập nhật, không tăng size
assert len(table) == 3
assert table.find(5) == (True, "B")

assert table.put(13, "D") is True    # 4/4 > 0.75: rehash thành m=8
assert table.bucket_count == 8
assert len(table) == 4
assert table.find(1) == (True, "A")
assert table.find(5) == (True, "B")
assert table.find(9) == (True, "C")
assert table.find(13) == (True, "D")

assert table.delete(5) == (True, "B")
assert table.delete(5) == (False, None)
assert table.find(5) == (False, None)
assert table.validate()

# Khóa âm cũng được Python % ánh xạ vào 0..m-1 khi m dương.
assert table.put(-1, "âm") is True
assert table.find(-1) == (True, "âm")
assert table.validate()
```

Trong ví dụ, `put(13, "D")` **không thể dùng chỉ số cũ** sau resize: với `m=4` khóa `13` thuộc bucket `1`, nhưng khi `m=8` nó thuộc bucket `5`. Nên `put` tính lại `index` sau `_rehash`.

### 7.2. Tại sao `_rehash` phải lưu `next_node` trước?

```python
next_node = node.next
node.next = new_buckets[new_index]
new_buckets[new_index] = node
node = next_node
```

Nếu viết lại `node.next` trước khi lưu `next_node`, ta có thể **làm mất đường duyệt tới các nút còn lại của chuỗi cũ**. Đây là quy tắc quan trọng của thao tác tái liên kết danh sách đơn: **lưu tham chiếu tiếp theo trước khi sửa liên kết hiện tại**.

Mã minh họa đã cấp phát **mảng bucket mới trước khi sửa nút cũ**, giúp xử lý đơn giản lỗi cấp phát mảng ban đầu. Nhưng nếu cho phép hàm hash tùy biến, hook của người dùng hoặc đa luồng, rehash có thể gặp ngoại lệ/tranh chấp trong quá trình di chuyển; cần thiết kế riêng mức bảo đảm ngoại lệ và đồng bộ. Không nên coi bản demo là một concurrent hash map.

## 8. Truy vết thủ công một bucket sau các thao tác

Xét `m = 5`, `bucket(k)=k%5`, không resize trong chuỗi ví dụ dưới đây.

| Bước | Thao tác | Chuỗi ở bucket 2 | Tổng `size` |
| ---: | --- | --- | ---: |
| 0 | Khởi tạo | `null` | 0 |
| 1 | `put(7,"A")` | `7:A` | 1 |
| 2 | `put(12,"B")` | `12:B → 7:A` | 2 |
| 3 | `put(17,"C")` | `17:C → 12:B → 7:A` | 3 |
| 4 | `find(12)` | Không đổi; trả `B` | 3 |
| 5 | `put(12,"B2")` | `17:C → 12:B2 → 7:A` | 3 |
| 6 | `delete(12)` | `17:C → 7:A` | 2 |
| 7 | `delete(17)` | `7:A` | 1 |
| 8 | `delete(7)` | `null` | 0 |

Điều này minh họa ba loại xóa: **nút giữa**, **nút đầu** và **nút duy nhất**. Mỗi bước cần thỏa `size` bằng tổng nút và không làm mất entry không liên quan.

**Bài học từ biểu đồ:** `size` của map đếm **khóa duy nhất**; thao tác cập nhật `12` ở bước 5 không thay đổi `size`. Xóa khóa vắng mặt cũng không được giảm `size`.

## 9. Hệ số tải và độ dài chuỗi: `alpha = n/m`

Ký hiệu:

- `n`: số cặp khóa–giá trị đang lưu.
- `m`: số bucket trong mảng.
- `L_i`: số nút trong bucket `i`.

**Hệ số tải** (*load factor*) của separate chaining là:

\[
\alpha = \frac{n}{m}.
\]

Vì `n = \sum_{i=0}^{m-1} L_i`, số nút **trung bình theo bucket** đúng bằng `alpha`. Đây là một **đẳng thức về trung bình số học**, dù các khóa phân bố tốt hay tệ. Nó **không** đảm bảo mọi bucket có đúng `alpha` phần tử.

Ví dụ:

| `n` | `m` | `alpha` | Diễn giải |
| ---: | ---: | ---: | --- |
| 4 | 8 | 0,5 | Trung bình 0,5 nút mỗi bucket |
| 12 | 8 | 1,5 | Trung bình 1,5 nút; **hợp lệ** với separate chaining |
| 80 | 20 | 4 | Trung bình 4 nút, chuỗi thường dài hơn nếu hash phân bố hợp lý |
| 80 | 80 | 1 | Trung bình 1 nút, **không** đồng nghĩa mọi bucket có đúng một nút |

**Separate chaining có thể có `alpha > 1`**, vì mỗi bucket giữ được nhiều nút. Khác với một số sơ đồ open addressing cần ô vật lý trống để chèn, chaining **không bị ràng buộc `n <= m`**. Dù vậy `alpha` lớn thường làm thao tác quét chuỗi tốn nhiều bước hơn.

### 9.1. Kỳ vọng độ dài chuỗi

Nếu mỗi khóa được ánh xạ vào các bucket **gần độc lập và gần đồng đều**, độ dài chuỗi ở bucket một khóa được truy vấn thường cỡ `alpha` trung bình (có các chi tiết khác nhau giữa truy vấn thành công và không thành công).

- **Tìm thất bại:** phải xem các nút trong bucket đích, khoảng `alpha` nút kỳ vọng nếu hash phân bố đều.
- **Tìm thành công:** tìm một nút trong chuỗi của bucket, kỳ vọng vẫn cùng bậc `O(1+alpha)`, nhưng hệ số phụ thuộc thứ tự chèn và phân phối truy vấn.
- **Chèn khóa mới:** nếu đã biết chắc khóa vắng mặt thì nối đầu là `O(1)`; nếu cần dò trùng thì có thêm phí tìm bucket.
- **Xóa khóa:** phải tìm nút cần xóa và nối lại các tham chiếu, nên cùng bậc chi phí dò tìm.

Giả thiết **băm đều** rất quan trọng. Nếu toàn bộ khóa dồn vào một bucket, dù `alpha` có thể ở mức chấp nhận được, chuỗi ấy vẫn có thể dài `n`.

### 9.2. `alpha` thấp không chứng minh bảng an toàn trước va chạm

Giả sử `m=1000`, `n=100`, nên `alpha=0,1`. Nếu các khóa được chọn để đều có `hash(key)%1000=7`, bucket `7` chứa **100 nút** dù có 999 bucket khác rỗng.

Vì thế load factor là **chỉ số sức chứa trung bình**, không phải chứng chỉ mọi tra cứu `O(1)`. Chất lượng hàm băm, tập khóa và chiến lược xử lý đối kháng đều ảnh hưởng thời gian thực tế.

## 10. Độ phức tạp: kỳ vọng so với trường hợp xấu nhất

Đặt `L` là độ dài chuỗi của bucket đang thao tác. Giả sử tính hash, so sánh khóa và cấp phát một nút có chi phí `O(1)` theo mô hình khóa kích thước cố định.

| Thao tác | Với một bucket dài `L` | Kỳ vọng dưới băm đều | Xấu nhất khi va chạm cực đoan |
| --- | --- | --- | --- |
| Tính chỉ số bucket | `O(1)` | `O(1)` | `O(1)` |
| Tìm `find(key)` | `O(1+L)` | `O(1+alpha)` | `O(n)` |
| `put` có kiểm tra khóa trùng | `O(1+L)` + phí resize nếu cần | `O(1+alpha)` khấu hao khi resize hình học | `O(n)` cho quét; resize có thể `O(m+n)` |
| Chèn **đã biết chắc** khóa mới vào đầu | `O(1)` sau khi tính bucket | `O(1)` | `O(1)` không tính resize/cấp phát |
| `delete(key)` | `O(1+L)` | `O(1+alpha)` | `O(n)` |
| Rehash toàn bảng tới `m'` bucket | `O(n+m')` | `O(n+m')` | `O(n+m')` nếu phân phối lại bằng thao tác nối đầu |
| Duyệt mọi entry | `O(m+n)` nếu duyệt toàn bộ mảng bucket | `O(m+n)` | `O(m+n)` |

Nếu duy trì `alpha` không vượt một hằng số bằng resize phù hợp, các thao tác đơn lẻ thường được nói là **kỳ vọng `O(1)`** (và chèn có thể **khấu hao** do đôi khi rehash). Nhưng **không phải worst-case `O(1)`** khi các khóa có thể va chạm hàng loạt.

**Lưu ý về chi phí khóa:** hash một chuỗi dài `s` có thể cần `O(|s|)` tùy API/cache hash; so sánh hai chuỗi dài cũng có thể mất thời gian theo độ dài chuỗi. Bảng ở trên cô lập chi phí xử lý **cấu trúc bucket** bằng giả định hash/equality có chi phí hằng số. Không được tự động đưa kết luận `O(1)` cho mọi khóa kích thước tùy ý.

## 11. Resize và rehash: thay số bucket là phải tính lại chỉ số

Một chính sách phổ biến là tăng mảng bucket khi `alpha` vượt ngưỡng, ví dụ `0,75`, `1` hoặc `2`, tùy thiết kế. **Không có một ngưỡng duy nhất cho mọi thư viện.** Riêng ví dụ Python ở mục 7 dùng `0.75` để có nhiều trường hợp minh họa.

```text
Trước: m=4
bucket(1)=1, bucket(5)=1, bucket(9)=1

[0] null
[1] 9 → 5 → 1 → null
[2] null
[3] null

Sau khi m tăng lên 8:
bucket(1)=1, bucket(5)=5, bucket(9)=1

[0] null
[1] 9 → 1 → null  (thứ tự có thể thay đổi)
[2] null
[3] null
[4] null
[5] 5 → null
[6] null
[7] null
```

Chỉ mở rộng mảng bucket mà **giữ nguyên các chuỗi cũ tại chỉ số cũ** là sai: vì `hash(key) % new_m` có thể khác `hash(key) % old_m`, phép `find` sau resize sẽ đến bucket mới và bỏ lỡ khóa.

### 11.1. Quy trình rehash đúng

1. Cấp phát mảng `newBuckets` gồm `new_m` đầu chuỗi rỗng.
2. Duyệt **tất cả** bucket cũ và mọi nút của từng chuỗi.
3. Với mỗi nút, tính `newIndex = hash(node.key) % new_m`.
4. Gắn nút vào chuỗi `newBuckets[newIndex]`, hoặc tạo bản sao tương đương tùy quản lý bộ nhớ.
5. Khi mọi entry đã được chuyển đúng, thay mảng cũ bằng mảng mới; `size` giữ nguyên.

**Không cần bảo toàn thứ tự nút trong mỗi bucket** nếu hợp đồng map không hứa thứ tự lặp. Tuy nhiên, khi đối tượng/cấu trúc **có quy tắc iteration order**, việc rehash phải tôn trọng quy tắc riêng đó; không suy ra từ ví dụ separate chaining cơ bản.

### 11.2. Vì sao tổng chi phí chèn vẫn có thể thấp?

Nếu số bucket tăng xấp xỉ **gấp đôi** mỗi khi đạt ngưỡng tải cố định, các lần rehash trong một chuỗi `N` lần chèn khóa mới thường xảy ra tại các quy mô tăng theo cấp số nhân. Tổng số nút phải chuyển qua các lần rehash là:

\[
O(1+2+4+\cdots+N)=O(N).
\]

Vì vậy chi phí rehash **khấu hao** mỗi lần chèn là `O(1)` trong mô hình thông thường, nếu chi phí hash, di chuyển nút và cấp phát thích hợp. Điều này **không làm biến mất** chi phí `O(n+m')` của **một lần rehash**; cần quan tâm trong ứng dụng nhạy với độ trễ.

### 11.3. Thời gian và bộ nhớ đỉnh lúc resize

Rehash thường dùng mảng bucket mới có `m'` ô, nên trong thời điểm chuyển đổi có thể tồn tại **cả mảng bucket cũ lẫn mới**. Chi phí bộ nhớ tăng tạm thời khoảng `O(m+m')` cho các con trỏ bucket, ngoài `O(n)` bộ nhớ nút. Nếu di chuyển bằng cách **nối lại nút** như ví dụ, không cần tạo bản sao tất cả payload. Nếu cấu trúc sao chép từng entry, bộ nhớ đỉnh có thể lớn hơn.

Với hệ thống chạy đồng thời, không thể để các luồng khác đi theo bucket đang bị relink mà không có cơ chế đồng bộ. Một số triển khai chuyên dụng dùng khóa, phân vùng, chuyển dần hoặc thuật toán không khóa có chứng minh riêng; đó là yêu cầu cao hơn ví dụ trong bài.

## 12. So sánh separate chaining với open addressing

Va chạm không bắt buộc phải giải bằng danh sách liên kết. **Open addressing** (*địa chỉ mở*) đặt entry trực tiếp trong mảng bucket và tìm ô bằng một **chuỗi thăm dò** như tuyến tính, bậc hai hoặc băm kép.

| Tiêu chí | Separate chaining bằng linked list | Open addressing |
| --- | --- | --- |
| Khi hai khóa cùng bucket | Giữ cả hai trong chuỗi của bucket | Thăm dò ô khác theo quy tắc |
| `alpha=n/m` | Có thể **lớn hơn 1** | Thường phải nhỏ hơn 1 để còn ô trống (trừ biến thể đặc biệt) |
| Xóa | Tháo nút khỏi chuỗi | Cần quản lý tombstone hoặc phục hồi đường dò đúng cách |
| Cấp phát | Có thể cấp phát từng nút | Thường entry nằm ngay trong mảng ô |
| Tính cục bộ bộ nhớ | Nút có thể rải rác, nhiều pointer chasing | Thường thuận lợi hơn cho cache khi thiết kế tốt |
| Kích thước phụ | `O(m+n)`; mỗi nút mang thêm liên kết | Mảng bucket chứa entry và metadata |
| Worst-case tra cứu | Có thể `O(n)` | Cũng có thể `O(n)` |
| Resize | Phân phối lại các entry vào mảng bucket mới | Tái chèn/rehash entry theo chuỗi thăm dò của mảng mới |

Không nên kết luận “chaining luôn nhanh hơn” hoặc “open addressing luôn nhanh hơn”. Kết quả phụ thuộc kích thước khóa/giá trị, phân bố hash, thuật toán dò, tải, số lần xóa, bộ nhớ, cache và triển khai cụ thể.

**Điểm cốt lõi:** separate chaining xử lý collision bằng cách cho **mỗi bucket chứa một collection**, trong bài này là linked list. Open addressing xử lý collision bằng việc **chọn vị trí khác trong cùng mảng**.

## 13. Chọn hàm băm và quy tắc bằng nhau cho khóa

Một bảng băm chỉ đúng nếu các thành phần nhất quán:

```text
key ─► hash(key) ─► bucket index ─► duyệt chain ─► equals(node.key, key)
```

### 13.1. Quy tắc `equal ⇒ same hash`

Nếu `a` và `b` được map coi là bằng nhau nhưng `hash(a)` và `hash(b)` dẫn tới hai bucket khác nhau, `put(a,v)` rồi `find(b)` có thể **không tìm được** entry. Vì vậy:

> Nếu hai khóa bằng nhau theo comparator/equality dùng trong map, hàm hash phải cho cùng kết quả.

Ngược lại, hai khóa có cùng hash vẫn có thể **khác nhau**; đây là lý do luôn phải gọi `equals` trong chuỗi.

### 13.2. Khóa có thể thay đổi và vấn đề vị trí cũ

Trong một số ngôn ngữ, khóa là đối tượng chứa nhiều trường. Nếu thay đổi trường tham gia `hash` hoặc `equals` sau khi thêm vào map, kết quả tra cứu có thể hỏng. Giải pháp phổ biến:

- Dùng khóa **bất biến** (*immutable*), như số nguyên hoặc chuỗi.
- Nếu khóa cần thay đổi, **xóa entry bằng khóa cũ** rồi **chèn lại bằng khóa mới**, dưới cơ chế sở hữu và đồng bộ phù hợp.
- Không tự sửa trực tiếp `node.key` nếu không rehash và xử lý nguy cơ trùng với khóa khác.

### 13.3. Khóa chuỗi Unicode và chuẩn hóa

Hai chuỗi tiếng Việt có thể trông giống nhau nhưng dùng các dãy code point khác nhau, ví dụ một chữ có dấu được dựng sẵn và dạng base + dấu kết hợp. Nếu ứng dụng muốn chúng là **cùng một khóa logic**, hãy áp dụng **cùng chính sách chuẩn hóa Unicode** trước khi thêm và tìm. Không được chuẩn hóa khi tra mà không chuẩn hóa khi ghi hoặc ngược lại. Tương tự, so sánh không phân biệt hoa/thường phải được thiết kế đồng bộ với hàm hash.

Việc sử dụng một hàm hash tốt **không tự giải quyết ngữ nghĩa equality**; ngược lại, equality đúng vẫn không tự đảm bảo phân bố bucket đều.

## 14. An toàn trước đầu vào đối kháng và va chạm có chủ ý

Với khóa thông thường phân bố tốt, average lookup của hash table có thể gần `O(1)`. Nhưng một tác nhân biết hoặc đoán được hàm hash có thể gửi **nhiều khóa khác nhau cùng bucket**. Khi đó chuỗi liên kết dài, thao tác có thể mất `O(n)`, và xử lý `n` lần chèn có kiểm tra trùng vào cùng một bucket có thể thành `O(n^2)` tổng thời gian.

Ví dụ hàm băm minh họa `bucket(k)=k%5` có collision dễ tạo:

```text
0, 5, 10, 15, 20, 25, ...
→ đều vào bucket 0
```

Khi bảng băm nhận khóa từ người dùng không tin cậy, có thể cân nhắc:

- **Hàm băm có seed ngẫu nhiên hoặc băm có khóa bí mật** để khó dự đoán va chạm, tùy môi trường và mô hình đe dọa.
- **Giới hạn độ dài input, số lượng entry, thời gian xử lý** và theo dõi độ dài chain bất thường.
- **Cấu trúc bucket chuyển sang cây cân bằng** khi chuỗi dài theo một ngưỡng thiết kế, với điều kiện so sánh khóa phù hợp; một số thư viện có cơ chế tương tự.
- **Resize** để giảm `alpha` trong trường hợp bình thường, nhưng nhớ: **resize không loại được một tấn công khiến các khóa vẫn va chạm sau nén**.

Một hàm băm dùng cho hash table **không đồng nghĩa hàm băm mật mã**. Hash không dùng để che giấu mật khẩu hoặc xác minh chữ ký; ngược lại, các cơ chế chống hash-flooding nên được chọn theo yêu cầu an ninh thực tế, không dựa vào ví dụ số nguyên `k%m` ở phần học thuật.

## 15. Đánh đổi bộ nhớ, cache và vòng đời nút

Separate chaining có một lợi thế là thao tác chèn/xóa sau khi đã tìm đúng vị trí thường chỉ thay đổi **một vài liên kết**. Tuy nhiên, nó trả phí:

1. **Nhiều cấp phát nhỏ:** mỗi nút có thể là một object riêng; allocator phải quản lý nhiều vùng nhớ.
2. **Chi phí con trỏ:** `next` tăng hằng số bộ nhớ trên mỗi entry, ngoài key/value và metadata object.
3. **Tính cục bộ bộ nhớ kém hơn:** duyệt chain có thể nhảy tới nhiều vị trí RAM, gây cache miss so với mảng entry liền nhau.
4. **Phân mảnh:** các nút cấp phát/xóa nhiều lần có thể làm bố trí bộ nhớ kém thuận lợi.
5. **Tham chiếu và quyền sở hữu:** sau khi xóa, node không còn thuộc bảng; nếu code native giải phóng node rồi dùng lại con trỏ là *use-after-free*. Nếu không giải phóng khi cần, có thể rò rỉ.

Trong Python có garbage collector, sau khi tách node khỏi chain, node có thể tiếp tục sống nếu đối tượng khác còn tham chiếu tới nó. Việc gán `current.next = None` trong `delete` giúp nút bị tách **không giữ cả phần còn lại của chuỗi** nếu nó được tham chiếu bên ngoài. Trong C/C++, phải xác định rõ ai **sở hữu** và giải phóng node; đặt `buckets[i]=null` không tự `delete` các node đã bị mất đường truy cập.

### 15.1. Tổng bộ nhớ

Với `n` entry và `m` bucket:

\[
\operatorname{space}=O(m+n)
\]

chưa tính chi phí nội dung khóa và giá trị nếu chúng có kích thước thay đổi. Giữ `alpha=n/m` gần một hằng số dương theo chính sách resize thường dẫn tới `m=\Theta(n)` (sau giai đoạn khởi tạo và không tính các trường hợp biên nhỏ), nên tổng bộ nhớ có thể diễn đạt `O(n)` theo số entry, nhưng hằng số có thể đáng kể vì mảng bucket và node riêng.

### 15.2. Khi nào có thể chọn container bucket khác?

- **Danh sách liên kết:** thao tác nối/tháo thuận tiện, nhưng pointer chasing.
- **Mảng/vector nhỏ trong bucket:** có thể giảm cấp phát riêng và cải thiện cache; xóa phần tử có thể phải dịch.
- **Cây cân bằng:** phù hợp khi muốn giảm chi phí truy vấn của chuỗi va chạm rất dài xuống gần `O(log L)`, nhưng tăng độ phức tạp triển khai và chi phí so sánh.

Việc chọn container bucket không đổi ý tưởng **mảng bucket + nhiều entry trong cùng bucket**, nhưng ảnh hưởng cả chi phí thời gian, bộ nhớ và bất biến bên trong.

## 16. Ứng dụng thực tế: ánh xạ bài nộp và tập khóa đã xử lý

### 16.1. Lưu trạng thái bài nộp theo ID

Một hệ thống chấm bài có thể duy trì `submissionId → result`:

```text
put(102, None)          # Đã có bài nộp, chưa có kết quả
put(107, 0)             # Đã chấm được 0 điểm
find(102) → Present(None)
find(107) → Present(0)
find(999) → Missing
```

Nếu `102` và `107` trùng bucket, separate chaining phải giữ **cả hai node**. Khi cập nhật `102 → 9`, thao tác `put` cần tìm đúng node `102` trong chain và đổi value, không tạo khóa `102` thứ hai. **Không được gộp Missing với Present(None)** hoặc coi điểm `0` là vắng mặt.

### 16.2. Hash set cũng có thể dùng chaining

Hash set chỉ cần lưu **khóa** chứ không có value riêng:

```text
contains(k): tìm trong chain của bucket(k)
add(k):      nếu chưa có k, thêm node chứa k
remove(k):   nếu có k, tháo node
```

Các bất biến về **đúng bucket, không trùng khóa, không tạo vòng và size bằng tổng node** vẫn được giữ. Khi bài toán chỉ cần đánh dấu đỉnh đã thăm trong BFS/DFS hoặc ID đã xử lý, một **set** thường diễn đạt ý định rõ hơn map `key → True`, trừ khi cần lưu thêm trạng thái đi kèm.

### 16.3. Khi không nên chọn hash table

Nếu cần duyệt khóa theo thứ tự, tìm phần tử nhỏ nhất/lớn nhất hoặc truy vấn khoảng `[a,b]`, **cây tìm kiếm cân bằng** thường thích hợp hơn hash map thuần túy. Nếu dữ liệu có ít phần tử, mảng cặp khóa–giá trị có thể đơn giản và tiết kiệm hơn trong thực tế. Nếu cần thứ tự FIFO/LIFO, hãy dùng queue/stack tương ứng, không ép hash table giải quyết điều mà hợp đồng của nó không hỗ trợ.

## 17. Lỗi thường gặp

1. **Ghi đè `buckets[i]` khi va chạm** mà không giữ liên kết tới nút cũ.
2. **Dùng `hash(k)` như bằng chứng hai khóa bằng nhau**; hash trùng không đồng nghĩa equality trùng.
3. **Không quét chuỗi trước khi chèn** khi map yêu cầu mỗi khóa duy nhất, tạo hai node cùng key.
4. **Tăng `size` khi cập nhật giá trị** của một khóa đã có.
5. **Giảm `size` khi xóa khóa không tồn tại**, khiến size không bằng tổng node.
6. **Xóa đầu nhưng không đổi `buckets[i]`**, làm node đã xóa vẫn là đầu chuỗi.
7. **Xóa giữa nhưng không nối lại `previous.next`**, làm mất các node phía sau.
8. **Rehash chỉ mảng bucket, không tái phân phối nút** theo `new_m`.
9. **Sửa `node.next` trước khi lưu node kế tiếp** khi rehash, khiến mất đường duyệt chuỗi cũ.
10. **Tin rằng `alpha<1` đảm bảo không va chạm** hoặc đảm bảo mọi chain ngắn.
11. **Khẳng định lookup `O(1)` worst-case** mà không nêu giả thiết hash đều hoặc biện pháp giới hạn độ dài bucket.
12. **Dùng khóa có hash/equality thay đổi sau khi chèn**, khiến lookup đi sai bucket.
13. **Nhầm `value=None` với khóa thiếu**, khiến `find` báo sai.
14. **Không xử lý tài nguyên sau delete/clear**, dẫn tới giữ node lâu không cần thiết hoặc rò rỉ bộ nhớ.
15. **Đưa ví dụ `key % m` vào ứng dụng nhận input đối kháng** mà không xem xét hash flooding.
16. **Tự sửa chain từ ngoài lớp hash map**, khiến bất biến nội bộ không còn được bảo vệ.

## 18. Kiểm thử các trường hợp biên

Đừng chỉ kiểm thử những khóa đi vào bucket khác nhau. Bộ kiểm thử tốt phải cố tình tạo **va chạm** rồi kiểm tra từng trường hợp:

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Tìm khóa trên bảng rỗng | `Missing` |
| Tìm khóa vắng mặt trong bucket không rỗng | `Missing`, không trả nhầm node khác |
| Thêm nhiều khóa va chạm | Tất cả tìm lại được với value chính xác |
| Chèn cùng khóa lần hai | Chỉ cập nhật value, `size` không đổi |
| Lưu giá trị `None` | `find` trả `Present(None)`, không phải `Missing` |
| Xóa đầu chain | Đầu bucket đổi sang node kế tiếp |
| Xóa node giữa chain | Các node trước/sau vẫn liên kết đúng |
| Xóa node cuối chain | `next` của node trước trở thành `null` |
| Xóa node duy nhất | Bucket trở lại `null` |
| Xóa khóa không có | Không thay đổi map và `size` |
| Resize ngay khi vượt ngưỡng | Mọi khóa được tìm trong bucket mới, `size` giữ nguyên |
| Khóa nguyên âm | Chỉ số trong `0..m-1` theo modulo của Python |
| Tạo chuỗi collision dài | Không tạo vòng hoặc mất nút; độ trễ tăng có thể đo |

### 18.1. Một kiểm thử va chạm cố định

```python
table = ChainedHashMap(bucket_count=8)
keys = [2, 10, 18, 26, 34]  # Tất cả có k % 8 == 2

for k in keys:
    assert table.put(k, k * 10)
    assert table.validate()

assert len(table) == 5
for k in keys:
    assert table.find(k) == (True, k * 10)

# Xóa một nút giữa chuỗi, rồi xóa các nút còn lại.
assert table.delete(18) == (True, 180)
assert table.validate()

for k in [2, 10, 26, 34]:
    assert table.delete(k)[0] is True
    assert table.validate()

assert len(table) == 0
assert all(chain == [] for chain in table.buckets_view())
```

Thử nghiệm này đặt `size=5`, `m=8`, `alpha=0.625`, nên chưa có rehash vì ngưỡng trong code là `0.75`. Nó kiểm tra đúng các thao tác trên **một chain dài**. Kiểm thử rehash tách riêng giúp phát hiện các lỗi chuyển mảng bucket và sai chỉ số.

### 18.2. Đối chiếu với mô hình tham chiếu

Trong Python, có thể dùng `dict` làm **mô hình oracle** cho bảng băm nguyên:

```text
1. Sinh ngẫu nhiên put(key, value), find(key), delete(key).
2. Cập nhật dict tham chiếu theo cùng quy tắc.
3. Sau mỗi bước so sánh (found, value), size và tất cả khóa.
4. Gọi validate() để kiểm tra đúng bucket, không trùng khóa,
   tổng node = size và không có chu trình.
```

Nên cố ý dùng một tập khóa tạo va chạm theo modulo hiện tại, chèn/cập nhật/xóa `None`, thử số nguyên âm và kích hoạt nhiều lần resize. `validate()` cần quét toàn bộ `m+n` nên chỉ dùng trong test/debug; nếu gọi sau mọi `put` trong production, nó sẽ làm mất lợi ích tra cứu nhanh.

## 19. Bài tập tự luyện

**Bài 1.** Với `m=7`, `h(k)=k`, các khóa `8, 15, 22, 9, 16` đi vào bucket nào? Nếu luôn chèn vào đầu chain, hãy vẽ mảng bucket sau khi thêm theo thứ tự trên.

*Gợi ý:* `8,15,22` đều vào bucket `1`, còn `9,16` vào bucket `2`. Chuỗi ở bucket `1` từ đầu là `22→15→8`; bucket `2` là `16→9`.

**Bài 2.** Bảng trên đã có khóa `15` với value `"B"`. Nếu thực hiện `put(15, "B2")`, `size` và chuỗi có thay đổi số nút không?

*Gợi ý:* `size` không đổi; chỉ cập nhật value của node khóa `15`.

**Bài 3.** Một bucket là `K3 → K2 → K1 → null`. Hãy mô tả cập nhật liên kết khi xóa lần lượt (a) `K3`, (b) `K2` từ trạng thái ban đầu, (c) `K1` từ trạng thái ban đầu, (d) nút duy nhất.

*Gợi ý:* Xóa đầu đổi head; xóa giữa/đuôi nối `previous.next` qua node cần xóa; xóa nút duy nhất đặt head thành `null`.

**Bài 4.** Tính load factor khi `n=18`, `m=6`. Chaining có hợp lệ không? Có kết luận mọi chain dài đúng 3 không?

*Gợi ý:* `alpha=3`, chaining vẫn hợp lệ. Chỉ biết **trung bình** theo bucket, không biết phân bố từng bucket.

**Bài 5.** Với `m=4`, một entry `key=13` nằm ở bucket nào? Nếu rehash sang `m=8`, phải chuyển tới bucket nào? Vì sao chỉ thay kích thước mảng sẽ gây lỗi?

*Gợi ý:* `13%4=1`, `13%8=5`. `find` sau resize sẽ tìm ở bucket `5`, nên entry phải được đưa tới đó.

**Bài 6.** Giả sử `n=100`, `m=1000`, tất cả khóa va chạm vào bucket `7`. Thời gian tìm trong bucket ấy trường hợp xấu nhất là bao nhiêu? Việc tăng `m` có đảm bảo khắc phục không?

*Gợi ý:* `O(n)` vì phải quét tới 100 node. Tăng `m` không đảm bảo khắc phục khi khóa tiếp tục va chạm trong cách nén mới; cần xem hash và mô hình đầu vào.

**Bài 7.** Vì sao cần `old_next = node.next` trước khi relink một node sang `newBuckets` trong quá trình rehash?

*Gợi ý:* Nếu thay `node.next` trước, con trỏ tới phần còn lại của chain cũ có thể mất, khiến một số entry không được chuyển.

**Bài 8.** Thiết kế hàm `find(k)` cho phép lưu `None` làm value. Vì sao trả `None` trực tiếp không đủ?

*Gợi ý:* Vì `Missing` và `Present(None)` phải khác nhau. Dùng `(found, value)` hoặc union `Missing | Present(value)`.

**Bài 9.** So sánh memory locality của linked-list chaining và open addressing khi số lượng phần tử lớn. Không biết trước đặc điểm khóa và số lần xóa, có thể khẳng định cái nào luôn nhanh hơn không?

*Gợi ý:* Linked list có thể gây pointer chasing; open addressing thường đặt dữ liệu gần nhau hơn. Nhưng chi phí collision, deletion, hash, resize và cache phụ thuộc workload; cần benchmark thực tế.

**Bài 10.** Một hệ thống nhận `username` Unicode làm khóa. Hai tên nhìn giống nhau có biểu diễn code point khác nhau. Cần quy định gì trước khi dùng hash map?

*Gợi ý:* Quy tắc chuẩn hóa và equality nhất quán với hash; chính sách chống ký tự đồng hình và xác thực là vấn đề riêng, không tự được giải quyết bởi hash.

## 20. Ghi nhớ trọng tâm

- **Va chạm** xảy ra khi các khóa khác nhau ánh xạ vào **cùng bucket**; không đồng nghĩa các khóa bằng nhau.
- **Separate chaining bằng linked list** lưu **một chuỗi nút ở mỗi bucket**; mỗi nút mang `key`, `value`, `next`.
- **Bất biến chính:** mỗi khóa duy nhất, mọi nút nằm đúng bucket, chuỗi không có vòng, các entry truy cập được và `size` bằng tổng số nút.
- **Tra cứu** vẫn phải so sánh khóa từng node trong bucket; `hash(a)==hash(b)` không bảo đảm `a==b`.
- **Thêm mới** có thể nối đầu `O(1)` sau khi biết khóa vắng mặt, nhưng `put` của map phải tìm khóa trùng trước. **Cập nhật** khóa cũ không tăng `size`.
- **Xóa** cần cập nhật đúng đầu chuỗi hoặc `previous.next`; xóa khóa vắng mặt không được làm đổi cấu trúc.
- **Load factor** `alpha=n/m` là độ dài chain **trung bình theo bucket**; có thể lớn hơn 1 với chaining và không bảo đảm mọi chain đều ngắn.
- Nếu hash phân bố đều và `alpha` được kiểm soát, tìm/chèn/xóa thường có thời gian **kỳ vọng `O(1)`**; trường hợp va chạm cực đoan vẫn có thể tới **`O(n)`**.
- **Rehash** phải tính lại bucket của **mọi entry** theo số bucket mới; một lần rehash có chi phí `O(m'+n)`, nhưng có thể đạt chi phí khấu hao tốt khi tăng dung lượng hình học.
- **Bộ nhớ** của chaining là `O(m+n)` cộng payload; chi phí linked list, cache locality, an toàn khóa và bảo vệ khỏi va chạm đối kháng đều ảnh hưởng lựa chọn.

Khi đánh giá một bảng băm có va chạm, đừng dừng ở câu “hash table có `O(1)`”. Hãy hỏi **hàm băm phân bố khóa như thế nào, một bucket chứa bao nhiêu node, thao tác có phải tìm khóa trùng không, khi nào rehash và chuyện gì xảy ra ở trường hợp xấu nhất**. Chính những câu hỏi ấy giúp chuyển khái niệm hash table thành cấu trúc dữ liệu có bất biến rõ ràng và hiệu năng dự đoán được.
