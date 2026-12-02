# Danh sách khối (unrolled linked list) và kết hợp lưu liên tiếp với liên kết

Một danh sách liên kết thông thường tạo một nút cho mỗi phần tử. Cách này giúp chèn hoặc xóa nhanh khi đã có con trỏ tới vị trí cần thao tác, nhưng mỗi phần tử phải mang thêm con trỏ và các nút thường nằm rải rác trong bộ nhớ. Mảng động lưu phần tử liên tiếp nên tận dụng cache tốt, nhưng chèn hoặc xóa ở giữa phải dịch chuyển nhiều phần tử.

**Danh sách khối (unrolled linked list)** kết hợp hai cách lưu trữ: mỗi nút liên kết chứa một mảng nhỏ gồm nhiều phần tử liên tiếp; các nút được nối với nhau bằng con trỏ trước/sau. Nhờ vậy, cấu trúc giảm số nút và số con trỏ so với linked list, đồng thời giữ được thao tác cục bộ trên một đoạn mảng nhỏ.

Khi một khối đầy, cấu trúc tách khối (split); khi một khối quá ít phần tử, cấu trúc có thể gộp với khối bên cạnh (merge) hoặc phân phối lại phần tử (redistribute). Kích thước khối B quyết định sự cân bằng giữa số lần đi qua các nút và chi phí dịch chuyển phần tử trong một khối.

Bài thuộc chương **Cây tăng cường** của mô-đun **COMPUTER_SCIENCE_DATA_STRUCTURES**. Mô-đun xây dựng nền tảng qua **mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị**, tập trung vào bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này giải thích danh sách khối, cách kết hợp lưu liên tiếp với liên kết, các bất biến về sức chứa, thao tác split/merge/redistribute, cài đặt Python và cách tăng tốc tìm khối bằng chỉ mục tăng cường.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích hạn chế về bộ nhớ và locality của linked list một nút cho mỗi phần tử.
2. Mô tả unrolled linked list gồm các block chứa mảng nhỏ và liên kết giữa block.
3. Nêu bất biến về sức chứa tối đa và mức lấp đầy tối thiểu của các block.
4. Cài đặt duyệt, truy cập theo chỉ số, chèn, xóa và append.
5. Giải thích khi nào cần split, merge hoặc redistribute.
6. Phân tích chi phí theo kích thước khối B và số phần tử n.
7. So sánh danh sách khối với dynamic array, linked list và B-tree.
8. Giải thích ảnh hưởng của block size đến cache locality và overhead con trỏ.
9. Nhận biết giới hạn của việc tìm block bằng cách duyệt danh sách.
10. Mô tả cách thêm cây chỉ mục hoặc subtree-size để tìm block nhanh hơn.

## 2. Ý tưởng: mảng nhỏ bên trong nút liên kết

### 2.1. Từ linked list tới danh sách khối

Linked list cơ bản lưu một phần tử trong mỗi nút:

~~~text
head
  |
  v
+------+    +------+    +------+
|  12  |--->|   7  |--->|  19  |---> None
+------+    +------+    +------+
~~~

Mỗi nút chứa một giá trị và ít nhất một con trỏ. Với danh sách liên kết đôi, mỗi nút thường có cả prev và next.

Unrolled linked list gom nhiều phần tử vào một block:

~~~text
head
  |
  v
+--------------------+       +--------------------+       +--------------------+
| [12 | 7 | 19 | 4]   | <---> | [8 | 3 | 15 |   ]   | <---> | [6 | 2 | 11 | 9]   |
+--------------------+       +--------------------+       +--------------------+
       block 1                       block 2                       block 3
~~~

Mỗi block chứa một mảng nhỏ, còn liên kết chỉ nối các block. Nếu mỗi block chứa tối đa B phần tử, số nút thường giảm từ khoảng n xuống khoảng n/B.

### 2.2. Vì sao gọi là kết hợp lưu liên tiếp với liên kết?

Có hai cấp độ lưu trữ:

- **Bên trong block:** các phần tử nằm trong một mảng liên tiếp, có thể truy cập bằng chỉ số cục bộ.
- **Giữa các block:** các block được nối bằng con trỏ, nên toàn bộ danh sách không cần một vùng nhớ liên tục duy nhất.

Cấu trúc tận dụng locality khi duyệt các phần tử gần nhau, nhưng vẫn có thể thêm hoặc bỏ block mà không phải cấp phát lại một mảng lớn chứa toàn bộ danh sách.

### 2.3. Một ví dụ cụ thể

Giả sử B = 4 và danh sách có 10 phần tử:

~~~text
[5, 8, 2, 9] <-> [1, 7, 4] <-> [6, 3, 10]
~~~

