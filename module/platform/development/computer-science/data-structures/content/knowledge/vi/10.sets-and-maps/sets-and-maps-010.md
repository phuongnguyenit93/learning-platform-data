# Cài đặt tập hợp hoặc ánh xạ bằng mảng, danh sách, bảng băm và cây

Trong học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**, hai kiểu dữ liệu rất phổ biến là **tập hợp (set)** và **ánh xạ (map/dictionary)**. Tập hợp dùng để trả lời câu hỏi “một phần tử có thuộc tập không?”; ánh xạ dùng để trả lời “giá trị nào được gắn với khóa này?”. Cả hai có thể được cài đặt bằng mảng, danh sách liên kết, bảng băm hoặc cây. **Giao diện giống nhau không có nghĩa chi phí thao tác giống nhau.**

Bài thuộc chương **Tập hợp và ánh xạ**, hướng dẫn xây dựng các biểu diễn đó từ các cấu trúc dữ liệu cơ sở, xác định bất biến cần bảo toàn và so sánh độ phức tạp thời gian/bộ nhớ. Nội dung cũng liên hệ với mảng động, stack, queue, heap và đồ thị: chọn cấu trúc lưu trữ đúng giúp các thuật toán sử dụng chúng đạt yêu cầu về hiệu năng và tính đúng.

## 1. Trước hết, phân biệt ADT và cách cài đặt

**Kiểu dữ liệu trừu tượng (ADT — Abstract Data Type)** mô tả những thao tác và kết quả mà người sử dụng có quyền yêu cầu. Nó **không** bắt buộc bên trong phải chứa mảng hay con trỏ.

### 1.1. Set — tập hợp các phần tử không trùng

Một set chứa các phần tử **phân biệt theo quan hệ bằng nhau** của kiểu dữ liệu. Một giao diện tối thiểu gồm:

| Thao tác | Ý nghĩa |
|---|---|
| `add(x)` | Đảm bảo `x` thuộc tập. Nếu đã có phần tử bằng `x`, không tạo bản trùng. |
| `contains(x)` | Trả lời có phần tử bằng `x` trong tập hay không. |
| `remove(x)` | Xóa `x` nếu có; API cần quy định cách xử lý nếu không có. |
| `size()` | Trả số phần tử phân biệt. |
| `iterate()` | Duyệt các phần tử, theo quy tắc thứ tự mà API cam kết (nếu có). |

Ví dụ:

```text
add(7), add(2), add(7), add(5)

Nội dung logic của set = {2, 5, 7}
size = 3
contains(7) = true
contains(9) = false
```

Set **không phải** multiset (*bag*). Trong multiset, một giá trị có thể có số lần xuất hiện lớn hơn một; bài này dùng ngữ nghĩa **không lưu bản trùng**.

### 1.2. Map — ánh xạ khóa duy nhất tới giá trị

Map lưu các cặp `(key, value)` với điều kiện **mỗi khóa chỉ ánh xạ tới một giá trị tại một thời điểm**.

| Thao tác | Ý nghĩa |
|---|---|
| `put(k, v)` / `set(k, v)` | Nếu khóa `k` đã có, cập nhật giá trị; nếu chưa có, thêm cặp mới. |
| `get(k)` | Đọc giá trị ứng với `k`; API phải xác định hành vi nếu thiếu khóa. |
| `contains_key(k)` | Kiểm tra một khóa có tồn tại. |
| `remove(k)` | Xóa cặp có khóa `k`. |
| `items()` / `keys()` | Duyệt các cặp/khóa. |

Ví dụ:

```text
put("A", 10)
put("B", 20)
put("A", 30)

Map hiện tại:
"A" → 30
"B" → 20

size = 2, không phải 3.
```

Giá trị có thể trùng nhau, nhưng **khóa phải duy nhất**. Một map hoàn toàn có thể chứa `{"A": 10, "B": 10}`.

### 1.3. Có thể xây set từ map và ngược lại?

Một cách thông dụng để tạo set là dùng map mà **khóa chính là phần tử set**, còn giá trị chỉ là một dấu hiện diện:

```text
Set.add(x)         ↔ Map.put(x, PRESENT)
Set.contains(x)    ↔ Map.contains_key(x)
Set.remove(x)      ↔ Map.remove(x)
```

Ví dụ Python:

```python
class SetFromMap:
    def __init__(self):
        self._data = {}

    def add(self, item):
        self._data[item] = True

    def contains(self, item):
        return item in self._data

    def discard(self, item):
        self._data.pop(item, None)

    def __len__(self):
        return len(self._data)


s = SetFromMap()
s.add("red")
s.add("red")
s.add("blue")

assert len(s) == 2
assert s.contains("red")
```

Đây là ví dụ **dựa trên map của Python**, không phải một cài đặt hash table từ đầu. Nó cho thấy **ADT set** có thể được biểu diễn bằng **ADT map**. Ngược lại, nếu cần map với nhiều giá trị khác nhau, một set đơn thuần không cung cấp ánh xạ khóa → giá trị; cần lưu cặp và định nghĩa logic tìm theo khóa.

## 2. Bất biến chung: bình đẳng khóa và không trùng

Dù dùng mảng hay cây, một set/map đúng phải duy trì:

1. **Tính duy nhất:** mỗi phần tử set hoặc mỗi khóa map chỉ xuất hiện một lần theo quan hệ bằng nhau của cấu trúc.
2. **Tính nhất quán của truy vấn:** sau `put(k,v)`, `get(k)` trả `v`, trừ khi có thao tác cập nhật/xóa tương ứng.
3. **Tính đúng của kích thước:** thêm một khóa đã tồn tại không tăng `size`; xóa khóa không tồn tại không làm giảm `size`.
4. **Tính đúng của biểu diễn:** những chỉ số, liên kết, bucket hay cạnh cây phải thỏa quy tắc riêng của cấu trúc.
5. **Quy tắc bình đẳng ổn định:** cách xác định “hai khóa giống nhau” phải phù hợp với phép tìm đang sử dụng.

### 2.1. Ba kiểu quan hệ dùng để nhận diện khóa

- **Tìm tuyến tính:** chỉ cần một quan hệ bằng nhau `==` phù hợp.
- **Tìm nhị phân hoặc BST:** cần **thứ tự so sánh nhất quán**; hai khóa được coi tương đương khi bộ so sánh xác định chúng bằng nhau theo đặc tả.
- **Bảng băm:** cần **hàm băm** và quan hệ bằng nhau nhất quán: nếu `a == b` thì bắt buộc `hash(a) == hash(b)`. Chiều ngược lại không cần đúng; hai khóa khác nhau có thể cùng hash.

Trong Python, các khóa của `dict` và phần tử của `set` thông thường phải **hashable**. `list` không thể dùng trực tiếp làm khóa `dict`, vì nó khả biến và không hashable; `tuple` chỉ hashable khi các phần tử liên quan cũng hashable.

