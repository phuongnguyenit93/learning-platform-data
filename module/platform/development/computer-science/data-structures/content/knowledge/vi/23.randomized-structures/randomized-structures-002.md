# Skip list và các tầng liên kết bỏ qua

> **Học phần:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Phạm vi:** Xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị. Học bất biến, thao tác và độ phức tạp về thời gian, bộ nhớ để lựa chọn cấu trúc phù hợp với từng bài toán.  
> **Chương:** Cấu trúc ngẫu nhiên

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích skip list là danh sách có thứ tự được bổ sung nhiều tầng liên kết.
2. Mô tả vai trò của tầng cơ sở, các tầng chỉ mục và nút sentinel.
3. Hiểu cách chọn chiều cao nút bằng phân phối hình học.
4. Thực hiện tìm kiếm, chèn và xóa bằng cách đi từ tầng cao xuống tầng thấp.
5. Phân biệt độ phức tạp kỳ vọng với trường hợp xấu nhất.
6. Cài đặt ordered set bằng skip list trong Python.
7. Phát biểu và kiểm tra các bất biến về thứ tự, tầng và con trỏ.
8. Chọn skip list hoặc cấu trúc khác dựa trên kiểu truy vấn và yêu cầu cập nhật.

## 1. Bài toán: duy trì tập khóa có thứ tự

Giả sử ta cần lưu các khóa số nguyên và hỗ trợ:

- Tìm khóa có tồn tại không.
- Chèn khóa mới.
- Xóa khóa.
- Duyệt các khóa theo thứ tự tăng dần.
- Tìm khóa nhỏ nhất không nhỏ hơn một giá trị cho trước.

Một danh sách liên kết đơn giữ được thứ tự, nhưng tìm kiếm phải đi lần lượt từ đầu, tốn O(n). Cây tìm kiếm cân bằng hỗ trợ các thao tác theo O(log n), nhưng cần quy tắc xoay và duy trì cân bằng.

**Skip list** là một lựa chọn khác: nó giữ danh sách liên kết có thứ tự ở tầng thấp nhất, rồi thêm các tầng liên kết thưa hơn để bỏ qua nhiều nút trong mỗi bước tìm kiếm.

Ý tưởng:

- Tầng 0 chứa tất cả các khóa.
- Một phần các nút ở tầng 0 được nâng lên tầng 1.
- Một phần nhỏ hơn nữa được nâng lên tầng 2, rồi tầng 3...
- Khi tìm kiếm, ta đi ngang ở tầng cao nhất có thể; khi không thể đi tiếp, ta đi xuống một tầng.

Nhờ các bước nhảy, số nút cần xét thường tăng theo logarit của số phần tử.

## 2. Cấu trúc các tầng

Ví dụ một skip list với các khóa 3, 6, 9, 12, 17, 21, 25:

~~~text
Tầng 3:  HEAD --------------------> 17 ----------------> NIL
Tầng 2:  HEAD --------> 9 -------> 17 ----------------> NIL
Tầng 1:  HEAD -> 6 ---> 9 -------> 17 ------> 25 -----> NIL
Tầng 0:  HEAD -> 3 -> 6 -> 9 -> 12 -> 17 -> 21 -> 25 -> NIL
~~~

Tầng cao là các danh sách con của tầng thấp:

- Mọi nút xuất hiện ở tầng 3 cũng xuất hiện ở tầng 2, 1 và 0.
- Mọi nút ở tầng 2 cũng xuất hiện ở tầng 1 và 0.
- Tầng 0 chứa toàn bộ phần tử theo thứ tự.

Mỗi nút có một mảng con trỏ forward. Phần tử ở vị trí i trỏ tới nút tiếp theo ở tầng i.

### 2.1. Tầng cơ sở

Tầng 0 là danh sách liên kết có thứ tự đầy đủ:

~~~text
HEAD -> 3 -> 6 -> 9 -> 12 -> 17 -> 21 -> 25 -> NIL
~~~

Nó là nguồn dữ liệu nền tảng. Nếu bỏ mọi tầng cao, skip list vẫn còn một danh sách liên kết đúng nhưng tìm kiếm O(n).

### 2.2. Tầng chỉ mục

Tầng 1, 2, 3... chứa một tập con các nút ở tầng dưới. Các tầng này đóng vai trò chỉ mục, giúp nhảy qua những đoạn của danh sách cơ sở.

Khi tìm khóa 21:

1. Ở tầng cao, đi đến nút 17 vì 17 nhỏ hơn 21.
2. Không có nút tiếp theo ở tầng đó phù hợp, đi xuống tầng thấp hơn.
3. Tiếp tục đi ngang qua các nút có khóa nhỏ hơn 21.
4. Ở tầng 0, xác nhận nút kế tiếp có khóa 21.

### 2.3. Sentinel HEAD và NIL

Skip list thường dùng một nút đầu đặc biệt HEAD (header). HEAD không đại diện cho khóa người dùng; nó có con trỏ tới đầu mỗi tầng.