Ta có ba block thay vì mười node riêng biệt. Để duyệt toàn bộ, ta đi qua block đầu, đọc bốn phần tử, chuyển sang block tiếp theo rồi đọc ba phần tử, và tiếp tục.

Để tìm phần tử ở chỉ số 6, ta xác định block chứa vị trí đó, rồi truy cập chỉ số cục bộ trong mảng của block.

## 3. Sức chứa và các bất biến

### 3.1. Kích thước block

Gọi:

- n là tổng số phần tử.
- B là sức chứa tối đa của một block.
- m là số block.

Mỗi block có tối đa B phần tử. Trong một cấu trúc đã cân bằng, các block không phải block duy nhất thường có ít nhất khoảng B/2 phần tử.

Ta dùng quy ước:

\[
min\_load=\left\lceil\frac{B}{2}\right\rceil.
\]

Vì vậy, với nhiều block:

\[
\left\lceil\frac{B}{2}\right\rceil
\le |block.items|\le B.
\]

Block duy nhất trong danh sách có thể chứa ít hơn min_load, miễn là nó có ít nhất một phần tử. Danh sách rỗng không có block.

### 3.2. Các bất biến cấu trúc

Một unrolled linked list cần giữ các điều kiện:

1. head.prev luôn là None.
2. tail.next luôn là None.
3. Nếu A.next là B thì B.prev phải là A.
4. Nếu B.prev là A thì A.next phải là B.
5. Mỗi block không rỗng và không vượt quá B phần tử.
6. Nếu có từ hai block trở lên, mỗi block có ít nhất min_load phần tử sau khi thao tác hoàn tất.
7. Duyệt các block từ head tới tail phải thu được đúng thứ tự phần tử của danh sách.
8. Tổng số phần tử trong các block phải bằng size của danh sách.
9. head và tail cùng là None khi danh sách rỗng; ngược lại cả hai đều tồn tại.

Các bất biến này giúp phát hiện lỗi liên kết, mất phần tử hoặc block bị quá tải sau split/merge.

### 3.3. Vì sao cần mức lấp đầy tối thiểu?

Nếu cho phép nhiều block chỉ chứa một hoặc hai phần tử dù B lớn, số block có thể tiến gần n. Khi đó ta mất lợi ích giảm overhead liên kết.

Ngưỡng lấp đầy tối thiểu giữ số block ở cỡ O(n/B), bỏ qua block biên và hằng số. Khi xóa làm một block quá rỗng, ta phải cân bằng lại với block lân cận.

## 4. Các thao tác trên block

### 4.1. Duyệt toàn bộ

Duyệt bắt đầu từ head, đọc lần lượt mảng trong từng block rồi đi theo next.

~~~text
head -> [a b c d] -> [e f g] -> [h i j k] -> None
          đọc 4       đọc 3       đọc 4
~~~

Mỗi phần tử được đọc đúng một lần, mỗi block được ghé qua một lần. Thời gian là O(n), giống duyệt mảng hoặc linked list, nhưng các phần tử trong block nằm gần nhau hơn.

### 4.2. Truy cập theo chỉ số

Để lấy phần tử ở chỉ số i:

1. Kiểm tra 0 ≤ i < n.
2. Đi qua các block, trừ số phần tử của block hiện tại khỏi i.
3. Khi i nhỏ hơn số phần tử trong block, vị trí cục bộ đã tìm được.
4. Trả về block.items[i].

Nếu luôn bắt đầu từ head, cần O(m) bước block. Có thể đi từ đầu hoặc cuối tùy phía gần chỉ số hơn, giảm số block phải đi qua trong thực tế.

### 4.3. Chèn trong một block

Nếu block có chỗ trống, chèn phần tử vào mảng tại vị trí cục bộ. Các phần tử phía sau trong block phải dịch sang phải.

Chi phí dịch chuyển tối đa O(B), vì block có tối đa B phần tử.

Nếu block đã đầy, sau khi chèn nó có B+1 phần tử. Ta tách mảng thành hai phần, thường gần bằng nhau:

~~~text
Trước:
[ a | b | c | d ]

Chèn x:
[ a | b | x | c | d ]     (B+1 phần tử)

Sau split:
[ a | b ] <-> [ x | c | d ]
~~~

Cả hai block mới đều có kích thước không vượt B và ít nhất min_load theo quy tắc chia đôi.

### 4.4. Xóa trong một block

Xóa phần tử khỏi mảng cục bộ cần dịch các phần tử phía sau sang trái, tối đa O(B).

Nếu block vẫn có ít nhất min_load phần tử, không cần thay đổi liên kết.

Nếu block xuống dưới min_load, cần xem block bên cạnh:

- **Merge:** nếu tổng phần tử của hai block không vượt B, gộp chúng thành một block rồi bỏ liên kết tới block bị loại.
- **Redistribute:** nếu tổng lớn hơn B, ghép tạm các phần tử rồi chia lại thành hai block gần cân bằng.