**Không nên sửa dữ liệu quyết định hash hoặc equality của một khóa trong khi nó đang nằm trong bảng băm.** Với cây tìm kiếm, không nên sửa tùy ý trường quyết định thứ tự sắp xếp khi nút còn nằm trong cây. Cả hai có thể làm hỏng khả năng tìm kiếm dù object vẫn đang được tham chiếu ở đâu đó.

## 3. Cài đặt bằng mảng không sắp xếp

Cách đơn giản nhất để cài map là lưu danh sách các cặp `(key, value)`. Không có thứ tự sắp xếp theo khóa.

```text
Chỉ số:     0           1           2
         ┌─────────┬─────────┬─────────┐
entries: │ A → 10  │ C → 30  │ B → 20  │
         └─────────┴─────────┴─────────┘
```

Để tìm `"B"`, ta duyệt từ đầu, so sánh khóa trong từng phần tử. Nếu muốn thêm `"D"`, trước tiên phải bảo đảm **chưa có khóa "D"** rồi mới thêm cặp mới.

### 3.1. Tại sao `put` không mặc nhiên O(1)?

Một mảng động có `append` O(1) khấu hao trong mô hình tăng capacity theo hệ số. Nhưng map không thể chỉ thêm cặp mới một cách mù quáng: nếu đã tồn tại khóa đó, phải **cập nhật** thay vì tạo bản sao.

Khi không có chỉ mục phụ, kiểm tra xem khóa đã có hay chưa thường mất **O(n)**. Vì vậy, thao tác `put` đầy đủ tốn O(n) trong trường hợp xấu nhất, kể cả khi lần ghi cuối là O(1) khấu hao.

Cần tách:

- **Thêm cặp với cam kết khóa chưa tồn tại:** O(1) khấu hao để append vào mảng động.
- **`put` tổng quát bảo toàn khóa duy nhất:** O(n) vì phải tìm trước.
- **`get` và `contains_key`:** O(n) khi chưa sắp.
- **`remove` theo khóa:** O(n) để tìm, rồi tùy cách xóa mà có thể cần dịch phần tử.

### 3.2. Có thể xóa nhanh bằng phần tử cuối

Nếu map **không cam kết thứ tự duyệt**, sau khi đã tìm chỉ số `i` của cặp cần xóa, ta có thể đưa cặp cuối vào `i` và xóa ô cuối. Phần xóa đã biết vị trí tốn O(1) trong mảng động; tìm khóa vẫn O(n).

Nếu map phải giữ **thứ tự chèn**, cách swap-with-last sẽ phá quy tắc. Lúc đó xóa tại vị trí `i` thường phải dịch các cặp đứng sau: O(n).

### 3.3. Cài đặt hoàn chỉnh bằng Python

```python
class UnsortedArrayMap:
    """Map trên mảng động không sắp; không cam kết thứ tự duyệt."""

    def __init__(self):
        self._entries = []

    def _index_of(self, key):
        for i, (existing, _) in enumerate(self._entries):
            if existing == key:
                return i
        return -1

    def put(self, key, value):
        i = self._index_of(key)
        if i == -1:
            self._entries.append((key, value))
        else:
            self._entries[i] = (key, value)

    def get(self, key):
        i = self._index_of(key)
        if i == -1:
            raise KeyError(key)
        return self._entries[i][1]

    def contains_key(self, key):
        return self._index_of(key) != -1

    def remove(self, key):
        i = self._index_of(key)
        if i == -1:
            raise KeyError(key)
        old = self._entries[i][1]
        self._entries[i] = self._entries[-1]
        self._entries.pop()
        return old

    def __len__(self):
        return len(self._entries)

    def items(self):
        return iter(self._entries)


m = UnsortedArrayMap()
m.put("A", 10)
m.put("C", 30)
m.put("A", 11)  # Cập nhật, không tăng size.

assert len(m) == 2
assert m.get("A") == 11
assert not m.contains_key("B")
assert m.remove("C") == 30
assert len(m) == 1
```

**Ưu điểm:** rất dễ cài, tận dụng mảng liên tiếp, không cần hash hay thứ tự so sánh. **Nhược điểm:** truy vấn theo khóa tuyến tính. Với vài phần tử, đôi khi một vòng duyệt ngắn vẫn nhanh hơn cấu trúc phức tạp có overhead lớn; cần đo nếu dữ liệu nhỏ và ổn định.

## 4. Cài đặt bằng mảng có thứ tự

Ta có thể giữ các cặp dữ liệu **đã sắp theo khóa**:

```text
Chỉ số:     0           1           2
         ┌─────────┬─────────┬─────────┐
entries: │ A → 10  │ B → 20  │ C → 30  │
         └─────────┴─────────┴─────────┘
             khóa tăng dần A < B < C
```

Bất biến: với mọi vị trí liên tiếp trong mảng, `key[i] <= key[i+1]` theo thứ tự đã chọn, và **không có hai khóa tương đương**.

Nhờ bất biến sắp xếp, `get` và `contains_key` có thể dùng **binary search** O(log n). Nhưng thêm một khóa mới vào giữa vẫn phải **dịch các phần tử** để giữ thứ tự, nên `put` và `remove` có thể O(n).

### 4.1. Vị trí chèn bằng lower bound

Dùng `bisect_left` để tìm chỉ số đầu tiên có khóa không nhỏ hơn `key`. Nếu khóa ở vị trí đó bằng khóa cần tìm thì cập nhật; nếu không thì chèn đúng vị trí.

Trong Python, ví dụ dưới dùng **hai mảng song song**: `_keys[i]` tương ứng `_values[i]`. Hai mảng phải **luôn thay đổi nhất quán**.

```python
from bisect import bisect_left


class SortedArrayMap:
    """Khóa phải có thứ tự toàn phần nhất quán, ví dụ int hoặc str."""

    def __init__(self):
        self._keys = []
        self._values = []

    def _position(self, key):
        return bisect_left(self._keys, key)

    def put(self, key, value):
        i = self._position(key)
        if i < len(self._keys) and self._keys[i] == key:
            self._values[i] = value
        else:
            self._keys.insert(i, key)
            self._values.insert(i, value)

    def get(self, key):
        i = self._position(key)
        if i >= len(self._keys) or self._keys[i] != key:
            raise KeyError(key)
        return self._values[i]

    def contains_key(self, key):
        i = self._position(key)
        return i < len(self._keys) and self._keys[i] == key

    def remove(self, key):
        i = self._position(key)
        if i >= len(self._keys) or self._keys[i] != key:
            raise KeyError(key)
        self._keys.pop(i)
        return self._values.pop(i)

    def items(self):
        return zip(self._keys, self._values)

    def __len__(self):
        return len(self._keys)


m = SortedArrayMap()
for key, value in [("C", 30), ("A", 10), ("B", 20)]:
    m.put(key, value)

assert list(m.items()) == [("A", 10), ("B", 20), ("C", 30)]
assert m.get("B") == 20
m.put("B", 25)
assert m.get("B") == 25
assert len(m) == 3
```