Cuối danh sách dùng None hoặc một sentinel NIL để biểu thị không còn nút tiếp theo. Cài đặt Python dưới đây dùng None.

Header có chiều cao bằng số tầng tối đa để thuật toán luôn bắt đầu từ tầng cao nhất có thể.

## 3. Nút và chiều cao

Mỗi nút lưu:

- key: khóa dùng để sắp xếp.
- value: giá trị đi kèm nếu triển khai map.
- forward: mảng con trỏ tới nút tiếp theo ở từng tầng mà nút tham gia.

Chiều cao của nút là số tầng mà nó xuất hiện. Nếu một nút có chiều cao h thì:

~~~text
len(node.forward) = h
~~~

Ví dụ:

~~~text
Node 9:  forward[0] -> nút tiếp theo ở tầng 0
         forward[1] -> nút tiếp theo ở tầng 1
         forward[2] -> nút tiếp theo ở tầng 2
~~~

Nút 9 có chiều cao 3, nghĩa là xuất hiện ở các tầng 0, 1 và 2.

### 3.1. Chiều cao không được thay đổi sau khi chèn

Trong skip list cơ bản, chiều cao được chọn khi tạo nút và giữ nguyên trong suốt vòng đời nút. Khi xóa nút, ta gỡ nó khỏi mọi tầng mà nó tham gia.

Nếu cập nhật chiều cao tùy ý mà không sửa mọi liên kết liên quan, cấu trúc các tầng sẽ bị hỏng.

### 3.2. Bất biến bao hàm giữa các tầng

Nếu một nút xuất hiện ở tầng i thì nó cũng phải xuất hiện ở mọi tầng thấp hơn:

~~~text
node at level i
    => node at levels 0, 1, ..., i-1
~~~

Đây là lý do một nút chỉ cần một mảng forward liên tục từ 0 tới height-1, không có lỗ trống.

## 4. Chọn chiều cao bằng ngẫu nhiên

Khi chèn một khóa mới, skip list chọn chiều cao của nút bằng phép thử ngẫu nhiên.

Một cách phổ biến:

1. Bắt đầu ở chiều cao 1.
2. Với xác suất p, nâng nút lên thêm một tầng.
3. Lặp lại cho tới khi phép thử thất bại hoặc chạm giới hạn max_level.

Với p = 1/2:

- Xác suất chiều cao ít nhất 1: 1.
- Xác suất chiều cao ít nhất 2: 1/2.
- Xác suất chiều cao ít nhất 3: 1/4.
- Xác suất chiều cao ít nhất 4: 1/8.

Tổng quát:

~~~text
P(H >= h) = p^(h-1), với h >= 1
~~~

Trong đó H là chiều cao nút.

### 4.1. Phân phối hình học

Xác suất một nút có chiều cao đúng h là:

~~~text
P(H = h) = (1-p) * p^(h-1)
~~~

với h chưa chạm giới hạn tối đa. Nếu đạt max_level, xác suất còn lại được gom vào chiều cao tối đa.

Với p = 1/2:

| Chiều cao | Xác suất lý tưởng |
| --- | --- |
| 1 | 1/2 |
| 2 | 1/4 |
| 3 | 1/8 |
| 4 | 1/16 |

Các nút cao hiếm hơn nút thấp. Điều này tạo ra các tầng thưa dần.

### 4.2. Số nút kỳ vọng ở mỗi tầng

Với n nút được chèn:

~~~text
Số nút kỳ vọng ở tầng i = n * p^i
~~~

Nếu p = 1/2:

~~~text
Tầng 0: n
Tầng 1: n/2
Tầng 2: n/4
Tầng 3: n/8
~~~

Vì số nút giảm theo cấp số nhân, tổng số nút xuất hiện qua mọi tầng có kỳ vọng:

~~~text
n + np + np^2 + ... = n / (1-p)
~~~

Đây là O(n) khi p là hằng số nhỏ hơn 1. Với p = 1/2, số lần xuất hiện nút qua các tầng có kỳ vọng khoảng 2n.

### 4.3. Chọn p

Giá trị p ảnh hưởng tới số tầng, số con trỏ và số bước đi ngang:

- p nhỏ: tầng cao thưa hơn, ít con trỏ hơn nhưng có thể phải đi ngang nhiều hơn ở tầng thấp.
- p lớn: tầng cao dày hơn, có thể giảm số bước ngang nhưng tăng bộ nhớ con trỏ và số tầng trung bình.

Các cài đặt thường dùng p = 1/2 hoặc p = 1/4. Không có một giá trị tối ưu cho mọi workload; cần cân nhắc chi phí bộ nhớ và phân bố truy vấn.

## 5. Tìm kiếm: search và lower_bound

Tìm kiếm bắt đầu ở HEAD tại tầng cao nhất:

1. Nếu nút tiếp theo tồn tại và khóa của nó nhỏ hơn khóa cần tìm, đi sang phải.
2. Nếu không thể đi tiếp mà vẫn không vượt khóa, đi xuống tầng thấp hơn.
3. Ở tầng 0, nút tiếp theo chính là ứng viên đầu tiên có khóa không nhỏ hơn khóa cần tìm.
4. So sánh ứng viên với khóa để xác định có tồn tại chính xác hay không.