~~~text
Trước khi cân bằng:
[ a ] <-> [ b | c | d | e ]

Tổng = 5, sức chứa B = 4
Không thể merge thành một block.

Redistribute:
[ a | b ] <-> [ c | d | e ]
~~~

Nếu tổng chỉ là ba phần tử với B = 4:

~~~text
[ a ] <-> [ b | c ]

Merge:
[ a | b | c ]
~~~

### 4.5. Vì sao chỉ cần cân bằng với một block lân cận?

Giả sử mọi block khác đã thỏa min_load. Khi một block bị thiếu phần tử:

- Nếu gộp với block bên cạnh, block kết quả có ít nhất min_load vì block bên cạnh đã đạt ngưỡng.
- Nếu không thể gộp vì tổng vượt B, chia tổng phần tử gần một nửa sẽ tạo hai block đạt min_load và không vượt B.

Do đó một lần merge hoặc redistribute là đủ để khôi phục bất biến cục bộ.

## 5. Cài đặt Python minh họa

Cài đặt sau dùng danh sách liên kết đôi của các block. Mỗi block chứa một Python list có sức chứa logic tối đa B. Cấu trúc hỗ trợ append, get, set, insert và delete theo chỉ số.

~~~python
class _Block:
    __slots__ = ("items", "prev", "next")

    def __init__(self, items=None):
        self.items = list(items) if items is not None else []
        self.prev = None
        self.next = None


class UnrolledLinkedList:
    def __init__(self, block_size=32):
        if not isinstance(block_size, int) or block_size < 2:
            raise ValueError("block_size phải là số nguyên >= 2")

        self.block_size = block_size
        self.min_load = (block_size + 1) // 2
        self.head = None
        self.tail = None
        self.size = 0

    def __len__(self):
        return self.size

    def __iter__(self):
        block = self.head
        while block is not None:
            yield from block.items
            block = block.next

    def to_list(self):
        return list(self)

    def _insert_after(self, block, new_block):
        new_block.prev = block
        new_block.next = block.next

        if block.next is not None:
            block.next.prev = new_block
        else:
            self.tail = new_block

        block.next = new_block

    def _unlink(self, block):
        if block.prev is not None:
            block.prev.next = block.next
        else:
            self.head = block.next

        if block.next is not None:
            block.next.prev = block.prev
        else:
            self.tail = block.prev

        block.prev = None
        block.next = None

    def _split(self, block):
        middle = len(block.items) // 2
        right_items = block.items[middle:]
        block.items = block.items[:middle]

        right_block = _Block(right_items)
        self._insert_after(block, right_block)

    def _locate(self, index):
        """Tìm block và offset cho index hợp lệ 0 <= index < size."""
        if index < self.size // 2:
            block = self.head
            offset = index

            while offset >= len(block.items):
                offset -= len(block.items)
                block = block.next

            return block, offset

        block = self.tail
        reverse_offset = self.size - 1 - index

        while reverse_offset >= len(block.items):
            reverse_offset -= len(block.items)
            block = block.prev

        offset = len(block.items) - 1 - reverse_offset
        return block, offset

    def append(self, value):
        if self.tail is None:
            self.head = self.tail = _Block([value])
        else:
            self.tail.items.append(value)

            if len(self.tail.items) > self.block_size:
                self._split(self.tail)

        self.size += 1

    def get(self, index):
        if not 0 <= index < self.size:
            raise IndexError("index nằm ngoài danh sách")

        block, offset = self._locate(index)
        return block.items[offset]

    def set(self, index, value):
        if not 0 <= index < self.size:
            raise IndexError("index nằm ngoài danh sách")

        block, offset = self._locate(index)
        block.items[offset] = value

    def insert(self, index, value):
        if not 0 <= index <= self.size:
            raise IndexError("index nằm ngoài danh sách")

        if index == self.size:
            self.append(value)
            return

        block, offset = self._locate(index)
        block.items.insert(offset, value)
        self.size += 1

        if len(block.items) > self.block_size:
            self._split(block)

    def _rebalance(self, block):
        if block.next is not None:
            neighbor = block.next
            combined = block.items + neighbor.items

            if len(combined) <= self.block_size:
                block.items = combined
                self._unlink(neighbor)
            else:
                middle = len(combined) // 2
                block.items = combined[:middle]
                neighbor.items = combined[middle:]
            return

        neighbor = block.prev
        combined = neighbor.items + block.items

        if len(combined) <= self.block_size:
            neighbor.items = combined
            self._unlink(block)
        else:
            middle = len(combined) // 2
            neighbor.items = combined[:middle]
            block.items = combined[middle:]

    def delete(self, index):
        if not 0 <= index < self.size:
            raise IndexError("index nằm ngoài danh sách")

        block, offset = self._locate(index)
        value = block.items.pop(offset)
        self.size -= 1

        if self.size == 0:
            self.head = None
            self.tail = None
            return value

        has_neighbor = block.prev is not None or block.next is not None
        if has_neighbor and len(block.items) < self.min_load:
            self._rebalance(block)

        return value

    def check_invariants(self):
        if self.size == 0:
            assert self.head is None
            assert self.tail is None
            return True

        assert self.head is not None
        assert self.tail is not None
        assert self.head.prev is None
        assert self.tail.next is None

        blocks = []
        total = 0
        previous = None
        block = self.head

        while block is not None:
            assert block.prev is previous
            assert 1 <= len(block.items) <= self.block_size

            blocks.append(block)
            total += len(block.items)
            previous = block
            block = block.next

        assert previous is self.tail
        assert total == self.size

        if len(blocks) > 1:
            for block in blocks:
                assert len(block.items) >= self.min_load

        return True