Mã dùng cấu trúc song song để minh họa bất biến. Trong hệ thống có khả năng phát sinh lỗi giữa hai thao tác cập nhật, cần xử lý việc **cập nhật nguyên tử hoặc khôi phục**, tránh trường hợp `_keys` đã đổi mà `_values` chưa đổi. Lưu các cặp trong cùng một mảng cũng là một lựa chọn; nguyên tắc chi phí tương tự.

### 4.2. Truy vấn theo khoảng

Mảng đã sắp phù hợp khi cần tìm các khóa thuộc `[lo, hi]`. Dùng hai lần tìm biên, sau đó duyệt `k` phần tử liên tiếp:

```python
from bisect import bisect_left, bisect_right

scores = [42, 50, 60, 60, 72, 80, 95]
lo = bisect_left(scores, 60)
hi = bisect_right(scores, 80)

assert scores[lo:hi] == [60, 60, 72, 80]
```

Nếu đầu ra gồm `k` phần tử, độ phức tạp là **O(log n + k)** thời gian, cộng bộ nhớ O(k) nếu tạo bản sao kết quả. Với map, khóa là duy nhất; cùng cơ chế áp dụng để duyệt các cặp có khóa trong khoảng.

### 4.3. Khi nào mảng đã sắp có lợi?

Nếu dữ liệu **được xây một lần** và sau đó thực hiện rất nhiều lần tra cứu, trả chi phí **O(n log n)** để sắp lúc đầu có thể đáng giá. Nếu chèn từng phần tử bất kỳ vào mảng đã sắp, tổng n lần chèn có thể **Θ(n²)** vì dịch chuyển nhiều lần. Với dữ liệu đến theo lô, có thể gom rồi sắp/trộn để giảm công dịch chuyển.

Mảng đã sắp còn hỗ trợ đọc **khóa nhỏ nhất và lớn nhất** ở hai đầu trong O(1), miễn là mảng không rỗng và thứ tự được giữ đúng.

## 5. Cài đặt bằng danh sách liên kết

Một map cũng có thể dùng **danh sách liên kết đơn** chứa các nút `(key, value, next)`:

```text
head
 │
 ▼
[A → 10 | next] ───► [C → 30 | next] ───► [B → 20 | None]
```

Nếu danh sách không sắp, tìm khóa phải theo `next` qua từng nút, **O(n)** trong trường hợp xấu nhất.

### 5.1. Thêm nút đầu O(1), nhưng `put` tổng quát vẫn O(n)

Khi **biết chắc khóa chưa tồn tại**, ta có thể tạo nút mới trỏ tới `head`, rồi cập nhật `head` trong O(1) theo mô hình cấp phát nút hằng số. Tuy nhiên, map phải bảo đảm khóa duy nhất. Nếu chưa biết khóa có tồn tại hay không, vẫn cần duyệt O(n) để quyết định **cập nhật nút cũ hay thêm nút mới**.

Với set cũng vậy: thêm `x` mà không kiểm tra có `x` hay chưa có thể làm tập chứa bản trùng, phá invariant.

### 5.2. Cài đặt map đơn giản bằng linked list

```python
from dataclasses import dataclass


@dataclass
class EntryNode:
    key: object
    value: object
    next: "EntryNode | None" = None


class LinkedMap:
    def __init__(self):
        self._head = None
        self._size = 0

    def put(self, key, value):
        node = self._head
        while node is not None:
            if node.key == key:
                node.value = value
                return
            node = node.next

        self._head = EntryNode(key, value, self._head)
        self._size += 1

    def get(self, key):
        node = self._head
        while node is not None:
            if node.key == key:
                return node.value
            node = node.next
        raise KeyError(key)

    def remove(self, key):
        prev = None
        node = self._head
        while node is not None:
            if node.key == key:
                if prev is None:
                    self._head = node.next
                else:
                    prev.next = node.next
                self._size -= 1
                return node.value
            prev, node = node, node.next
        raise KeyError(key)

    def items(self):
        node = self._head
        while node is not None:
            yield node.key, node.value
            node = node.next

    def __len__(self):
        return self._size


m = LinkedMap()
m.put("B", 20)
m.put("A", 10)
m.put("A", 11)

assert m.get("A") == 11
assert len(m) == 2
assert m.remove("B") == 20
assert list(m.items()) == [("A", 11)]
```

Trong ví dụ, các khóa mới được chèn ở đầu nên thứ tự duyệt **ngược thứ tự thêm mới**, không theo khóa. Nếu muốn giữ thứ tự chèn, ta có thể lưu thêm `tail` để nối cuối O(1) sau khi đã kiểm tra khóa chưa có; việc kiểm tra vẫn O(n).

### 5.3. Khi nào danh sách liên kết hợp lý?

- Tập dữ liệu nhỏ, ít truy vấn, cần cài đặt đơn giản không phụ thuộc hàm băm.
- Cần giữ tham chiếu tới các nút và thường thay đổi liên kết quanh nút đã biết.
- Dùng làm **bucket** trong bảng băm xử lý xung đột theo phương pháp chaining.

Linked list có thể tránh dời nhiều phần tử như mảng khi chèn/xóa, nhưng có overhead con trỏ/cấp phát nút, locality bộ nhớ thường kém hơn, và **tra cứu theo khóa vẫn O(n)** nếu không có cấu trúc chỉ mục phụ.

## 6. Cài đặt bằng bảng băm (hash table)

**Bảng băm** sử dụng hàm `hash(key)` để xác định vị trí hoặc nhóm vị trí (*bucket*) nơi khóa có thể được lưu. Thay vì quét tất cả `n` khóa, ta cố gắng đi trực tiếp tới một vùng nhỏ cần kiểm tra.

Ví dụ dùng `m = 5` bucket và chỉ số:

\[
\operatorname{bucket}(k) = \operatorname{hash}(k) \bmod m.
\]

Hai khóa có thể có **cùng chỉ số bucket**; đây là **xung đột băm (collision)**. Hash table đúng bắt buộc phải xử lý collision và kiểm tra **bằng nhau thật sự** của khóa, không chỉ so sánh mã băm.

### 6.1. Separate chaining: mỗi bucket giữ một danh sách

```text
                    hash(key) mod m
                            │
                            ▼
Buckets:
0  ──► [B → 20] ──► [G → 70] ──► None
1  ──► None
2  ──► [A → 10] ──► None
3  ──► [C → 30] ──► None
4  ──► [D → 40] ──► [I → 90] ──► None
```

Nếu hai khóa vào bucket 0, ta chỉ tìm trong bucket 0. Trong mô hình băm phân bố đều với **hệ số tải** được giữ ở mức phù hợp, bucket trung bình ngắn, nên các thao tác tìm/thêm/xóa thường có **O(1) thời gian kỳ vọng**.

Hệ số tải:

\[
\alpha = \frac{n}{m},
\]

với `n` là số cặp đang lưu, `m` là số bucket. Khi `n` tăng còn `m` giữ nguyên, trung bình có nhiều phần tử hơn trong mỗi bucket; tìm kiếm dần chậm đi.

**Kỳ vọng O(1) không phải đảm bảo trường hợp xấu nhất.** Nếu nhiều khóa cùng rơi vào một bucket, bucket đó có thể chứa `n` phần tử và tìm kiếm mất O(n).