Ví dụ tìm 17:

~~~text
Tầng cao:  HEAD --------> 17
                         |
Tầng thấp: HEAD -> 3 -> 6 -> 9 -> 12 -> 17
~~~

Nếu tìm 15, thuật toán dừng ở predecessor 12 rồi kiểm tra nút kế tiếp 17. Vì 17 khác 15 nên khóa không tồn tại.

### 5.1. Mã giả

~~~text
current = head
for level từ tầng cao nhất xuống 0:
    while current.forward[level] tồn tại
          và current.forward[level].key < key:
        current = current.forward[level]

candidate = current.forward[0]
return candidate nếu candidate.key == key
~~~

### 5.2. Lower bound

Skip list có thứ tự có thể trả về nút đầu tiên có khóa lớn hơn hoặc bằng key. Đây là lower_bound:

~~~text
lower_bound(x) = min { key trong list | key >= x }
~~~

Nếu không có khóa nào đạt điều kiện, trả None.

Lower bound hữu ích cho:

- Tìm phần tử kế tiếp theo thứ tự.
- Tìm khoảng khóa bắt đầu từ một mốc.
- Truy vấn range scan.
- Xác định vị trí chèn một khóa mới.

## 6. Chèn khóa: insert

Để chèn khóa x:

1. Tìm predecessor của x ở từng tầng.
2. Lưu các predecessor đó vào mảng update.
3. Nếu nút tầng 0 kế tiếp có khóa x, áp dụng chính sách khóa trùng.
4. Chọn chiều cao ngẫu nhiên cho nút mới.
5. Nếu chiều cao vượt current_level, dùng HEAD làm predecessor cho các tầng mới.
6. Nối nút mới vào từng tầng mà nó tham gia.

Ví dụ chèn 15 vào:

~~~text
HEAD -> 3 -> 6 -> 9 -> 12 -> 17 -> 21
~~~

Nếu nút mới có chiều cao 2:

~~~text
Tầng 1: HEAD -> 6 -> 9 -> 12 -> 15 -> 21
Tầng 0: HEAD -> 3 -> 6 -> 9 -> 12 -> 15 -> 17 -> 21
~~~

Các predecessor được tìm một lần; sau đó ta sửa forward pointer ở các tầng tương ứng.

### 6.1. Mảng update

Với mỗi tầng i, update[i] là nút đứng ngay trước vị trí chèn ở tầng i.

Nếu nút mới có chiều cao h, ta nối:

~~~text
new.forward[i] = update[i].forward[i]
update[i].forward[i] = new
~~~

cho i từ 0 tới h-1.

### 6.2. Chính sách khóa trùng

Có hai API phổ biến:

- **Ordered set:** khóa chỉ xuất hiện một lần; insert khóa trùng trả False.
- **Ordered map:** mỗi khóa có một value; insert khóa trùng cập nhật value hoặc trả trạng thái cập nhật.

Bài này cài đặt ordered set để tập trung vào cấu trúc tầng. Nếu muốn map, thêm trường value và quy định rõ cách cập nhật.

## 7. Xóa khóa: delete

Để xóa khóa x:

1. Tìm predecessor ở mọi tầng và lưu vào update.
2. Kiểm tra nút kế tiếp ở tầng 0 có đúng khóa x không.
3. Nếu không tồn tại, trả False.
4. Với từng tầng mà nút x tham gia, bỏ qua x bằng cách nối predecessor tới nút sau x.
5. Nếu tầng cao nhất không còn nút nào ngoài HEAD, giảm current_level.

Ví dụ:

~~~text
Trước:
Tầng 1: HEAD -> 6 -> 12 -> 17 -> NIL
Tầng 0: HEAD -> 3 -> 6 -> 9 -> 12 -> 17 -> NIL

Xóa 12:
Tầng 1: HEAD -> 6 ------> 17 -> NIL
Tầng 0: HEAD -> 3 -> 6 -> 9 -> 17 -> NIL
~~~

Nút 12 bị gỡ khỏi cả tầng 1 và tầng 0 vì nó tham gia hai tầng đó.

### 7.1. Vì sao phải cập nhật mọi tầng của nút?

Nếu chỉ xóa liên kết ở tầng 0 mà bỏ lại con trỏ tầng 1, tìm kiếm có thể nhảy tới nút đã xóa. Ngược lại, nếu chỉ xóa tầng cao mà quên tầng 0, khóa vẫn còn trong danh sách cơ sở.

### 7.2. Thu hẹp chiều cao hiện tại

Sau khi xóa, nếu HEAD không còn nút tiếp theo ở current_level, tầng đó rỗng. Ta giảm current_level cho tới khi tìm được tầng không rỗng hoặc về tầng 0.

Không cần thu nhỏ mảng forward của HEAD; chỉ cần cập nhật current_level.

## 8. Cài đặt skip list bằng Python