~~~

### 5.1. Ví dụ sử dụng

~~~python
items = UnrolledLinkedList(block_size=4)

for value in [10, 20, 30, 40, 50, 60, 70, 80, 90]:
    items.append(value)

assert items.to_list() == [10, 20, 30, 40, 50, 60, 70, 80, 90]
assert items.check_invariants()

items.insert(4, 45)
assert items.get(4) == 45

items.set(0, 5)
assert items.get(0) == 5

removed = items.delete(4)
assert removed == 45
assert items.check_invariants()
~~~

### 5.2. Kiểm tra merge và redistribute

Hai trường hợp sau minh họa cách khôi phục mức lấp đầy sau khi xóa:

~~~python
merge_case = UnrolledLinkedList(block_size=4)
for value in range(5):
    merge_case.append(value)

# Hai block ban đầu: [0, 1] và [2, 3, 4].
merge_case.delete(0)
assert merge_case.head.items == [1, 2, 3, 4]
assert merge_case.head is merge_case.tail
assert merge_case.check_invariants()

redistribute_case = UnrolledLinkedList(block_size=4)
for value in range(8):
    redistribute_case.append(value)

# Các block ban đầu: [0, 1], [2, 3], [4, 5, 6, 7].
redistribute_case.delete(2)
assert redistribute_case.head.next.items == [3, 4]
assert redistribute_case.tail.items == [5, 6, 7]
assert redistribute_case.check_invariants()
~~~

Ở ví dụ đầu, tổng sau khi ghép bằng B nên hai block trở thành một. Ở ví dụ thứ hai, tổng sau khi ghép là B+1 nên phải chia lại thành hai block.

### 5.3. Theo dõi các block

Có thể in các block để quan sát cách split và merge:

~~~python
def show_blocks(sequence):
    block = sequence.head
    result = []

    while block is not None:
        result.append(block.items[:])
        block = block.next

    return result


sequence = UnrolledLinkedList(block_size=4)
for value in range(9):
    sequence.append(value)

print(show_blocks(sequence))
~~~

Một cách chia hợp lệ có thể là:

~~~text
[[0, 1], [2, 3], [4, 5], [6, 7, 8]]
~~~

Ranh giới block có thể khác tùy thứ tự thao tác, nhưng thứ tự phần tử và các bất biến sức chứa phải luôn đúng.

## 6. Phân tích độ phức tạp

Gọi n là số phần tử, B là sức chứa block và m là số block. Khi các block được lấp đầy ít nhất khoảng một nửa:

\[
m=O\left(\frac{n}{B}+1\right).
\]

### 6.1. Bảng độ phức tạp

| Thao tác | Độ phức tạp với danh sách block |
| --- | --- |
| Duyệt toàn bộ | O(n) |
| Tìm block theo chỉ số | O(m), tức O(n/B + 1) |
| Đọc/ghi phần tử theo chỉ số | O(n/B + 1) |
| Chèn tại chỉ số | O(n/B + B) |
| Xóa tại chỉ số | O(n/B + B) |
| Append ở cuối (chuỗi append-only) | O(1) amortized với B cố định; một lần split có thể O(B) |
| Tìm giá trị bằng quét | O(n) |

Tìm block có thể bắt đầu từ head hoặc tail, nhưng trong worst-case vẫn phải đi qua O(m) block. Chèn/xóa còn cần dịch chuyển tối đa O(B) phần tử trong một block và có thể split, merge hoặc redistribute.

### 6.2. Vì sao append có thể O(1) amortized?

Append truy cập trực tiếp tail. Phần lớn lần gọi chỉ thêm một phần tử vào Python list của block cuối. Cận amortized dưới đây áp dụng cho một chuỗi chỉ append; nếu xen kẽ các thao tác xóa khiến block cuối liên tục bị gộp và tách lại, không thể dùng nguyên lập luận này cho toàn bộ chuỗi thao tác hỗn hợp.