### 6.2. Khi nào cần rehash?

Một bảng băm thường **tăng số bucket** khi tải vượt ngưỡng. Ví dụ, khi `(n+1)/m > 0.75`:

1. Cấp phát dãy bucket mới lớn hơn.
2. Tính chỉ số bucket mới cho từng cặp đang có.
3. Chuyển từng cặp sang bucket tương ứng.
4. Thay bảng bucket hiện hành.

Mỗi lần rehash có thể mất **O(n)** thời gian và O(n) bộ nhớ tạm. Nhưng với chiến lược tăng dung lượng theo hệ số phù hợp, và giả định băm kỳ vọng tốt, việc xây bảng bằng nhiều lần thêm có thể đạt **O(n) thời gian kỳ vọng tổng**; `put` được xem là **O(1) kỳ vọng khấu hao**.

**Phân biệt hai nguồn chi phí:** tăng bảng giải quyết tình trạng bucket quá tải, nhưng một hàm băm quá tệ hoặc các khóa gây collision có thể làm các thao tác vẫn O(n) dù bảng còn rất rộng.

### 6.3. Cài đặt hash map đơn giản bằng Python

Ví dụ sau tự quản lý bucket bằng `list` của các cặp `(key, value)`. Đó là **separate chaining bằng mảng bucket nhỏ**; thay mảng nhỏ trong từng bucket bằng linked list không thay đổi nguyên tắc băm/collision. Hàm `hash` là cơ chế có sẵn của Python; bài toán ở đây là **cách tổ chức bảng băm**, không phải tự sáng tạo thuật toán băm mã byte.

```python
class ChainedHashMap:
    def __init__(self, capacity=4):
        if capacity <= 0:
            raise ValueError("capacity phải dương")
        self._buckets = [[] for _ in range(capacity)]
        self._size = 0

    def _bucket_index(self, key):
        return hash(key) % len(self._buckets)

    def _resize(self, new_capacity):
        old_buckets = self._buckets
        self._buckets = [[] for _ in range(new_capacity)]

        for bucket in old_buckets:
            for key, value in bucket:
                i = self._bucket_index(key)
                self._buckets[i].append((key, value))

    def put(self, key, value):
        i = self._bucket_index(key)
        bucket = self._buckets[i]

        # Tìm khóa cũ trước; cập nhật không tăng size.
        for j, (existing, _) in enumerate(bucket):
            if existing == key:
                bucket[j] = (key, value)
                return

        # Chỉ mở rộng khi sắp chèn khóa thật sự mới.
        if (self._size + 1) * 4 > len(self._buckets) * 3:
            self._resize(2 * len(self._buckets))
            i = self._bucket_index(key)

        self._buckets[i].append((key, value))
        self._size += 1

    def get(self, key):
        i = self._bucket_index(key)
        for existing, value in self._buckets[i]:
            if existing == key:
                return value
        raise KeyError(key)

    def contains_key(self, key):
        i = self._bucket_index(key)
        return any(k == key for k, _ in self._buckets[i])

    def remove(self, key):
        i = self._bucket_index(key)
        bucket = self._buckets[i]
        for j, (existing, value) in enumerate(bucket):
            if existing == key:
                bucket.pop(j)
                self._size -= 1
                return value
        raise KeyError(key)

    def items(self):
        for bucket in self._buckets:
            for pair in bucket:
                yield pair

    def __len__(self):
        return self._size


m = ChainedHashMap()
for key, value in [("A", 1), ("B", 2), ("C", 3), ("D", 4)]:
    m.put(key, value)

m.put("B", 20)
assert m.get("B") == 20
assert len(m) == 4
assert m.contains_key("D")
assert m.remove("A") == 1
assert len(m) == 3
```

Cần phân biệt đây là **mã giáo dục**, không phải thay thế `dict` tối ưu trong thư viện chuẩn. Cài đặt chưa xử lý đồng thời, giới hạn bộ nhớ, chiến lược co bảng, hash flooding hay quy tắc iterator bị vô hiệu khi sửa; chi tiết triển khai production phức tạp hơn đáng kể.

**Điều kiện đúng:** trong lúc một khóa đang được lưu, giá trị hash và quan hệ bằng nhau sử dụng để xác định bucket phải ổn định. Nếu `hash(key)` thay đổi sau khi chèn, `get(key)` có thể tìm ở bucket mới và không thấy dữ liệu nằm ở bucket cũ.

### 6.4. Open addressing: mọi phần tử nằm trong bảng ô

Một lựa chọn khác thay cho chaining là **địa chỉ mở (open addressing)**: mọi cặp `(key, value)` được đặt trực tiếp trong các ô của một mảng bucket.

Khi vị trí băm ban đầu đã có khóa khác, ta kiểm tra các ô tiếp theo theo một **chuỗi dò (probe sequence)**. Ví dụ với linear probing:

```text
Start index = hash(key) % m
Nếu ô đã có khóa khác:
    thử (index + 1) % m
    thử (index + 2) % m
    ...
```

Một số kỹ thuật khác là quadratic probing hoặc double hashing; mỗi cách có yêu cầu riêng để chuỗi dò bao phủ các vị trí cần thiết.

Cần phân biệt ba trạng thái ô:

- **EMPTY:** chưa từng có phần tử trên đường dò.
- **OCCUPIED:** đang chứa một cặp hợp lệ.
- **DELETED (tombstone):** đã xóa nhưng vẫn phải cho phép các phép tìm tiếp tục dò qua vị trí đó.

Nếu xóa bằng cách đặt ngay thành EMPTY trong mô hình dò đơn giản, một khóa nằm phía sau có thể trở nên **không thể tìm thấy**, dù vẫn còn trong bảng. Có những thuật toán xóa dịch/bù khác, nhưng phải chứng minh chúng giữ tính đúng của chuỗi dò.

Với open addressing, hệ số tải thường cần được giữ **nhỏ hơn 1** và ở mức đủ thấp để thời gian dò tốt. Khi bảng gần đầy, tìm/chèn có thể cần nhiều lần dò; chi phí phụ thuộc mạnh vào chính sách băm, phân bố khóa và load factor.

### 6.5. Set bằng hash map

Một hash set có thể dùng đúng ý tưởng bảng băm ở trên nhưng chỉ lưu **khóa**, hoặc giữ một giá trị marker chung cho mọi khóa:

```python
hash_set = set()
hash_set.add("A")
hash_set.add("B")
hash_set.add("A")

assert hash_set == {"A", "B"}
assert "A" in hash_set
```

`set` và `dict` có ngữ nghĩa liên quan nhưng **không được suy rằng chúng có cùng một cấu trúc nội bộ ở mọi ngôn ngữ và phiên bản**. Những triển khai hiện thực có thể dùng các chiến lược bảng băm và tối ưu riêng.

## 7. Cài đặt bằng cây tìm kiếm nhị phân (BST)