Ta xây dựng một **ordered set** với khóa có thể so sánh bằng toán tử < và ==. Mỗi nút lưu một mảng forward có độ dài bằng chiều cao của nó.

### 8.1. Lớp nút

~~~python
class _Node:
    __slots__ = ("key", "forward")

    def __init__(self, key, height):
        self.key = key
        self.forward = [None] * height
~~~

Thuộc tính **__slots__** giảm overhead thuộc tính của mỗi nút trong Python. Nó không thay đổi thuật toán.

### 8.2. Lớp SkipList

~~~python
import random


class SkipList:
    def __init__(self, p=0.5, max_level=32, seed=None):
        if not 0 < p < 1:
            raise ValueError("p must be between 0 and 1")
        if (
            not isinstance(max_level, int)
            or isinstance(max_level, bool)
            or max_level < 1
        ):
            raise ValueError("max_level must be at least 1")

        self.p = p
        self.max_level = max_level
        self._rng = random.Random(seed)

        self.head = _Node(None, max_level)
        self.level = 1
        self._size = 0

    def __len__(self):
        return self._size

    def _random_height(self):
        height = 1
        while (
            height < self.max_level
            and self._rng.random() < self.p
        ):
            height += 1
        return height

    def _find_predecessors(self, key):
        if key is None:
            raise ValueError("None is reserved for the end marker")

        update = [None] * self.level
        current = self.head

        for level in range(self.level - 1, -1, -1):
            while (
                current.forward[level] is not None
                and current.forward[level].key < key
            ):
                current = current.forward[level]
            update[level] = current

        candidate = current.forward[0]
        return update, candidate

    def search(self, key):
        _, candidate = self._find_predecessors(key)
        return (
            candidate is not None
            and candidate.key == key
        )

    def lower_bound(self, key):
        """Trả khóa nhỏ nhất >= key; None nếu không có."""
        _, candidate = self._find_predecessors(key)
        return None if candidate is None else candidate.key

    def insert(self, key):
        update, candidate = self._find_predecessors(key)

        if candidate is not None and candidate.key == key:
            return False

        height = self._random_height()

        if height > self.level:
            for level in range(self.level, height):
                update.append(self.head)
            self.level = height

        node = _Node(key, height)
        for level in range(height):
            node.forward[level] = update[level].forward[level]
            update[level].forward[level] = node

        self._size += 1
        return True

    def delete(self, key):
        update, candidate = self._find_predecessors(key)

        if candidate is None or candidate.key != key:
            return False

        for level in range(len(candidate.forward)):
            if update[level].forward[level] is candidate:
                update[level].forward[level] = candidate.forward[level]

        self._size -= 1

        while (
            self.level > 1
            and self.head.forward[self.level - 1] is None
        ):
            self.level -= 1

        return True

    def __contains__(self, key):
        return self.search(key)

    def __iter__(self):
        current = self.head.forward[0]
        while current is not None:
            yield current.key
            current = current.forward[0]

    def first(self):
        node = self.head.forward[0]
        return None if node is None else node.key

    def last(self):
        if self._size == 0:
            return None

        current = self.head
        for level in range(self.level - 1, -1, -1):
            while current.forward[level] is not None:
                current = current.forward[level]
        return current.key
~~~

### 8.3. Ví dụ sử dụng

~~~python
items = SkipList(seed=7)

for key in (12, 3, 21, 9, 17, 6):
    items.insert(key)

assert list(items) == [3, 6, 9, 12, 17, 21]
assert items.search(12)
assert not items.search(15)
assert items.lower_bound(10) == 12
assert items.lower_bound(21) == 21
assert items.lower_bound(22) is None
assert items.first() == 3
assert items.last() == 21

assert items.delete(12)
assert not items.delete(12)
assert list(items) == [3, 6, 9, 17, 21]
~~~

Seed giúp tái lập chuỗi chiều cao trong test và debug. Trong ứng dụng thông thường, không cần cố định seed nếu không có yêu cầu tái lập.

### 8.4. Hợp đồng khóa

SkipList ở đây yêu cầu:

- Khóa hỗ trợ so sánh thứ tự nhất quán.
- Quan hệ < phải tạo thứ tự nghiêm ngặt; phép == phải nhất quán với quan hệ thứ tự đó.
- Khóa không thay đổi theo cách làm thay đổi kết quả so sánh trong khi đang được lưu.
- Một khóa chỉ xuất hiện một lần.
- None được dành cho con trỏ kết thúc và không nên dùng làm khóa trong cài đặt này.

Python cho phép một số kiểu dữ liệu không thể so sánh với nhau. Ví dụ, so sánh int với str bằng < sẽ phát sinh TypeError. Giá trị như NaN cũng không tạo thứ tự thông thường vì so sánh với chính nó không cho kết quả bằng. Nếu cần nhiều kiểu khóa, hãy chuẩn hóa chúng về một kiểu hoặc truyền một hàm key/comparator nhất quán.

## 9. Theo dõi một lần tìm kiếm