Khi block vượt B, nó được chia thành hai block. Việc chia tốn O(B), nhưng sau khi chia, block cuối chỉ chứa xấp xỉ B/2 phần tử; cần một số lượng tỷ lệ B lần append trước khi lại đầy. Vì thế chi phí split được phân bổ cho nhiều lần append, cho O(1) amortized trên chuỗi append-only khi B được giữ cố định.

Nếu B được xem là biến đầu vào và muốn tính chính xác chi phí theo B, một lần split riêng lẻ vẫn tốn O(B).

### 6.3. Chọn B như thế nào?

Có hai thành phần chi phí cho truy cập/chèn/xóa theo chỉ số:

\[
O\left(\frac{n}{B}+B\right).
\]

- B nhỏ: nhiều block, tốn nhiều lần đi qua liên kết.
- B lớn: ít block, nhưng chèn/xóa cục bộ phải dịch chuyển nhiều phần tử hơn.

Nếu mô hình hóa hai thành phần với trọng số tương đương, chọn B gần \(\sqrt n\) cân bằng chúng và cho cận O(√n). Trong triển khai thực tế, B thường được chọn theo kích thước object, cache line, chi phí cấp phát và workload; không nhất thiết phải thay đổi theo √n.

### 6.4. Bộ nhớ

Danh sách khối lưu n phần tử và khoảng O(n/B + 1) block node:

\[
O\left(n+\frac{n}{B}+1\right)=O(n)
\]

với B ≥ 2.

So với linked list một node mỗi phần tử, số node mang con trỏ giảm khoảng B lần. Tuy nhiên, Python list trong mỗi block vẫn có overhead và dung lượng dự phòng; con số thực tế phụ thuộc runtime và kiểu phần tử.

## 7. Locality và hiệu năng thực tế

### 7.1. Locality trong một block

Khi duyệt block, các phần tử được lưu trong một vùng mảng liên tiếp. CPU có thể nạp nhiều dữ liệu gần nhau vào cache, giảm chi phí truy cập con trỏ so với linked list có mỗi node nằm ở một nơi khác.

~~~text
Linked list:
node -> node -> node -> node -> node
          mỗi bước có thể nhảy tới vùng nhớ khác

Unrolled list:
block [a b c d] -> block [e f g h]
       đọc liên tiếp       đọc liên tiếp
~~~

### 7.2. Không phải toàn bộ danh sách liên tiếp

Unrolled linked list không có một mảng liên tục chứa tất cả phần tử. Liên kết giữa block vẫn có thể dẫn tới vùng nhớ khác. Cấu trúc chỉ tăng locality trong từng block và giảm số lần nhảy con trỏ.

### 7.3. Khi nào có lợi?

- Duyệt tuần tự nhiều.
- Chèn/xóa cục bộ thường xuyên.
- Danh sách lớn, linked list thuần có overhead con trỏ cao.
- Không thể hoặc không muốn dịch chuyển toàn bộ phần tử như mảng động.
- Các thao tác thường diễn ra quanh một vị trí hoặc một vùng lân cận.

### 7.4. Khi nào không có lợi?

- Cần truy cập ngẫu nhiên O(1) như array.
- Cần chèn/xóa O(1) khi đã có iterator tới đúng phần tử; linked list thuần có thể phù hợp hơn.
- Danh sách nhỏ đến mức overhead quản lý block lớn hơn lợi ích.
- Dữ liệu cần một vùng liên tục duy nhất để truyền cho API native.
- Cần tìm theo chỉ số rất thường xuyên nhưng chưa có chỉ mục ở cấp block.

## 8. Tăng tốc tìm block bằng cấu trúc tăng cường

### 8.1. Vấn đề của danh sách block thuần

Trong cài đặt ở trên, muốn tìm phần tử theo chỉ số i, ta phải đếm số phần tử qua các block từ đầu hoặc cuối. Chi phí O(m) vẫn tăng theo số block.

Nếu ứng dụng gọi get/insert/delete theo chỉ số rất nhiều, việc đi qua liên kết có thể trở thành nút thắt.

### 8.2. Lưu số phần tử của cây con

Có thể đặt các block vào một cây tìm kiếm cân bằng. Mỗi node của cây đại diện cho một block và lưu:

- Kích thước block hiện tại.
- Tổng số phần tử ở cây con trái.
- Tổng số phần tử ở cây con phải.
- Các liên kết cây và metadata cân bằng.

Để tìm chỉ số i:

1. So i với tổng số phần tử ở cây con trái.
2. Nếu i nhỏ hơn tổng đó, đi trái.
3. Nếu i nằm sau cây con trái nhưng trong block hiện tại, truy cập phần tử cục bộ.
4. Nếu i nằm sau block hiện tại, trừ số phần tử trái và kích thước block rồi đi phải.

Đây là cách dùng **subtree size augmentation** để tìm block theo thứ hạng.

### 8.3. Độ phức tạp khi có cây chỉ mục

Nếu cây chỉ mục cân bằng có m block:

- Tìm block: O(log m).
- Truy cập phần tử trong block: O(1).
- Chèn/xóa cục bộ: O(B), cộng chi phí cập nhật cây O(log m).
- Split/merge block: thêm hoặc bỏ một node trong cây, vẫn O(log m) nếu cây hỗ trợ cập nhật cân bằng.

Khi đó, chèn/xóa theo chỉ số có thể đạt:

\[
O(\log(n/B)+B).
\]

Cấu trúc này phức tạp hơn vì mỗi split/merge phải cập nhật cả danh sách liên kết và cây chỉ mục. Cần giữ nhất quán giữa thứ tự block trong list và thứ tự block trong cây.

### 8.4. Những cấu trúc liên quan

Ý tưởng lưu các block và metadata về số phần tử còn xuất hiện trong:

- B-tree và B+ tree.
- Rope dùng cho văn bản.
- Finger tree hoặc sequence tree.
- Các cây cân bằng có subtree size.
- Một số cấu trúc lưu trữ trang (page-based storage).

Unrolled linked list thuần là nền tảng đơn giản; khi cần tìm theo thứ hạng nhanh, ta có thể tăng cường cấp độ block bằng một cây.

## 9. So sánh với các cấu trúc tuần tự khác

| Tiêu chí | Dynamic array | Linked list | Unrolled linked list | B-tree/sequence tree |
| --- | --- | --- | --- | --- |
| Lưu trữ | Một mảng động | Một node mỗi phần tử | Một mảng nhỏ mỗi block | Node chứa nhiều khóa/con |
| Truy cập theo chỉ số | O(1) | O(n) | O(n/B) nếu không có index | O(log n) tùy cấu trúc |
| Chèn/xóa giữa | O(n) dịch chuyển | O(1) nếu có node | O(n/B+B) | Thường O(log n) |
| Duyệt tuần tự | O(n), locality tốt | O(n), pointer chasing | O(n), locality theo block | O(n) |
| Overhead liên kết | Thấp | Cao | Trung bình/thấp hơn list thuần | Phụ thuộc node |
| Cấp phát | Có thể resize mảng lớn | Từng node | Từng block | Từng node/trang |

Các cận trong bảng giả định linked list đã có con trỏ tới node cần sửa và B là block size. Unrolled linked list thuần không có chỉ mục thứ hạng nên truy cập theo chỉ số vẫn phải tìm block.

### 9.1. So với dynamic array

Dynamic array có truy cập chỉ số O(1) và locality rất tốt. Nhưng chèn ở đầu hoặc giữa phải dịch chuyển O(n) phần tử. Unrolled list giảm phạm vi dịch chuyển xuống một block và chỉ phải thay đổi một số liên kết khi split/merge.

### 9.2. So với linked list

Linked list có thể chèn/xóa O(1) khi đã biết node. Nhưng tìm node theo chỉ số O(n), và mỗi phần tử cần node riêng. Unrolled list giảm số node, tăng locality, đổi lại phải dịch chuyển phần tử trong block và có thể cần cân bằng.

### 9.3. So với B-tree

B-tree cũng gom nhiều khóa/con vào một node để giảm chiều cao và tận dụng page/cache. Tuy nhiên B-tree duy trì một cấu trúc cây nhiều nhánh, thường có quy tắc cân bằng chặt hơn. Unrolled linked list thuần chỉ liên kết block theo thứ tự; muốn tìm theo chỉ số nhanh cần bổ sung cây chỉ mục hoặc metadata.

## 10. Các tình huống sử dụng

### 10.1. Bộ đệm văn bản và rope

Một cấu trúc văn bản có thể lưu các đoạn ký tự trong block. Chèn hoặc xóa cục bộ chỉ dịch chuyển ký tự trong một block và điều chỉnh liên kết block lân cận. Với văn bản rất lớn và chỉnh sửa tại nhiều vị trí, rope hoặc cây sequence có thể mở rộng ý tưởng này bằng chỉ mục theo độ dài.

### 10.2. Hàng đợi hoặc danh sách có thao tác hai đầu

Nếu workload chủ yếu thêm/xóa ở đầu hoặc cuối, block giúp giảm số node và tăng locality. Tuy nhiên, deque chuyên dụng thường là lựa chọn đơn giản hơn nếu không cần thao tác chèn giữa.

### 10.3. Lưu trữ theo trang