Một **binary search tree** lưu một cặp `(key, value)` trong mỗi nút; mọi khóa ở cây con trái **nhỏ hơn** khóa nút, mọi khóa ở cây con phải **lớn hơn** khóa nút, theo thứ tự so sánh đã xác định.

```text
                [M → 13]
                /      \
           [F → 6]    [T → 20]
           /    \      /    \
        [B]    [J]   [P]    [Z]
```

Bất biến BST giúp bỏ qua một nửa **hướng tìm kiếm** tại mỗi nút: nếu khóa cần tìm nhỏ hơn khóa nút, đi trái; nếu lớn hơn, đi phải; nếu bằng, trả giá trị.

Tuy nhiên, BST thường **không đảm bảo chia đôi số nút** ở từng bước. Hiệu năng phụ thuộc vào **chiều cao `h`** của cây, không chỉ số nút `n`.

### 7.1. Tìm, chèn, cập nhật

Giả mã:

```text
get(root, key):
    node = root
    while node != None:
        if key == node.key:
            return node.value
        if key < node.key:
            node = node.left
        else:
            node = node.right
    báo thiếu khóa

put(root, key, value):
    Đi từ root bằng so sánh khóa.
    Nếu gặp key bằng khóa nút: cập nhật value.
    Nếu tới vị trí con trống: thêm nút tại đó.
```

Với cây cao `h`, các thao tác tìm/thêm theo khóa cần **O(h+1)** thời gian trong mô hình so sánh O(1). Nếu cây cân bằng, `h = O(log n)`. Nếu cây bị lệch thành một đường thẳng, `h = Θ(n)`.

### 7.2. Mã Python minh họa BST không tự cân bằng

```python
from dataclasses import dataclass


@dataclass
class BSTNode:
    key: int
    value: object
    left: "BSTNode | None" = None
    right: "BSTNode | None" = None


class BasicBSTMap:
    def __init__(self):
        self._root = None
        self._size = 0

    def put(self, key, value):
        if self._root is None:
            self._root = BSTNode(key, value)
            self._size = 1
            return

        node = self._root
        while True:
            if key == node.key:
                node.value = value
                return
            if key < node.key:
                if node.left is None:
                    node.left = BSTNode(key, value)
                    break
                node = node.left
            else:
                if node.right is None:
                    node.right = BSTNode(key, value)
                    break
                node = node.right
        self._size += 1

    def get(self, key):
        node = self._root
        while node is not None:
            if key == node.key:
                return node.value
            node = node.left if key < node.key else node.right
        raise KeyError(key)

    def items_sorted(self):
        # Duyệt inorder không đệ quy.
        pending = []
        node = self._root
        while pending or node is not None:
            while node is not None:
                pending.append(node)
                node = node.left
            node = pending.pop()
            yield node.key, node.value
            node = node.right

    def __len__(self):
        return self._size


m = BasicBSTMap()
for key in [7, 3, 9, 1, 5]:
    m.put(key, key * 10)

assert m.get(5) == 50
assert list(m.items_sorted()) == [
    (1, 10), (3, 30), (5, 50), (7, 70), (9, 90)
]
```

Mã cố ý **không** triển khai xóa BST và **không tự cân bằng**. Khi chèn `1, 2, 3, 4, 5` theo thứ tự tăng, cây có thể thành một nhánh phải dài năm nút; chèn `n` khóa đã sắp theo kiểu này có thể tốn tổng **Θ(n²)**. Không được gắn cận O(log n) cho một BST thông thường mà chưa nói tới cân bằng.

### 7.3. Xóa nút trong BST

Xóa khóa của BST phải duy trì quan hệ thứ tự giữa cây con trái và phải. Có ba tình huống cơ bản:

1. **Nút lá:** bỏ liên kết từ cha tới nút đó.
2. **Nút có một con:** nối trực tiếp cha với đứa con duy nhất.
3. **Nút có hai con:** thay thế nút theo phương án phù hợp, thường bằng **phần tử kế tiếp theo thứ tự** (*inorder successor*, khóa nhỏ nhất trong cây con phải) hoặc phần tử tiền nhiệm, rồi xử lý vị trí cũ.

Chi phí tìm vị trí và tìm nút thay thế phụ thuộc `h`; việc sửa vài liên kết riêng lẻ có thể O(1), nhưng **toàn bộ thao tác xóa O(h)**, chưa kể thao tác tái cân bằng nếu dùng cây cân bằng.

### 7.4. AVL và Red–Black Tree

Để bảo đảm chiều cao không tăng tuyến tính, có thể dùng **cây tìm kiếm tự cân bằng** như AVL hoặc red–black tree. Chúng duy trì thêm invariant liên quan tới chiều cao hoặc màu nút và thực hiện **rotation/recoloring** sau một số lần chèn/xóa.

Với cây tự cân bằng phù hợp:

- Tìm theo khóa: **O(log n)** trường hợp xấu nhất.
- Thêm/cập nhật theo khóa: **O(log n)** trường hợp xấu nhất.
- Xóa theo khóa: **O(log n)** trường hợp xấu nhất.
- Duyệt inorder: **O(n)** để xuất tất cả `n` cặp.
- Truy vấn khoảng, xuất `k` khóa phù hợp: **O(log n + k)** với thuật toán duyệt cắt tỉa nhánh thích hợp.
- Bộ nhớ: **O(n)**, gồm dữ liệu nút và thông tin cân bằng/liên kết.

Cây không yêu cầu hàm băm, nhưng cần quy tắc **so sánh thứ tự** nhất quán. Nếu chỉ có hàm băm của khóa mà không có thứ tự phù hợp, không thể áp dụng trực tiếp BST như một map sắp xếp.

## 8. Bảng Big-O tổng hợp

Giả định:

- `n` khóa đang lưu; các phép so sánh khóa và băm được xem O(1).
- Mảng dùng buffer động hợp lý; cột “không sắp” không có chỉ mục ngoài.
- “Linked list” là danh sách không sắp có `head`.
- Bảng băm có phân bố hash tốt, giữ load factor phù hợp; cận kỳ vọng không phải bảo đảm tuyệt đối.
- “Cây cân bằng” là cây tìm kiếm có chiều cao O(log n).
- `k` là số phần tử được xuất ra trong truy vấn khoảng.

| Thao tác | Mảng chưa sắp | Mảng đã sắp | Linked list | Bảng băm | Cây BST cân bằng |
|---|---:|---:|---:|---:|---:|
| `contains/get` theo khóa | O(n) | O(log n) | O(n) | **O(1) kỳ vọng**, O(n) xấu nhất | **O(log n)** |
| `put` khóa mới, bảo đảm không trùng | O(n) phải kiểm tra | O(n) dịch chuyển | O(n) phải kiểm tra | **O(1) kỳ vọng khấu hao** | **O(log n)** |
| Cập nhật `value` của khóa đã tồn tại | O(n) tìm | O(log n) tìm | O(n) tìm | O(1) kỳ vọng | O(log n) |
| `remove` theo khóa | O(n) tìm; có thể đổi chỗ O(1) sau tìm | O(n) gồm dịch chuyển | O(n) tìm nút trước | O(1) kỳ vọng | O(log n) |
| Đọc khóa nhỏ nhất/lớn nhất | O(n) | O(1) khi không rỗng | O(n) | O(n) | O(log n), hoặc O(1) nếu duy trì cực trị |
| Duyệt tất cả | O(n), không theo khóa | O(n), **đúng thứ tự khóa** | O(n), theo liên kết | O(n+m) theo bucket, không bảo đảm sắp theo khóa | O(n), **inorder theo khóa** |
| Truy vấn khóa trong một khoảng, xuất `k` kết quả | O(n+k) | O(log n + k) | O(n+k) | O(n+m+k) nếu quét bucket | O(log n + k) |
| Bộ nhớ lưu trữ | O(n) | O(n) | O(n) | O(n+m), thường O(n) khi `m=Θ(n)` | O(n) |