Giả sử tầng 0 chứa:

~~~text
3 -> 6 -> 9 -> 12 -> 17 -> 21 -> 25
~~~

Tầng 1 chứa:

~~~text
6 -> 9 -> 17 -> 25
~~~

Tầng 2 chứa:

~~~text
9 -> 17
~~~

Tìm lower_bound(20):

1. Bắt đầu HEAD ở tầng 2, đi đến 9.
2. 17 nhỏ hơn 20, đi đến 17.
3. Nút kế tiếp ở tầng 2 không còn hoặc có khóa lớn hơn 20; đi xuống tầng 1.
4. Không thể đi tiếp qua 25 vì 25 lớn hơn 20; đi xuống tầng 0.
5. Nút kế tiếp là 21, đây là khóa đầu tiên không nhỏ hơn 20.

Kết quả lower_bound là 21. Search(20) trả False.

Điểm quan trọng: thuật toán không quay lại HEAD ở mỗi tầng. Nó giữ nút predecessor hiện tại rồi tiếp tục từ vị trí đó khi đi xuống.

## 10. Phân tích độ phức tạp

Gọi n là số khóa và p là xác suất nâng một nút lên tầng tiếp theo.

Với cách chọn chiều cao hình học và các lựa chọn độc lập:

| Thao tác | Độ phức tạp kỳ vọng | Trường hợp xấu nhất |
| --- | --- | --- |
| Search | O(log n) | O(n) |
| Lower bound | O(log n) | O(n) |
| Insert | O(log n) | O(n) |
| Delete | O(log n) | O(n) |
| First | O(1) | O(1) |
| Last | O(log n) | O(n) |
| Duyệt toàn bộ | O(n) | O(n) |

### 10.1. Vì sao chiều cao kỳ vọng là O(log n)?

Xác suất một nút có chiều cao ít nhất h là p^(h-1). Số nút kỳ vọng ở tầng h-1 là:

~~~text
n * p^(h-1)
~~~

Khi h tăng theo log_{1/p}(n), số nút kỳ vọng ở tầng đó giảm xuống cỡ hằng số. Vì thế số tầng có ý nghĩa thường tỷ lệ với logarit của n.

Với p = 1/2:

~~~text
log_{1/p}(n) = log2(n)
~~~

Trong tìm kiếm, ta đi qua một số bước ngang kỳ vọng hữu hạn ở mỗi tầng, rồi giảm một tầng. Số tầng kỳ vọng O(log n), nên tổng số bước kỳ vọng O(log n).

Một cách nhìn khác là khi đi ngược từ một nút ở tầng cao xuống tầng thấp, số nút phải đi ngang trước khi gặp một nút được nâng lên tầng tiếp theo có phân phối hình học, với kỳ vọng hằng số khi p cố định. Có O(log_{1/p} n) tầng có ý nghĩa, nên tổng số bước ngang kỳ vọng O(log n) với p là hằng số.

### 10.2. Vì sao worst-case vẫn là O(n)?

Chiều cao được chọn ngẫu nhiên chứ không được cân bằng bằng một bất biến xác định như AVL hoặc red-black tree.

Một chuỗi lựa chọn không thuận lợi có thể khiến mọi nút chỉ xuất hiện ở tầng 0:

~~~text
HEAD -> 1 -> 2 -> 3 -> 4 -> ... -> n
~~~

Khi đó tìm khóa cuối phải đi O(n) bước. Xác suất tình huống này thấp với p hợp lý, nhưng không bằng 0.

Vì vậy, O(log n) là cận **kỳ vọng**, không phải worst-case guarantee.

### 10.3. Bộ nhớ

Chiều cao H có kỳ vọng:

~~~text
E[H] = 1 + p + p^2 + ... = 1/(1-p)
~~~

Với n nút, tổng số forward pointer kỳ vọng:

~~~text
E[pointers] = n/(1-p)
~~~

Do đó bộ nhớ kỳ vọng O(n) với p cố định nhỏ hơn 1. Với p = 1/2, mỗi nút có trung bình khoảng hai con trỏ forward. Khi chiều cao bị chặn ở max_level, kỳ vọng chính xác là:

~~~text
E[H] = 1 + p + ... + p^(max_level-1)
     = (1 - p^max_level) / (1-p)
~~~

Nó không vượt quá 1/(1-p).

Với giới hạn max_level, số con trỏ worst-case bị chặn bởi O(n * max_level).

### 10.4. Ảnh hưởng của max_level

max_level là giới hạn an toàn cho chiều cao. Nếu chọn quá thấp so với log_{1/p}(n), tầng trên cùng có thể chứa nhiều nút và lợi ích bỏ qua giảm.

Một quy tắc chọn là:

~~~text
max_level >= ceil(log_{1/p}(n)) + safety_margin
~~~

Trong code, mặc định 32 phù hợp cho quy mô lớn với p = 1/2, nhưng hệ thống có n rất lớn hoặc p khác cần chọn lại. Giới hạn cao hơn một chút chỉ làm tăng kích thước header, không buộc mọi nút phải có nhiều con trỏ.