Một trang dữ liệu có thể chứa nhiều bản ghi liên tiếp; các trang được nối hoặc được chỉ mục bởi cây. Đây là mô hình gần với cách block storage và B-tree tổ chức dữ liệu.

### 10.4. Danh sách phần tử lớn với cập nhật cục bộ

Khi phần tử có kích thước nhỏ và nhiều thao tác gần nhau, block giúp giảm chi phí quản lý node riêng lẻ. Nếu cần tìm theo giá trị, vẫn cần tìm tuyến tính hoặc một chỉ mục bổ sung.

## 11. Các lỗi thường gặp

**Lỗi 1 — Để block vượt sức chứa B.** Mỗi lần chèn phải kiểm tra overflow và split khi cần.

**Lỗi 2 — Không giữ mức lấp đầy tối thiểu.** Xóa liên tục có thể tạo nhiều block rất nhỏ, làm tăng số liên kết và giảm locality.

**Lỗi 3 — Split lệch quá nhiều.** Chia B+1 phần tử thành hai phần gần bằng nhau giúp cả hai block còn chỗ cho cập nhật tiếp theo.

**Lỗi 4 — Merge dù tổng phần tử vượt B.** Phải redistribute khi không thể gộp trong một block.

**Lỗi 5 — Quên cập nhật prev/next ở cả hai phía.** Một liên kết sai có thể khiến duyệt xuôi đúng nhưng duyệt ngược hỏng, hoặc làm mất block khỏi danh sách.

**Lỗi 6 — Quên cập nhật head hoặc tail.** Xóa block đầu/cuối phải đổi con trỏ tương ứng.

**Lỗi 7 — Không cập nhật tổng size.** size phải bằng tổng số phần tử trong mọi block.

**Lỗi 8 — Nhầm chỉ số toàn cục với offset cục bộ.** Khi đi qua một block, phải trừ đúng số phần tử của block đó.

**Lỗi 9 — Chỉ kiểm tra block vừa sửa.** Nên kiểm tra cả liên kết và occupancy của toàn danh sách trong test/debug.

**Lỗi 10 — Chọn B quá nhỏ.** Số block và số lần pointer traversal tăng.

**Lỗi 11 — Chọn B quá lớn.** Chèn/xóa trong block phải dịch chuyển nhiều phần tử.

**Lỗi 12 — Kỳ vọng truy cập chỉ số O(1).** Unrolled linked list thuần vẫn phải tìm block; cần cây chỉ mục nếu muốn O(log m).

**Lỗi 13 — Coi block list là một mảng liên tục toàn cục.** Chỉ phần tử trong cùng block mới liên tiếp; giữa các block vẫn có liên kết.

**Lỗi 14 — Sửa danh sách trong khi đang duyệt mà không có quy ước iterator.** Split/merge có thể làm thay đổi node kế tiếp; API cần quy định iterator có còn hợp lệ sau mutation hay không.

## 12. Bài tập vận dụng có đáp án

Giả sử B = 4, min_load = 2 và danh sách ban đầu gồm:

~~~text
[1, 2, 3] <-> [4, 5, 6, 7]
~~~

### Bài 1 — Số block

Danh sách có bao nhiêu block?

**Đáp án:** 2 block.

### Bài 2 — Sức chứa

Một block có thể chứa tối đa bao nhiêu phần tử?

**Đáp án:** 4 phần tử.

### Bài 3 — Chèn vào block còn chỗ

Chèn 8 vào cuối block thứ hai. Điều gì xảy ra?

**Đáp án:** Block có 5 phần tử, vượt B nên split thành hai block gần bằng nhau.

### Bài 4 — Chèn tại ranh giới

Chèn x tại chỉ số toàn cục 3. Phần tử mới đứng trước hay sau phần tử ở chỉ số 3 cũ?

**Đáp án:** Đứng trước phần tử cũ ở chỉ số 3; offset cục bộ là 0 của block thứ hai.

### Bài 5 — Xóa và underflow

Một block có [4,5], xóa 4. Block còn bao nhiêu phần tử?

**Đáp án:** Một phần tử, thấp hơn min_load = 2 nên phải rebalance nếu còn block bên cạnh.

### Bài 6 — Merge

Block thiếu một phần tử và block bên cạnh có [1,2]. Tổng sau khi ghép không vượt B. Nên làm gì?

**Đáp án:** Merge thành một block rồi unlink block bị loại.

### Bài 7 — Redistribute

Hai block có tổng 5 phần tử và B = 4. Có thể merge không?

**Đáp án:** Không. Phải chia lại thành hai block, ví dụ 2 và 3 phần tử.

### Bài 8 — Số block

Với n = 1.000 và B = 20, số block có bậc xấp xỉ bao nhiêu khi đã cân bằng?