**Lưu ý về `iterate` của hash table:** trong chaining, nếu quét qua toàn bộ `m` bucket, ngay cả khi chỉ có `n` phần tử, độ phức tạp có thể là **O(m+n)**. Khi duy trì tải hợp lý và `m = Θ(n)`, cận này trở thành O(n). Nếu bảng giữ cực nhiều bucket trống sau khi xóa, `m` có thể lớn hơn nhiều so với `n`; phải tính số bucket thực tế.

**Lưu ý về khoảng khóa:** trong mảng chưa sắp hoặc linked list, duyệt `n` phần tử và kiểm tra khoảng có O(n) công quét, cộng O(k) công xuất kết quả. Hash table không lưu khóa theo thứ tự nên thường phải quét bảng; cây/mảng đã sắp có thể tìm tới vùng thích hợp để tránh đọc toàn bộ khóa.

### 8.1. So sánh với BST không cân bằng

Với BST **không bảo đảm cân bằng**, thay mọi O(log n) trong cột cây bằng **O(h)** với `h` là chiều cao. Trường hợp xấu nhất `h = Θ(n)`, nên `get/put/remove` đều có thể O(n); phạm vi khóa có thể mất O(h+k).

Sự khác biệt giữa **cấu trúc cây** và **invariant cân bằng** là cốt lõi: một cây trông giống “chia đôi” không có nghĩa mọi đường từ gốc đến lá đều ngắn.

### 8.2. “Kỳ vọng” và “khấu hao” là hai phân tích khác nhau

- **Kỳ vọng (expected):** trung bình theo giả định ngẫu nhiên/phân bố hàm băm hoặc phân bố đầu vào. Bảng băm có thao tác O(1) kỳ vọng **nếu** những giả định về hash/load factor đáp ứng.
- **Khấu hao (amortized):** chia tổng công của một **chuỗi thao tác**; ví dụ rehash O(n) nhưng thưa dần khi bucket tăng theo hệ số, nên chi phí mở rộng phân bổ trên nhiều lần chèn có O(1) khấu hao.

Một `put` của hash map có thể vừa dựa vào tính phân bố tốt (**kỳ vọng**) vừa dựa vào chiến lược mở rộng (**khấu hao**). Không nên gọi mọi lần `put` chắc chắn O(1) trong trường hợp xấu nhất.

## 9. Bộ nhớ, locality và overhead

Big-O bộ nhớ của các cấu trúc đều thường O(n), nhưng **hệ số thực tế** và tính cục bộ bộ nhớ có thể khác đáng kể.

### 9.1. Mảng

Mảng lưu dữ liệu hoặc các tham chiếu trong buffer liên tiếp. Ưu điểm thường là:

- Ít metadata trên mỗi phần tử.
- Truy cập theo chỉ số O(1).
- Duyệt tuần tự thường có **spatial locality** tốt, nhất là khi giá trị lưu trực tiếp.
- Có thể cấp phát trước khi biết kích thước.

Nhược điểm là phải dời phần tử khi chèn/xóa giữa dãy và đôi khi cấp phát lại buffer khi hết capacity.

### 9.2. Danh sách liên kết

Mỗi nút cần con trỏ `next` (hoặc thêm `prev` nếu danh sách đôi), có thể còn header object và overhead của allocator. Vì các nút có thể ở rải rác trong bộ nhớ, duyệt phải theo con trỏ (*pointer chasing*) và có thể phát sinh nhiều cache miss.

Đổi lại, nếu đã có con trỏ đến đúng vị trí, chèn/xóa bằng thay liên kết có thể O(1) và không cần dời các nút khác. Điều này không tự làm `get(key)` thành O(1).

### 9.3. Bảng băm

Bảng băm có mảng bucket và thường có ô trống để giữ load factor thấp. Chaining còn có node hoặc danh sách cho các phần tử cùng bucket; open addressing dành các slot rỗng hoặc tombstone để phục vụ dò.

Đổi lại chi phí bộ nhớ, tra cứu chính xác theo khóa thường rất nhanh nếu hash tốt. Các lần mở rộng có thể giữ tạm cả bảng cũ và mới, làm tăng **bộ nhớ đỉnh**.

### 9.4. Cây

BST có các con trỏ trái/phải, có thể có con trỏ cha, độ cao, màu hoặc kích thước cây con. Cây cân bằng duy trì các metadata đó để giữ chiều cao O(log n).

Việc đi theo các nút cây có thể kém locality hơn mảng liên tiếp, nhưng cho phép vừa duy trì thứ tự khóa vừa cập nhật mà không dịch cả dãy. Bộ nhớ phụ trên mỗi nút và chi phí rotation là đánh đổi có chủ đích.

## 10. Cùng một bài toán, các lựa chọn khác nhau

### 10.1. Danh sách ID cấm truy cập

Yêu cầu chính là: kiểm tra `id` có thuộc tập không, thêm/xóa ID thường xuyên, không cần in theo thứ tự khóa.

**Lựa chọn thường phù hợp:** hash set.

```python
blocked_ids = {"U01", "U07", "U09"}
blocked_ids.add("U12")
assert "U07" in blocked_ids
blocked_ids.discard("U01")
```

Tìm theo khóa kỳ vọng nhanh và không phải dịch các phần tử như mảng đã sắp. Nếu số ID rất ít, một mảng nhỏ có thể đủ và đơn giản hơn; cần cân bằng chi phí bộ nhớ/overhead.

### 10.2. Danh bạ ánh xạ mã sinh viên → hồ sơ

Yêu cầu: `get(student_id)` liên tục, cập nhật hồ sơ theo ID, ít cần thứ tự.

**Lựa chọn thường phù hợp:** hash map/dictionary. Nếu cần xuất danh sách **sắp theo ID**, phải sắp các khóa khi xuất hoặc dùng thêm cấu trúc duy trì thứ tự.

```python
students = {
    "S003": {"name": "An"},
    "S001": {"name": "Bình"},
}
assert students["S003"]["name"] == "An"

for sid in sorted(students):
    print(sid, students[sid]["name"])
```

Trong Python hiện đại, `dict` duy trì **thứ tự chèn** khi duyệt, nhưng **không tự sắp thứ tự theo khóa**. Tính chất thứ tự chèn không biến `dict` thành cây tìm kiếm có thứ tự.