## 11. Bất biến và kiểm tra cấu trúc

Một skip list hợp lệ cần giữ các bất biến sau:

1. Tầng 0 chứa mọi khóa đúng một lần.
2. Khóa tăng nghiêm ngặt khi đi từ trái sang phải ở mỗi tầng.
3. Mọi nút xuất hiện ở tầng i cũng xuất hiện ở tất cả tầng thấp hơn.
4. Mỗi forward pointer ở tầng i trỏ tới một nút có chiều cao ít nhất i+1.
5. Không có chu trình trong một tầng.
6. HEAD có đủ con trỏ cho max_level tầng.
7. level bằng tầng cao nhất đang có ít nhất một nút, hoặc bằng 1 khi danh sách rỗng.
8. _size bằng số nút ở tầng 0.

### 11.1. Hàm kiểm tra bất biến

~~~python
def validate_skip_list(skip_list):
    assert 1 <= skip_list.level <= skip_list.max_level
    assert len(skip_list.head.forward) == skip_list.max_level

    nodes_by_level = []

    for level in range(skip_list.level):
        seen = set()
        nodes = set()
        current = skip_list.head.forward[level]
        previous_key = None
        has_previous = False

        while current is not None:
            assert current not in seen, "cycle in a level"
            seen.add(current)
            nodes.add(current)

            assert len(current.forward) > level
            if has_previous:
                assert previous_key < current.key

            previous_key = current.key
            has_previous = True
            current = current.forward[level]

        nodes_by_level.append(nodes)

    if skip_list.level == 1:
        if skip_list._size == 0:
            assert skip_list.head.forward[0] is None
    else:
        assert skip_list.head.forward[skip_list.level - 1] is not None

    for level in range(1, skip_list.level):
        assert nodes_by_level[level] <= nodes_by_level[level - 1]

    assert len(nodes_by_level[0]) == skip_list._size
    return True
~~~

Validator dùng set các object node để kiểm tra tầng cao là tập con của tầng thấp. Nó chạy O(T), với T là tổng số lần xuất hiện nút qua mọi tầng, tức O(n) kỳ vọng khi p cố định.

Trong code production, validator thường chỉ chạy trong test/debug vì nó phải duyệt toàn bộ cấu trúc.

### 11.2. Vì sao phải kiểm tra thứ tự ở mọi tầng?

Tầng cao là danh sách con của tầng thấp nhưng vẫn phải được sắp xếp. Nếu một forward pointer ở tầng cao nối sai thứ tự, tìm kiếm có thể bỏ qua khóa cần tìm dù tầng 0 vẫn còn đúng.

Kiểm tra chỉ tầng 0 không đủ để phát hiện lỗi trong các tầng chỉ mục.

## 12. Kiểm thử thao tác và chính sách khóa trùng

### 12.1. Test rỗng, phần tử đầu và cuối

~~~python
items = SkipList(seed=1)

assert len(items) == 0
assert items.first() is None
assert items.last() is None
assert items.lower_bound(10) is None
assert not items.search(10)
assert not items.delete(10)
assert validate_skip_list(items)

items.insert(10)
assert items.first() == 10
assert items.last() == 10
assert list(items) == [10]
assert validate_skip_list(items)
~~~

### 12.2. Test khóa trùng

~~~python
items = SkipList(seed=2)

assert items.insert(5)
assert not items.insert(5)
assert len(items) == 1
assert list(items) == [5]
assert validate_skip_list(items)
~~~

Ordered set không tạo nút thứ hai cho cùng khóa. Nếu muốn lưu nhiều giá trị cùng khóa, hãy dùng ordered map với danh sách value tại một node hoặc định nghĩa khóa phụ để phân biệt bản ghi.

### 12.3. Test xóa theo thứ tự khác nhau

~~~python
items = SkipList(seed=3)
for key in (8, 2, 10, 4, 6):
    items.insert(key)

for key in (2, 10, 8, 4, 6):
    assert items.delete(key)
    assert validate_skip_list(items)

assert len(items) == 0
assert list(items) == []
assert items.first() is None
assert items.last() is None
~~~

Test này kiểm tra cả trường hợp xóa nút có chiều cao khác nhau và việc hạ current level khi các tầng trên cùng trở nên rỗng.

### 12.4. Đối chiếu với set và sorted

Trong kiểm thử, dùng set làm mô hình tham chiếu cho membership và sorted(set) làm kết quả duyệt:

~~~python
reference = set()
items = SkipList(seed=11)

operations = [
    ("insert", 7),
    ("insert", 2),
    ("insert", 9),
    ("insert", 7),
    ("delete", 2),
    ("insert", 5),
    ("delete", 4),
]

for operation, key in operations:
    if operation == "insert":
        expected = key not in reference
        assert items.insert(key) == expected
        reference.add(key)
    else:
        expected = key in reference
        assert items.delete(key) == expected
        reference.discard(key)

    assert list(items) == sorted(reference)
    assert len(items) == len(reference)
    assert validate_skip_list(items)