**Đáp án:** Khoảng 50 block, bỏ qua chênh lệch ở biên.

### Bài 9 — Tìm theo chỉ số

Nếu không có cây chỉ mục, tìm block theo chỉ số có độ phức tạp gì?

**Đáp án:** O(m), với m là số block; xấp xỉ O(n/B).

### Bài 10 — Chèn giữa

Vì sao chèn theo chỉ số có chi phí O(n/B+B)?

**Đáp án:** Tìm block cần O(n/B); dịch chuyển trong block và cân bằng cục bộ cần O(B).

### Bài 11 — Locality

Lợi ích locality của unrolled linked list đến từ đâu?

**Đáp án:** Các phần tử trong cùng block nằm liên tiếp trong một mảng nhỏ, giảm số lần nhảy con trỏ khi duyệt.

### Bài 12 — So với linked list

Vì sao unrolled list thường cần ít node hơn linked list cơ bản?

**Đáp án:** Mỗi node chứa nhiều phần tử thay vì một phần tử.

### Bài 13 — Tăng tốc chỉ số

Muốn tìm block theo chỉ số trong O(log m), có thể bổ sung thông tin gì?

**Đáp án:** Cây cân bằng lưu subtree size hoặc tổng số phần tử trong các cây con.

### Bài 14 — Chọn cấu trúc

Ứng dụng cần truy cập chỉ số ngẫu nhiên O(1) rất thường xuyên và ít chèn giữa. Cấu trúc nào phù hợp hơn?

**Đáp án:** Dynamic array thường phù hợp hơn vì truy cập chỉ số trực tiếp O(1).

## 13. Quy trình chọn kích thước block và cấu trúc

Trước khi triển khai, hãy xác định:

1. **Kích thước dữ liệu:** n dự kiến là bao nhiêu?
2. **Tần suất truy cập chỉ số:** get/set có chiếm phần lớn workload không?
3. **Tần suất cập nhật:** chèn/xóa ở đầu, cuối hay giữa?
4. **Mức độ cục bộ:** các thao tác có thường diễn ra gần vị trí trước đó không?
5. **Kích thước phần tử:** phần tử là số nhỏ, object lớn hay chuỗi?
6. **Block size B:** cần cân bằng số block với chi phí dịch chuyển trong block.
7. **Occupancy:** dùng min_load khoảng B/2 để hạn chế block quá thưa.
8. **Chỉ mục block:** có cần cây lưu subtree size để tìm theo thứ hạng nhanh không?
9. **Iterator:** quy định hành vi khi split/merge trong lúc duyệt.
10. **Benchmark:** đo workload thực tế với nhiều B thay vì chỉ dựa vào Big-O.

Quy tắc thực hành:

- Chọn **dynamic array** nếu truy cập chỉ số O(1) và duyệt tuần tự là trọng tâm.
- Chọn **linked list** nếu đã có node/iterator và cần nối hoặc xóa node O(1), không cần truy cập chỉ số thường xuyên.
- Chọn **unrolled linked list** nếu muốn giảm node overhead, tăng locality và chấp nhận tìm block theo liên kết.
- Chọn **unrolled list + cây chỉ mục** nếu cần thao tác theo thứ hạng nhanh hơn nhưng vẫn muốn lưu phần tử thành block.
- Chọn **B-tree/rope/sequence tree** nếu cần cấu trúc nhiều tầng, dữ liệu lớn và cập nhật theo vị trí với chỉ mục cân bằng.

## 14. Tổng kết

**Unrolled linked list** lưu nhiều phần tử liên tiếp trong mỗi block và nối các block bằng con trỏ. Cấu trúc kết hợp locality của mảng nhỏ với khả năng thêm/bỏ block của danh sách liên kết.

Với block size B, số block được giữ ở cỡ O(n/B) nhờ split khi overflow và merge/redistribute khi underflow. Duyệt toàn bộ tốn O(n); tìm block theo chỉ số trong danh sách thuần tốn O(n/B); chèn/xóa theo chỉ số tốn O(n/B+B) do phải tìm block và dịch chuyển phần tử cục bộ. Append có thể O(1) amortized khi truy cập trực tiếp tail và B cố định.

Nếu cần truy cập theo thứ hạng nhanh, hãy bổ sung cây chỉ mục lưu subtree size để tìm block trong O(log(n/B)). Việc này làm cấu trúc phức tạp hơn vì danh sách block và cây chỉ mục phải luôn đồng bộ.

Hãy nhớ ba điểm: **mảng nhỏ bên trong block, liên kết giữa các block, và split/merge để giữ sức chứa cân bằng**. Chọn B theo workload và đo hiệu năng thực tế; unrolled list hữu ích khi muốn dung hòa locality với cập nhật cục bộ.