### 10.3. Bảng giá cần truy vấn khoảng thường xuyên

Yêu cầu: “liệt kê các mã giá trong khoảng `[p_min, p_max]`”, lấy giá nhỏ nhất/lớn nhất, thêm/xóa tương đối thường xuyên.

**Lựa chọn:** mảng đã sắp nếu ít cập nhật và thường đọc theo khoảng; **cây tìm kiếm cân bằng** nếu cần vừa duy trì thứ tự vừa chèn/xóa thường xuyên. Với cây, tìm và cập nhật theo khóa có O(log n) trường hợp xấu nhất theo mô hình so sánh.

Bảng băm không cung cấp trực tiếp thứ tự khóa, nên mỗi truy vấn khoảng có thể phải quét toàn bộ hoặc cần thêm chỉ mục khác.

### 10.4. Đồ thị lưu nhãn đỉnh và tập hàng xóm

Trong biểu diễn đồ thị, một **map ID → đối tượng đỉnh** giúp tra đỉnh theo ID. Mỗi đỉnh có thể lưu **set các ID hàng xóm** để kiểm tra sự tồn tại cạnh nhanh:

```python
vertices = {
    "A": {"B", "C"},
    "B": {"A"},
    "C": {"A"},
}

assert "C" in vertices["A"]  # Có cạnh từ A tới C.
```

Nếu cần duyệt các hàng xóm theo thứ tự tăng dần, set băm không tự bảo đảm thứ tự đó; có thể dùng mảng đã sắp hoặc cấu trúc cây có thứ tự, tùy tần suất cập nhật. Với đồ thị có cạnh dày đặc, ma trận kề cũng là một biểu diễn đáng cân nhắc; việc chọn cấu trúc của **tập hàng xóm** là một phần quyết định chi phí toàn thuật toán.

### 10.5. Stack, queue, heap có thay thế set/map không?

- **Stack** hỗ trợ LIFO, phù hợp duyệt sâu hoặc undo, không có tra cứu khóa O(1) chỉ nhờ `push/pop`.
- **Queue/deque** hỗ trợ FIFO hoặc thao tác hai đầu, phù hợp quản lý tiến trình và BFS, không tự duy trì ánh xạ khóa → giá trị.
- **Heap** hỗ trợ lấy phần tử ưu tiên nhất, nhưng tìm một khóa bất kỳ thường không nhanh nếu không có chỉ mục phụ.

Có thể kết hợp: ví dụ **queue** chứa các công việc chờ, **map** ánh xạ ID → trạng thái công việc, **set** ghi các ID đã xử lý. Khi kết hợp nhiều cấu trúc, phải duy trì bất biến giữa chúng và xét cả chi phí cập nhật **chỉ mục phụ**.

## 11. Cách chọn dựa trên khối lượng công việc

Một quy trình ra quyết định hợp lý:

1. **Đặc tả chính xác thao tác:** membership, `get`, `put`, `remove`, duyệt theo khóa, truy vấn khoảng, min/max hay truy cập theo chỉ số?
2. **Đặc tả khóa:** chỉ có phép bằng nhau, có hash ổn định, hay có quan hệ thứ tự toàn phần nhất quán?
3. **Đo tần suất:** bao nhiêu phần trăm thao tác là đọc và bao nhiêu là cập nhật? Cập nhật theo lô hay từng phần tử?
4. **Chọn invariant:** cấm trùng khóa, giữ thứ tự khóa, giữ thứ tự chèn, hay duy trì index phụ?
5. **Tính chi phí toàn chuỗi:** đừng chỉ xét một lệnh; với mảng đã sắp, nhiều lần chèn giữa có thể O(n²); với hash table, tính rehash; với BST không cân bằng, xét input đã có thứ tự.
6. **Xét bộ nhớ:** capacity dự phòng của mảng, bucket trống/tombstone, con trỏ node, metadata cân bằng và bộ nhớ đỉnh khi rebuild.
7. **Kiểm chứng bằng tải thực tế:** với tập rất nhỏ, overhead có thể chi phối; với tập lớn, Big-O và locality có thể quyết định.

### 11.1. Bảng quyết định nhanh

| Mục tiêu | Lựa chọn thường nên thử trước | Lý do |
|---|---|---|
| Set/map rất nhỏ, cài đơn giản, không cần hash/order | Mảng không sắp | Ít cấu trúc phụ, quét tuyến tính dễ viết. |
| Dữ liệu gần như cố định, cần tìm và xuất theo khóa | Mảng đã sắp | Binary search O(log n), duyệt khóa O(n), locality tốt. |
| Thường xuyên thay nút ở vị trí đã giữ con trỏ | Linked list | Đổi liên kết O(1) sau khi biết nút; tra theo khóa vẫn O(n). |
| Tra cứu khóa chính xác và cập nhật rất nhiều | Hash set/map | O(1) kỳ vọng với hash/load phù hợp. |
| Cần khoảng khóa, thứ tự, min/max và cập nhật thường xuyên | Cây tìm kiếm cân bằng | O(log n) tìm/chèn/xóa; duyệt có thứ tự. |
| Chỉ cần phần tử ưu tiên nhất | Heap | Giao diện ưu tiên, không tương đương map có thứ tự. |

## 12. Những lỗi cài đặt dễ gặp

1. **Quên kiểm tra trùng trong set hoặc map.** `append` vào mảng hay chèn nút mới vào linked list mà không tìm khóa cũ làm sai `size` và ngữ nghĩa duy nhất.
2. **Nhầm `get` với kiểm tra giá trị khác `None`.** Một map có thể lưu `None` làm value hợp lệ. Nếu `get` trả `None` khi thiếu khóa, cần một API hay sentinel rõ ràng để phân biệt.
3. **Nhầm “mảng có thứ tự” với “mảng cố định”.** Thứ tự khóa và khả năng tăng capacity là hai trục độc lập.
4. **Gọi `put` mảng không sắp là O(1) chỉ vì `append` O(1).** Phải kiểm tra khóa đã tồn tại trước.
5. **Dùng binary search trên mảng chưa sắp.** Thuật toán phụ thuộc invariant thứ tự; thiếu invariant thì kết quả không đáng tin.
6. **Cho rằng linked list xóa theo khóa O(1).** Đổi liên kết sau khi biết nút có thể O(1), nhưng đi tìm nút/nút trước có thể O(n).
7. **So sánh `hash(a) == hash(b)` rồi coi a và b bằng nhau.** Collision cho phép hai khóa khác nhau có cùng hash; cần kiểm tra quan hệ bằng nhau.
8. **Sửa đối tượng khóa trong khi nó nằm trong hash table/BST.** Có thể thay đổi vị trí tra cứu logic mà không cập nhật biểu diễn thực tế.
9. **Không rehash khi bucket quá tải.** Giữ `m` cố định và tăng `n` làm bucket dài, khiến `get` dần tiệm cận tìm tuyến tính.
10. **Xóa ô open addressing sai cách.** Đặt một ô thành EMPTY có thể cắt đứt đường dò tới khóa ở phía sau; phải dùng tombstone hoặc thuật toán xóa hợp lệ.
11. **Gọi BST bất kỳ là O(log n) trường hợp xấu nhất.** Cần tự cân bằng hoặc một bảo đảm hình dạng tương đương.
12. **Lẫn lộn thứ tự duyệt và thứ tự khóa.** Python `dict` duy trì thứ tự chèn, nhưng không phải sorted map; hash set thường không bảo đảm thứ tự duyệt.
13. **Bỏ qua chi phí bộ nhớ phụ và rebuild.** Bucket, node, metadata và rehash/rebalance đều ảnh hưởng hiệu năng thực tế.
14. **Dùng `list` Python như linked list.** `list` Python là mảng động của tham chiếu; `pop(0)` có thể O(n), không phải thao tác gỡ `head` linked list O(1).
15. **Đánh giá toàn bộ hệ thống chỉ theo một cấu trúc.** Một bản ghi xuất hiện trong map, queue và heap cần các thao tác cập nhật/đồng bộ riêng để không phá invariant.