~~~

### 12.5. Tính tái lập của seed

Hai skip list khởi tạo với cùng seed và cùng thứ tự insert sẽ chọn cùng chuỗi chiều cao trong cùng môi trường Python:

~~~python
a = SkipList(seed=99)
b = SkipList(seed=99)

for key in (4, 1, 8, 3, 7):
    a.insert(key)
    b.insert(key)

assert list(a) == list(b)
assert a.level == b.level
~~~

Không nên phụ thuộc vào chiều cao ngẫu nhiên cụ thể trong test nghiệp vụ trừ khi test đang kiểm tra chính bộ sinh ngẫu nhiên. Hợp đồng chính là thứ tự và kết quả thao tác.

## 13. Skip list so với các cấu trúc có thứ tự khác

| Cấu trúc | Search | Insert | Delete | Duyệt theo thứ tự | Worst-case |
| --- | --- | --- | --- | --- | --- |
| Danh sách liên kết có thứ tự | O(n) | O(n) để tìm vị trí | O(n) để tìm nút | O(n) | O(n) cho search/update |
| Skip list | O(log n) kỳ vọng | O(log n) kỳ vọng | O(log n) kỳ vọng | O(n) | O(n) |
| AVL / Red-black tree | O(log n) | O(log n) | O(log n) | O(n) | O(log n) |
| Hash set/map | O(1) trung bình | O(1) trung bình | O(1) trung bình | Không có thứ tự tự nhiên | O(n) trong trường hợp xấu của hash |
| Mảng đã sắp xếp | O(log n) | O(n) | O(n) | O(n) | O(n) cho cập nhật |

### 13.1. Khi nào skip list phù hợp?

- Cần ordered set/map với thao tác tìm, chèn và xóa thường xuyên.
- Cần lower_bound, predecessor/successor hoặc duyệt một khoảng khóa.
- Muốn cấu trúc đơn giản hơn cây cân bằng có xoay.
- Chấp nhận hiệu năng kỳ vọng và trường hợp xấu nhất O(n).
- Có thể dùng bộ nhớ con trỏ bổ sung để đổi lấy thao tác tìm nhanh hơn danh sách liên kết.

### 13.2. Khi nào cây cân bằng phù hợp hơn?

Nếu cần bảo đảm worst-case O(log n), cây AVL hoặc red-black tree có cận xác định tốt hơn. Skip list có hiệu năng kỳ vọng tốt nhưng không bảo đảm tuyệt đối trước mọi chuỗi ngẫu nhiên.

### 13.3. Khi nào hash map phù hợp hơn?

Nếu chỉ cần tìm chính xác theo khóa và không cần thứ tự, hash map thường có thao tác trung bình O(1) và ít phải duyệt qua nhiều con trỏ tầng.

### 13.4. Skip list có tự hỗ trợ rank/select không?

Skip list cơ bản trong bài chỉ lưu forward pointer. Để tìm phần tử thứ k hoặc rank của một khóa trong O(log n) kỳ vọng, mỗi liên kết tầng thường cần lưu thêm **span**: số nút tầng 0 bị bỏ qua bởi liên kết đó.

Khi chèn/xóa, span phải được cập nhật cùng forward pointer. Không thể suy ra rank chính xác chỉ bằng chiều cao nút.

## 14. Những lỗi thường gặp

1. **Cho rằng mọi nút có mặt ở mọi tầng:** chỉ tầng 0 chứa toàn bộ nút.
2. **Quên tính chiều cao là số tầng:** node cao 3 có forward[0], forward[1], forward[2].
3. **Đi ngang khi khóa tiếp theo lớn hơn khóa cần tìm:** phải dừng và đi xuống tầng thấp hơn.
4. **Quay lại HEAD ở mỗi tầng:** làm mất vị trí đã tìm được và tăng chi phí không cần thiết.
5. **Chèn nhưng không cập nhật mọi tầng:** có thể làm tầng cao trỏ sai hoặc tầng thấp bỏ sót nút.
6. **Xóa chỉ ở tầng 0:** các tầng trên có thể còn con trỏ tới nút đã xóa.
7. **Không lưu predecessor ở từng tầng:** phải tìm lại vị trí nhiều lần.
8. **Không hạ current_level sau xóa:** cấu trúc vẫn đúng nhưng bắt đầu tìm ở các tầng rỗng không cần thiết.
9. **Chọn p = 0 hoặc p = 1:** một giá trị tạo toàn nút thấp, giá trị kia khiến mọi nút cố lên mức tối đa; code cần ràng buộc 0 < p < 1.
10. **Chọn max_level quá thấp:** tầng trên cùng trở nên quá dày khi n tăng lớn.
11. **Coi O(log n) là worst-case:** skip list chỉ có bảo đảm kỳ vọng với lựa chọn chiều cao ngẫu nhiên.
12. **Không quy định khóa trùng:** có thể vô tình tạo nhiều node cho cùng một key trong ordered set.
13. **Dùng khóa có thứ tự không nhất quán:** các tầng không thể duy trì thứ tự nếu comparator thay đổi trong lúc lưu.
14. **Dùng seed cố định trong production mà không hiểu mục đích:** cấu trúc vẫn đúng nhưng chuỗi chiều cao có thể dự đoán được; seed cố định chủ yếu hữu ích cho test tái lập.
15. **Cho rằng skip list cơ bản hỗ trợ rank/select:** cần lưu span hoặc metadata bổ sung.

## 15. Bài tập tự luyện

**Câu 1.** Skip list khác danh sách liên kết đơn ở điểm nào?

**Câu 2.** Vai trò của tầng 0 là gì?

**Câu 3.** Nếu một nút có chiều cao 4, nó có những con trỏ forward nào?

**Câu 4.** Vì sao nút ở tầng 3 cũng phải xuất hiện ở tầng 0, 1 và 2?

**Câu 5.** Với xác suất nâng tầng p, xác suất một nút có chiều cao ít nhất h là bao nhiêu?

**Câu 6.** Với p = 1/2, xác suất một nút có chiều cao ít nhất 4 là bao nhiêu?

**Câu 7.** Vì sao số nút kỳ vọng ở tầng i là n * p^i?

**Câu 8.** Khi tìm kiếm, tại sao phải đi ngang khi khóa kế tiếp nhỏ hơn khóa cần tìm?

**Câu 9.** Mảng update lưu thông tin gì trong thao tác insert/delete?

**Câu 10.** Vì sao xóa một nút phải cập nhật mọi tầng mà nút tham gia?

**Câu 11.** Vì sao skip list có search O(log n) kỳ vọng nhưng O(n) worst-case?

**Câu 12.** Số forward pointer kỳ vọng của n nút là bao nhiêu theo p?

**Câu 13.** max_level quá thấp ảnh hưởng thế nào đến tìm kiếm?

**Câu 14.** Skip list cơ bản có hỗ trợ rank/select O(log n) không? Cần bổ sung gì?

**Câu 15.** Khi nào cây AVL hoặc red-black tree phù hợp hơn skip list?

**Câu 16.** Vì sao dùng seed cố định hữu ích trong kiểm thử?

<details>
<summary>Gợi ý đáp án</summary>

1. Skip list thêm nhiều tầng liên kết thưa để nhảy qua nhiều nút; danh sách đơn chỉ có một tầng.
2. Tầng 0 chứa mọi khóa theo thứ tự và là danh sách cơ sở.
3. forward[0], forward[1], forward[2], forward[3].
4. Các tầng là danh sách con lồng nhau; đường đi ở tầng cao phải tương thích với mọi tầng thấp.
5. P(H >= h) = p^(h-1).
6. (1/2)^3 = 1/8.
7. Mỗi nút được nâng qua i lần độc lập, mỗi lần có xác suất p; xác suất ở tầng i là p^i.
8. Vì mọi khóa nhỏ hơn khóa cần tìm đều đứng trước vị trí lower_bound; đi ngang giúp tiến gần predecessor.
9. update[i] là nút đứng ngay trước vị trí chèn/xóa ở tầng i.
10. Nếu bỏ sót tầng, con trỏ ở tầng đó có thể vẫn trỏ tới nút đã xóa hoặc tầng không phản ánh cùng tập khóa.
11. Chiều cao ngẫu nhiên thường tạo O(log n) tầng, nhưng một chuỗi lựa chọn bất lợi có thể khiến mọi nút chỉ ở tầng 0.
12. n/(1-p) theo mô hình chiều cao hình học không giới hạn; giới hạn max_level làm kỳ vọng nhỏ hơn hoặc bằng giá trị này.
13. Tầng trên cùng có thể quá dày, làm tăng số bước ngang và giảm lợi ích skip.
14. Không. Cần lưu span/số nút bị bỏ qua trên từng liên kết và cập nhật span khi chèn/xóa.
15. Khi yêu cầu worst-case O(log n) có bảo đảm.
16. Để tái lập chuỗi chiều cao và kết quả cấu trúc trong test/debug.

</details>

## Ghi nhớ

**Skip list** duy trì một danh sách có thứ tự ở tầng 0 và các tầng liên kết thưa hơn ở phía trên. Chiều cao mỗi nút được chọn theo phân phối hình học; xác suất xuất hiện ở tầng i là p^i. Khi tìm kiếm, chèn hoặc xóa, thuật toán đi từ tầng cao xuống thấp và lưu predecessor ở từng tầng để cập nhật forward pointer.

Với lựa chọn chiều cao ngẫu nhiên độc lập và max_level đủ lớn, search, lower_bound, insert và delete có thời gian O(log n) kỳ vọng; trường hợp xấu nhất vẫn O(n). Bộ nhớ kỳ vọng O(n/(1-p)). Skip list phù hợp cho ordered set/map cần cập nhật và truy vấn theo thứ tự; nếu cần worst-case O(log n), cân nhắc cây cân bằng. Muốn rank/select hiệu quả, phải bổ sung span cho các liên kết.