## 13. Tự kiểm tra

**Câu 1.** Tại sao một set lưu bằng mảng không sắp không thể gọi `add(x)` tổng quát là O(1) dù `append(x)` có O(1) khấu hao?

**Đáp án:** Phải tìm xem `x` đã có chưa để không tạo bản trùng. Không có chỉ mục, tìm mất O(n); chỉ phần ghi cuối mới O(1) khấu hao.

**Câu 2.** Một map mảng đã sắp có `n` cặp. Vì sao `get(k)` O(log n) còn `put(k,v)` của khóa mới có thể O(n)?

**Đáp án:** Binary search tìm vị trí trong O(log n), nhưng chèn đúng thứ tự phải dời nhiều cặp về sau, mất O(n) trường hợp xấu nhất.

**Câu 3.** Một linked map có con trỏ tới nút `before`. Xóa nút sau nó mất bao lâu? Nếu chỉ biết khóa cần xóa thì sao?

**Đáp án:** Nếu đã biết `before` hợp lệ, đổi liên kết có O(1). Chỉ biết khóa thường phải duyệt tìm nút, mất O(n) tổng.

**Câu 4.** Nếu hai khóa khác nhau có cùng giá trị hash, hash map có được phép coi là một khóa không?

**Đáp án:** Không. Collision chỉ nói cùng vị trí băm; phải so sánh khóa bằng quan hệ equality. Hai khóa bằng nhau mới phải xử lý như cùng một khóa.

**Câu 5.** Tại sao khi mở rộng hash table phải phân phối lại các khóa vào bucket mới?

**Đáp án:** Chỉ số bucket phụ thuộc số bucket `m`. Khi `m` thay đổi, `hash(key) mod m` có thể khác, nên phải đưa các cặp vào vị trí tương ứng của bảng mới.

**Câu 6.** Bảng băm có `n` phần tử, `m` bucket. Hệ số tải `α` là gì?

**Đáp án:** `α = n/m`. Với chaining, nếu giả định phân bố tốt, số phần tử kỳ vọng mỗi bucket liên quan tới `α`; phải kiểm soát tải để thao tác kỳ vọng nhanh.

**Câu 7.** Một BST thường chèn các khóa `1, 2, 3, 4, 5` theo thứ tự tăng. Tìm khóa 5 có chắc O(log n) không?

**Đáp án:** Không. BST không cân bằng có thể thành chuỗi nút lệch phải, chiều cao Θ(n), tìm khóa mất O(n). Cây tự cân bằng mới bảo đảm chiều cao O(log n).

**Câu 8.** Khi cần lấy tất cả khóa trong khoảng `[100,200]` nhiều lần, nên xem xét hash map hay cây cân bằng có thứ tự?

**Đáp án:** Cây cân bằng thuận lợi nếu cần truy vấn khoảng thường xuyên: có thể tới biên trong O(log n) và duyệt `k` kết quả trong O(k). Hash map không duy trì thứ tự khóa nên thường phải quét nhiều bucket/phần tử.

**Câu 9.** Nếu map đang lưu `{"A": None}`, gọi `get("A")` trả `None` có chứng minh khóa `"A"` không tồn tại không?

**Đáp án:** Không. Giá trị `None` có thể là value hợp lệ. Phải dùng `contains_key`, kiểm tra hiện diện, hoặc API ném lỗi/sentinel đặc biệt khi thiếu khóa.

**Câu 10.** Có thể cài set bằng map như thế nào?

**Đáp án:** Dùng mỗi phần tử set làm khóa map, lưu một giá trị marker chung. `add` tương ứng `put`, `contains` tương ứng `contains_key`, `remove` tương ứng xóa khóa.

**Câu 11.** Tại sao hash map có kỳ vọng O(1) nhưng vẫn có thể O(n) trong trường hợp xấu nhất?

**Đáp án:** Nếu nhiều khóa rơi vào cùng bucket hoặc chuỗi dò dài, một thao tác có thể phải kiểm tra tới `n` phần tử. Cận kỳ vọng dựa trên giả định phân bố hash/load, không phải bảo đảm tuyệt đối cho mọi đầu vào.

**Câu 12.** Cần lưu tập các đỉnh kề trong đồ thị và thường xuyên hỏi “có cạnh tới `u` không?”, không cần duyệt theo thứ tự. Chọn kiểu nào?

**Đáp án:** Hash set là lựa chọn thường phù hợp vì membership O(1) kỳ vọng. Nếu cần xuất hàng xóm theo thứ tự, phải sắp khi xuất hoặc dùng cấu trúc có thứ tự.

## Ghi nhớ

- **Set và map là ADT:** set lưu các phần tử không trùng; map lưu cặp khóa → giá trị với khóa duy nhất. Chúng có thể dùng **mảng, danh sách liên kết, bảng băm hoặc cây** mà vẫn có giao diện tương tự.
- **Mảng chưa sắp và linked list:** tra khóa O(n); thao tác ghi/đổi liên kết có thể O(1) khi đã biết vị trí và chắc chắn không trùng, nhưng `put` tổng quát vẫn phải tìm.
- **Mảng đã sắp:** tìm O(log n), duyệt theo khóa hiệu quả; chèn/xóa ở giữa thường O(n) do dịch chuyển.
- **Hash table:** tìm/thêm/xóa O(1) kỳ vọng khi hash và hệ số tải tốt; có collision, rehash và trường hợp xấu nhất O(n); không tự bảo đảm thứ tự khóa.
- **Cây tìm kiếm tự cân bằng:** tìm/thêm/xóa O(log n) trường hợp xấu nhất, hỗ trợ thứ tự và truy vấn khoảng; BST không cân bằng có thể suy giảm tới O(n).
- Chọn cấu trúc theo **thao tác cần nhanh, quan hệ so sánh/hash của khóa, bất biến, khối lượng cập nhật, thứ tự đầu ra và bộ nhớ**, không chỉ theo tên gọi hoặc một dòng Big-O.
