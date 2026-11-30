# Lưu trữ liên tiếp và lưu trữ bằng các nút liên kết

> **Chương:** Bộ nhớ và biểu diễn  
> **Học phần:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

Một cấu trúc dữ liệu có thể cung cấp cùng một tập thao tác nhưng được tổ chức trong bộ nhớ theo những cách rất khác nhau. Ví dụ, một dãy `[A, B, C]` có thể nằm trong ba ô kế tiếp nhau của một vùng nhớ, hoặc được biểu diễn bằng ba nút rời rạc nối với nhau qua các tham chiếu. Người sử dụng vẫn thấy cùng thứ tự `A → B → C`, nhưng chi phí truy cập, thêm, xóa và mức sử dụng bộ nhớ có thể khác biệt đáng kể.

Bài này xây dựng nền tảng để lựa chọn biểu diễn cho **mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị**. Trọng tâm là mối quan hệ giữa vị trí dữ liệu trong bộ nhớ, cách tìm phần tử, bất biến biểu diễn, thời gian thực thi và bộ nhớ phụ.

## 1. Phân biệt dữ liệu trừu tượng với cách biểu diễn

**Cấu trúc dữ liệu trừu tượng** (*abstract data type*, ADT) mô tả các giá trị và thao tác được phép quan sát. **Biểu diễn trong bộ nhớ** quyết định những giá trị đó được lưu bằng ô nhớ, chỉ số, nút và tham chiếu ra sao.

Chẳng hạn một queue được đặc tả bằng hai thao tác cốt lõi:

- `enqueue(x)`: thêm `x` vào cuối.
- `dequeue()`: lấy và loại bỏ phần tử ở đầu.

Queue có thể được cài đặt bằng **mảng vòng** hoặc **danh sách liên kết có con trỏ đầu và cuối**. Cả hai phải duy trì thứ tự FIFO (*first in, first out*); không có yêu cầu queue bắt buộc phải dùng một kiểu lưu trữ nhất định.

Phân biệt ba mức độ sau sẽ tránh nhiều nhầm lẫn:

| Mức độ | Mô tả | Ví dụ |
|---|---|---|
| **ADT / hành vi** | Phần tử nào được trả về, thao tác nào được hỗ trợ. | Queue trả phần tử được thêm sớm nhất. |
| **Biểu diễn logic** | Các trường và quan hệ cấu thành cấu trúc. | `head`, `tail`, `size`; hay mảng `data` cùng chỉ số đầu. |
| **Bố trí vật lý** | Những ô nhớ hoặc đối tượng thực tế nằm ở đâu; có liên tiếp không. | Dãy slot liên tiếp, hoặc các đối tượng nút do bộ cấp phát đặt tại nhiều vị trí. |

Trong ngữ cảnh bài này, “**lưu trữ liên tiếp**” (*contiguous storage*) chỉ một vùng các slot có vị trí liền nhau theo cách biểu diễn đang xét. “**Lưu trữ bằng nút liên kết**” (*linked-node storage*) chỉ các phần tử có thông tin liên kết tới nút khác. **Một danh sách liên kết không nhất thiết có các nút nằm xa nhau về địa chỉ**, và một mảng tham chiếu liên tiếp không đồng nghĩa toàn bộ đối tượng được tham chiếu cũng nằm liên tiếp.

## 2. Lưu trữ liên tiếp hoạt động thế nào?

### 2.1. Định vị phần tử bằng phép tính địa chỉ

Giả sử một mảng kiểu dữ liệu có kích thước cố định `w` byte cho mỗi phần tử, bắt đầu tại địa chỉ `base`. Phần tử ở chỉ số `i` (đếm từ 0) có vị trí:

```text
address(A[i]) = base + i × w
```

Ví dụ minh họa với `base = 1000` và `w = 4 byte`:

```text
Chỉ số:       0         1         2         3
Giá trị:    [10]      [20]      [30]      [40]
Địa chỉ:    1000      1004      1008      1012
             └──────── các slot kề nhau ────────┘

A[2] nằm tại địa chỉ 1000 + 2 × 4 = 1008
```

Công thức này giải thích vì sao **truy cập theo chỉ số** của một mảng thực sự liên tiếp được xem là `O(1)`: không phải đi qua các phần tử trước để tìm `A[i]`. Nó cũng cho phép CPU đọc trước (*prefetch*) và sử dụng cache hiệu quả khi duyệt tuần tự, vì các phần tử gần nhau về địa chỉ.

Kết luận `O(1)` giả định truy cập bộ nhớ cơ bản có chi phí hằng số trong mô hình phân tích. Thời gian thực tế vẫn chịu tác động của cache, kích thước phần tử, mức độ tranh chấp bộ nhớ và hệ thống phần cứng.

### 2.2. Mảng kích thước cố định và mảng động

**Mảng kích thước cố định** có `capacity = C` slot được cấp trước. Chỉ số hợp lệ thường là `0 ≤ i < C`. Nếu chỉ dùng `n` slot đầu, ta cần phân biệt:

- `size = n`: số phần tử logic đang được sử dụng.
- `capacity = C`: số slot hiện có thể chứa mà không cấp lại bộ đệm.
- Bất biến cơ bản: `0 ≤ size ≤ capacity`.

**Mảng động** (*dynamic array*) giữ một bộ đệm liên tiếp nhưng tự mở rộng khi `size == capacity`. Một chính sách điển hình là cấp dung lượng mới lớn khoảng gấp đôi rồi **sao chép/chuyển** các phần tử hoặc các tham chiếu sang bộ đệm mới:

```text
Trước append(D):
size = 3, capacity = 3
[ A | B | C ]

Sau khi cần mở rộng (ví dụ capacity mới = 6):
size = 4, capacity = 6
[ A | B | C | D | _ | _ ]
      ↑ vùng đệm mới có thể nằm ở địa chỉ khác
```

Khi còn chỗ, thêm cuối chỉ cần ghi một phần tử và tăng `size`: `O(1)`. Khi cần mở rộng, phải xử lý `n` phần tử hiện có: **lần thêm đó** có thể tốn `O(n)`.

Nếu dung lượng tăng theo cấp số nhân (chẳng hạn nhân đôi), `n` lần thêm cuối từ mảng rỗng chỉ gây tổng số phần tử cần sao chép ở những lần mở rộng là `O(n)`. Vì thế, `append` có chi phí **khấu hao** (*amortized*) `O(1)` cho mỗi lần thêm, dù không phải mọi lần đều `O(1)` trong trường hợp xấu nhất.

> **Lưu ý:** Mảng động có thể thay đổi địa chỉ bộ đệm khi mở rộng; mã lưu con trỏ thô vào slot của bộ đệm cũ phải đặc biệt chú ý hiệu lực con trỏ. Trong ngôn ngữ quản lý bộ nhớ, việc di chuyển vật lý đối tượng còn phụ thuộc runtime, nhưng không làm thay đổi thứ tự logic của mảng.

### 2.3. Chèn và xóa giữa mảng

Giả sử đang có `[A, B, C, D]` và muốn chèn `X` trước `C`:

```text
Trước: [ A | B | C | D | _ ]
                    └── dịch C, D sang phải
Sau:   [ A | B | X | C | D ]
```

Dù đã dư `capacity`, các phần tử từ vị trí chèn đến cuối vẫn phải dịch để giữ thứ tự. Chèn/xóa ở đầu hoặc giữa mảng thường là `O(n)`, còn xóa cuối là `O(1)` nếu không phải thực hiện thao tác bổ sung tốn nhiều thời gian.

Việc truy cập theo chỉ số `O(1)` **không kéo theo** chèn/xóa ở chỉ số đó `O(1)`: tìm đúng vị trí và sắp xếp lại nội dung bộ đệm là hai công việc khác nhau.

## 3. Lưu trữ bằng nút liên kết hoạt động thế nào?

### 3.1. Nút chứa dữ liệu và liên kết

Danh sách liên kết đơn (*singly linked list*) thường có:

```text
head
 ↓
[ A | next ] ───▶ [ B | next ] ───▶ [ C | null ]
    0x8000            0x1A40            0xB200
```

Các địa chỉ giả lập trong sơ đồ cố ý không tăng đều. Mỗi nút giữ một giá trị và một tham chiếu tới nút kế tiếp; `head` trỏ tới nút đầu. Để đi tới phần tử chỉ số `i`, phải đi theo `next` từ `head` qua tối đa `i` liên kết:

```text
node = head
for _ in range(i):
    node = node.next
return node.value
```

Vì vậy, lấy phần tử thứ `i` tốn `O(i + 1)`, và trong trường hợp xấu nhất `O(n)`. Không có phép `base + i × w` áp dụng trực tiếp cho mọi nút khi bố trí rời rạc.

Danh sách liên kết kép (*doubly linked list*) thêm liên kết `prev` để đi ngược và xóa một nút đã biết trong `O(1)`, đổi lại tốn thêm một tham chiếu trên mỗi nút và cần cập nhật nhiều liên kết hơn.

### 3.2. Chèn, xóa bằng đổi liên kết

Giả sử đã có **tham chiếu tới nút B** và muốn chèn `X` sau B:

```text
Trước: A ──▶ B ──▶ C
Sau:   A ──▶ B ──▶ X ──▶ C
```

Trong danh sách liên kết đơn:

```text
x.next = b.next
b.next = x
```

Sau khi đã xác định `b` và có nút `x`, chỉ cần thay một số hữu hạn liên kết: **`O(1)`**, giả sử thao tác cấp phát một nút có chi phí hằng số. Nếu đầu vào chỉ là chỉ số `k` hoặc giá trị cần tìm, phải tính thêm thời gian duyệt đến nút trước vị trí đó: tổng cộng có thể vẫn là **`O(n)`**.

Đối với xóa phần tử ngay sau B, thao tác cơ bản là `b.next = b.next.next`; nhưng phải xử lý trường hợp `b.next` không tồn tại, cập nhật `tail` nếu xóa nút cuối và giải phóng/bỏ tham chiếu tới nút bị xóa theo mô hình quản lý bộ nhớ.

**Điều kiện chính xác để xóa `O(1)` rất quan trọng:** trong danh sách liên kết đơn, biết riêng nút cần xóa chưa luôn đủ; thường cần biết **nút đứng trước**. Với danh sách liên kết kép, có thể gỡ một nút đã biết trực tiếp bằng `prev`/`next` nếu thao tác được phép.

### 3.3. Đầu, cuối và bất biến liên kết

Một danh sách liên kết đơn có thể lưu thêm `tail` và `size` để hỗ trợ nối cuối nhanh. Các bất biến điển hình là:

```text
size >= 0

size == 0  =>  head == null và tail == null
size > 0   =>  head != null và tail != null
                tail.next == null

Đi theo next từ head đến null:
    gặp đúng size nút, không có chu trình
    nút cuối cùng chính là tail
```

Nếu chỉ có `head`, muốn nối cuối phải tìm nút cuối: `O(n)`. Nếu có `tail` hợp lệ, nối cuối: `O(1)`. Nhưng với **danh sách liên kết đơn** dù có `tail`, xóa phần tử cuối vẫn thường tốn `O(n)`, vì phải tìm nút ngay trước `tail`. Không nên suy từ chữ “linked list” ra một mức chi phí chung cho mọi thao tác.

## 4. So sánh chi phí thao tác

Bảng sau so sánh **mảng động duy trì thứ tự** và **danh sách liên kết đơn có cả `head`, `tail`, `size`**. `n` là số phần tử hiện có; các chi phí cập nhật danh sách liên kết giả định đã có tham chiếu cần thiết.

| Thao tác | Mảng động | Danh sách liên kết đơn | Điều kiện và lý do |
|---|---|---|---|
| Lấy phần tử ở chỉ số `i` | `O(1)` | `O(n)` xấu nhất | Mảng tính vị trí trực tiếp; danh sách cần đi theo `next`. |
| Duyệt đủ `n` phần tử | `O(n)` | `O(n)` | Số phần tử đọc giống nhau, nhưng hành vi cache khác. |
| Tìm giá trị trong dãy chưa sắp xếp | `O(n)` | `O(n)` | Trường hợp xấu nhất phải xem mọi phần tử. |
| Thêm vào đầu | `O(n)` | `O(1)` | Mảng phải dịch phần tử; danh sách đổi `head`. |
| Thêm vào cuối | `O(1)` khấu hao, `O(n)` ở lần cần mở rộng | `O(1)` | Danh sách có `tail`; mảng có thể phải cấp lại bộ đệm. |
| Chèn **sau vị trí đã biết** | `O(n)` xấu nhất | `O(1)` | Mảng dịch đuôi; danh sách đổi liên kết. |
| Chèn tại **chỉ số `k`** | `O(n)` xấu nhất | `O(n)` xấu nhất | Danh sách còn phải tìm nút trước `k`. |
| Xóa đầu | `O(n)` | `O(1)` | Mảng dịch trái; danh sách dời `head`. |
| Xóa cuối | `O(1)` khi không thu nhỏ bộ đệm | `O(n)` xấu nhất | Danh sách đơn phải tìm nút đứng trước `tail`. |
| Xóa **sau nút đã biết** | `O(n)` xấu nhất | `O(1)` | Có thể nối bỏ nút kế tiếp trong danh sách. |
| Bộ nhớ lưu `n` phần tử | `O(n)` tổng thể; có thể dư `capacity - n` slot | `O(n)` tổng thể; thêm trường `next`/metadata mỗi nút | Hằng số bộ nhớ có thể rất khác nhau. |

**Cách đọc bảng:** Hai thao tác cùng là `O(n)` vẫn có thể chênh lệch đáng kể về thời gian thực tế. Bảng độ phức tạp không tự mô tả tính cục bộ bộ nhớ, mức phân mảnh hay chi phí cấp phát. Đồng thời, việc một linked list chèn sau nút đã biết trong `O(1)` không có nghĩa “chèn ở vị trí bất kỳ” luôn là `O(1)`.

Nếu dùng **danh sách liên kết kép** và đã có chính nút cần xóa, việc gỡ nút có thể là `O(1)`; nếu phải tìm nút qua khóa hoặc chỉ số, tổng thao tác vẫn có thể là `O(n)`.

## 5. Hiệu năng thực tế: cache, cấp phát và chi phí bộ nhớ

### 5.1. Tính cục bộ bộ nhớ (*locality*)

Bộ nhớ đệm CPU thường truyền dữ liệu theo từng **cache line**, không nhất thiết mỗi lần chỉ lấy đúng một phần tử. Khi các phần tử nằm sát nhau:

- Đọc tuần tự có khả năng tận dụng nhiều phần tử trong cùng cache line.
- Bộ tiền nạp phần cứng có thể dự đoán mẫu truy cập tuần tự.
- Ít phải truy cập tới các vị trí bộ nhớ rời rạc hơn đối với cùng một dãy giá trị.

Ngược lại, một danh sách liên kết có thể cần lấy `next` của nút hiện tại **trước khi biết địa chỉ của nút sau** (*pointer chasing*). Nếu các nút phân tán trong bộ nhớ, mỗi lần duyệt có thể gặp thêm cache miss và độ trễ. Vì vậy, ngay cả khi cùng duyệt `O(n)`, một mảng số nguyên liên tiếp thường nhanh hơn nhiều so với danh sách các nút được cấp phát riêng lẻ.

Đây là xu hướng hiệu năng, **không phải định lý rằng mọi mảng luôn nhanh hơn mọi danh sách liên kết**. Kết quả còn phụ thuộc kiểu dữ liệu, bộ cấp phát, cách truy cập và môi trường chạy.

### 5.2. Chi phí cấp phát và phân mảnh

**Vùng liên tiếp** cần đủ dung lượng phù hợp cho bộ đệm. Mảng động đôi khi cấp lại một vùng lớn khi tăng dung lượng, có thể tạo ra một lần thêm chậm hơn bình thường. Phần dung lượng dự trữ chưa dùng chiếm bộ nhớ, nhưng đổi lại giảm số lần cấp phát.

**Nút liên kết** thường được cấp phát từng nút, giảm nhu cầu có một vùng lớn cho toàn bộ dãy, nhưng mỗi nút có thể đi kèm:

- Tham chiếu `next` (và `prev` với danh sách kép).
- Chi phí metadata/alignment của đối tượng và bộ cấp phát.
- Khả năng phân mảnh hoặc rải rác trong bộ nhớ, làm kém locality.

Trên hệ thống dùng con trỏ 64 bit, **một trường con trỏ** thường chiếm 8 byte, nhưng không được suy rằng “mỗi nút chỉ tốn thêm đúng 8 byte”. Kích thước thực tế còn tùy kiểu giá trị, căn chỉnh, runtime, allocator và cách bố trí đối tượng.

### 5.3. Tham chiếu và đối tượng trong Python

Phân biệt mô hình thuật toán với chi tiết ngôn ngữ:

```python
numbers = [10, 20, 30]  # list: dãy tham chiếu, không phải mảng int 32-bit thô

from array import array
packed = array("i", [10, 20, 30])  # vùng phần tử C signed int liên tiếp

print(numbers[1])        # 20
print(packed[1])         # 20
print(packed.itemsize)   # số byte cho một phần tử kiểu 'i' trên máy này
```

Trong **CPython**, phần slot của `list` được lưu như một mảng tham chiếu liên tiếp; bản thân các đối tượng `int` có thể nằm ở những vị trí khác. `array.array` lại lưu các giá trị số tương ứng trực tiếp trong vùng đệm liên tiếp theo kiểu phần tử đã chọn. Kích thước kiểu `"i"` cần xem `itemsize` thay vì mặc định mọi môi trường đều là 4 byte.

Với danh sách liên kết cài bằng các đối tượng Python, các tham chiếu `next` liên kết những đối tượng lại với nhau; biểu diễn này gần với mô hình nút nhưng chi phí đối tượng Python không tương đương một `struct` nhỏ trong C. Vì vậy, không so sánh byte/ phần tử giữa các ngôn ngữ bằng cùng một con số cố định.

## 6. Ví dụ thực hành: queue bằng nút liên kết

Để thấy rõ khi nào thay liên kết mang lại `O(1)`, ta cài đặt queue bằng danh sách liên kết đơn có `head`, `tail` và `size`. Kiểu dữ liệu này không áp đặt dung lượng tối đa; mỗi lần thêm thành công tạo một nút.

```python
from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, TypeVar

T = TypeVar("T")


@dataclass(slots=True)
class Node(Generic[T]):
    value: T
    next: Node[T] | None = None


class LinkedQueue(Generic[T]):
    def __init__(self) -> None:
        self._head: Node[T] | None = None
        self._tail: Node[T] | None = None
        self._size = 0

    def __len__(self) -> int:
        return self._size

    def enqueue(self, value: T) -> None:
        new_node = Node(value)
        if self._tail is None:
            self._head = new_node
        else:
            self._tail.next = new_node

        self._tail = new_node
        self._size += 1

    def dequeue(self) -> T:
        if self._head is None:
            raise IndexError("queue is empty")

        old_head = self._head
        self._head = old_head.next
        if self._head is None:
            self._tail = None

        self._size -= 1
        return old_head.value


q = LinkedQueue[str]()
q.enqueue("A")
q.enqueue("B")
q.enqueue("C")
assert len(q) == 3
assert q.dequeue() == "A"
assert q.dequeue() == "B"
q.enqueue("D")
assert [q.dequeue(), q.dequeue()] == ["C", "D"]
assert len(q) == 0
```

Mã trên dùng cú pháp Python 3.10+ (với `dataclass(slots=True)`). Việc loại bỏ nút đầu chỉ thay `head`, rồi đặt `tail = None` nếu hàng đợi trở nên rỗng. Không có bước dịch toàn bộ các phần tử.

### 6.1. Theo dõi biểu diễn trước và sau

```text
Ban đầu: head = null, tail = null, size = 0

enqueue(A):
    head ──▶ [A | null] ◀── tail, size = 1

enqueue(B):
    head ──▶ [A | next] ──▶ [B | null] ◀── tail, size = 2

dequeue() trả về A:
    head ──▶ [B | null] ◀── tail, size = 1

dequeue() trả về B:
    head = null, tail = null, size = 0
```

**Bất biến cần duy trì** là: `size = 0` khi và chỉ khi `head = tail = None`; khi có phần tử, các nút đi từ `head` tới `tail` tạo thành một chuỗi không chu trình, gồm đúng `size` nút, và `tail.next = None`.

**Hậu điều kiện của `enqueue(x)`:** dãy queue trừu tượng sau bằng dãy trước nối thêm `[x]`. **Hậu điều kiện của `dequeue()` khi không rỗng:** trả về phần tử đầu cũ, và dãy sau bằng dãy cũ bỏ phần tử đầu. Khi rỗng, thao tác ném `IndexError` mà không thay đổi trạng thái.

**Chi phí:** `enqueue` và `dequeue` là `O(1)` theo số phần tử `n`, với giả định chi phí cấp phát một nút được xem là hằng số; `len` là `O(1)`. Bộ nhớ lưu nội dung `n` nút là `O(n)`, kèm overhead liên kết và đối tượng.

Mã phục vụ minh họa, chưa triển khai kiểm tra bất biến bằng cách duyệt hết chuỗi. Nếu thêm hàm kiểm tra `O(n)` vào cuối **mọi** thao tác, chi phí chạy của thao tác khi bật kiểm tra cũng sẽ tăng lên `O(n)`.

## 7. Mô hình hóa thay đổi bộ nhớ và các tình huống lỗi

### 7.1. Thứ tự cập nhật liên kết

Để thêm `X` sau `B`, trình tự an toàn là:

```text
new.next = B.next
B.next = new
```

Nếu làm ngược lại:

```text
B.next = new
new.next = B.next
```

thì dòng thứ hai có thể khiến `new.next` trỏ về chính `new`, tạo chu trình và làm mất đường đi tới phần còn lại của danh sách. Một lỗi rất nhỏ ở thứ tự gán có thể phá **bất biến không chu trình** và làm vòng lặp duyệt bị kẹt.

Với danh sách kép, thêm hoặc gỡ nút còn phải cập nhật đồng bộ cả `prev` và `next`. Với mảng động, thay vì liên kết, lỗi thường gặp là sai chỉ số, dịch sai hướng, hoặc không cập nhật `size` khi chèn/xóa.

### 7.2. Vòng đời đối tượng và liên kết còn hiệu lực

Trong ngôn ngữ quản lý bộ nhớ thủ công (như C), giải phóng một nút mà vẫn để nút khác tham chiếu tới địa chỉ của nó gây nguy cơ **con trỏ treo** (*dangling pointer*) và truy cập vùng nhớ không còn hợp lệ. Quên giải phóng các nút không còn dùng có thể gây rò rỉ bộ nhớ.

Trong ngôn ngữ có bộ gom rác, vòng đời đối tượng được quản lý tự động nhưng sai liên kết vẫn làm cấu trúc hỏng: một chu trình ngoài dự kiến có thể khiến việc duyệt không dừng; một tham chiếu giữ lại có thể làm đối tượng tiếp tục tồn tại. Cần phân biệt **đúng đắn về cấu trúc** với **quản lý vòng đời bộ nhớ**.

### 7.3. Tính ổn định khi thay đổi dung lượng

Ở một mảng động, khi bộ đệm phải cấp lại, vị trí vật lý của slot có thể thay đổi. Ở danh sách liên kết, thêm nút vào giữa thường không đòi di chuyển nội dung những nút hiện có. Tuy vậy, điều này không đồng nghĩa mọi địa chỉ vật lý của đối tượng luôn cố định trong mọi runtime (chẳng hạn runtime có cơ chế di chuyển đối tượng).

Đối với iterator, reference hay con trỏ đang giữ, phải tuân theo **quy tắc hiệu lực** của ngôn ngữ và container cụ thể; không được suy luận từ sơ đồ trừu tượng rằng mọi iterator vẫn hợp lệ sau thao tác thay đổi cấu trúc.

## 8. Lựa chọn cách biểu diễn cho từng bài toán

### 8.1. Stack và queue

- **Stack:** mảng động hỗ trợ `push`/`pop` cuối hiệu quả; danh sách liên kết đơn cũng có thể thêm/xóa đầu trong `O(1)`. Mảng thường có locality tốt hơn; danh sách không cần tăng một bộ đệm liên tiếp lớn.
- **Queue:** xóa đầu một mảng thường làm dịch `O(n)`, nhưng **mảng vòng** với chỉ số `head`/`tail` xử lý `enqueue`/`dequeue` trong `O(1)`, giống queue liên kết có `head` và `tail`. Kết luận “queue dùng mảng thì dequeue luôn `O(n)`” là sai vì bỏ qua mảng vòng.
- Queue trên mảng vòng dung lượng cố định phù hợp khi cần giới hạn bộ nhớ và tránh cấp phát nút trên mỗi lần thêm. Queue liên kết phù hợp khi số phần tử biến động và cần không phụ thuộc một capacity cố định, trong giới hạn bộ nhớ sẵn có.

### 8.2. Heap và cây tìm kiếm

- **Binary heap** thường được biểu diễn bằng mảng: nút ở chỉ số `i` có con ở `2i + 1` và `2i + 2` (đánh số từ 0), cha ở `(i - 1) // 2` với `i > 0`. Tính chất gần hoàn chỉnh của heap giúp bỏ các con trỏ tới con; các thao tác điều chỉnh heap thường đi qua chiều cao `O(log n)`.
- **Cây tìm kiếm nhị phân (BST)** thường dùng nút với liên kết `left`, `right` vì hình dạng nhánh thay đổi theo chèn/xóa và không nhất thiết gần hoàn chỉnh. Thêm các trường `parent`, độ cao hoặc màu tùy biến thể. BST chỉ đạt tìm kiếm `O(log n)` trong trường hợp xấu nhất nếu có điều kiện cân bằng thích hợp; dùng nút liên kết không tự mang lại giới hạn ấy.
- Cây cũng có thể được cài bằng chỉ số vào mảng/pool nút; “cây” là quan hệ logic cha–con, không bắt buộc mỗi nút phải là một lần cấp phát độc lập.

### 8.3. Bảng băm và đồ thị

- **Bảng băm địa chỉ mở** (*open addressing*) thường dùng một mảng bucket/slot để dò tìm; locality có thể tốt nhưng cần quản lý slot trống, slot đã xóa và hệ số tải. **Separate chaining** lưu nhiều phần tử trên mỗi bucket bằng các chuỗi hay container khác; chuỗi đó có thể dùng nút liên kết, mảng động hoặc cấu trúc khác.
- **Đồ thị:** “danh sách kề” (*adjacency list*) nghĩa là mỗi đỉnh lưu tập đỉnh/cạnh kề. Tập này **có thể là mảng động** hoặc danh sách nút liên kết; tên “list” trong “adjacency list” không bắt buộc chọn linked list. Nếu cần quét láng giềng của một đỉnh, mảng các đỉnh kề thường có lợi về locality.
- Khi cần dữ liệu đồ thị rất lớn và phần lớn thời gian dùng để quét cạnh, biểu diễn nén như **CSR (Compressed Sparse Row)** lưu offset và các chỉ số láng giềng trong các mảng liên tiếp; đổi lại chèn/xóa cạnh động thường phức tạp hoặc tốn kém hơn.

### 8.4. Những tình huống điển hình

| Nhu cầu thực tế | Biểu diễn thường phù hợp | Lý do |
|---|---|---|
| Đọc ngẫu nhiên phần tử thứ `i` liên tục | Mảng / mảng động | Truy cập theo chỉ số `O(1)`, locality tốt. |
| Lưu hàng triệu giá trị số để duyệt tuần tự | Vùng số liên tiếp, mảng kiểu cố định | Hạn chế overhead tham chiếu/đối tượng cho từng phần tử. |
| Thêm/xóa đầu liên tục, không cần truy cập chỉ số | Danh sách liên kết, hoặc deque tối ưu | Tránh dịch `O(n)` của mảng đơn giản. |
| Duy trì hàng đợi có giới hạn rõ ràng | Mảng vòng | FIFO `O(1)`, bộ nhớ cấp phát trước. |
| Xóa/di chuyển một mục đã có tham chiếu nút, ví dụ trong LRU cache | Danh sách liên kết kép kết hợp bảng băm | Bảng băm tìm nút theo khóa, danh sách kép tháo/nối nút `O(1)` kỳ vọng theo hợp đồng. |
| Cần priority queue dạng binary heap | Mảng động | Quan hệ cha–con biểu diễn bằng chỉ số, ít overhead con trỏ. |
| Nhiều lượt duyệt láng giềng trên đồ thị ít thay đổi | Danh sách kề bằng mảng, hoặc CSR | Khả năng quét nhanh, dữ liệu tập trung. |

**Tiêu chí lựa chọn:** thao tác nào diễn ra nhiều nhất, có cần tìm theo chỉ số không, đã có tham chiếu nút hay phải tìm từ đầu, tần suất thay đổi kích thước, giới hạn bộ nhớ, và mức độ quan trọng của cache. Nên cân nhắc cả chi phí duy trì bất biến, xử lý lỗi và độ phức tạp cài đặt.

## 9. Phân tích một quyết định thiết kế

Giả sử ứng dụng thu thập `n` mẫu nhiệt độ theo thời gian. Cứ mỗi giây thêm một giá trị, mỗi phút quét toàn bộ dữ liệu để tính thống kê; thỉnh thoảng người dùng yêu cầu giá trị thứ `k`.

1. **Hành vi mong muốn:** `append`, duyệt tuần tự và truy cập theo chỉ số. Không cần chèn/xóa giữa chuỗi.
2. **Đánh giá mảng động:** `append` khấu hao `O(1)`; truy cập thứ `k` là `O(1)`; duyệt `O(n)` với locality tốt.
3. **Đánh giá danh sách liên kết:** thêm cuối là `O(1)` nếu giữ `tail`, nhưng truy cập thứ `k` là `O(n)`; nhiều nút rời rạc tăng chi phí cấp phát và có thể gây cache miss khi quét.
4. **Lựa chọn:** dùng mảng động; nếu mẫu là số có cùng kiểu và cần tiết kiệm bộ nhớ, cân nhắc mảng kiểu cố định hoặc buffer số liên tiếp.

Ngược lại, nếu ứng dụng duy trì một danh sách tác vụ đang chạy mà mỗi tác vụ đã có **tham chiếu trực tiếp tới nút của chính nó**, và thường xuyên phải rút nút khỏi giữa hoặc chuyển nút lên đầu, danh sách liên kết kép có thể phù hợp. Nếu chỉ biết mã tác vụ, cần cấu trúc tra cứu kèm theo (ví dụ bảng băm) để tránh bước tìm `O(n)`.

## 10. Sai lầm thường gặp

| Khẳng định dễ gây nhầm | Cách hiểu chính xác |
|---|---|
| “Mảng có phần tử nằm cạnh nhau nên mọi đối tượng cũng cạnh nhau.” | Với mảng tham chiếu như `list` trong CPython, **các slot tham chiếu** cạnh nhau; các đối tượng được trỏ tới có thể nằm ở nơi khác. |
| “Linked list chèn/xóa ở đâu cũng `O(1)`.” | Chỉ đúng với các thao tác đã có sẵn nút/nút đứng trước thích hợp; tìm vị trí có thể `O(n)`. |
| “Mảng động `append` luôn `O(1)`.” | `O(1)` **khấu hao** khi tăng dung lượng theo cấp số nhân; một lần mở rộng có thể `O(n)`. |
| “Độ phức tạp `O(n)` của hai cách duyệt nghĩa là chạy nhanh như nhau.” | Cache locality, cấp phát và overhead đối tượng khiến hằng số khác nhau đáng kể. |
| “Queue dùng mảng nên xóa đầu là `O(n)`.” | Mảng vòng dời chỉ số đầu thay vì dời mọi phần tử, đạt `O(1)` khi cài đúng. |
| “Có `tail` thì danh sách đơn xóa cuối `O(1)`.” | Cần tìm nút trước `tail`, thường `O(n)` nếu không có liên kết ngược. |
| “Đồ thị có danh sách kề nghĩa là mỗi đỉnh dùng linked list.” | Danh sách kề là mô hình chứa các láng giềng; có thể dùng mảng, linked list hoặc CSR. |
| “Thay đổi liên kết trong nút không ảnh hưởng tới các nút khác.” | Sai thứ tự cập nhật có thể làm mất đoạn còn lại, tạo chu trình hoặc khiến `head`/`tail` sai. |

## 11. Câu hỏi tự luyện và gợi ý

**Bài 1 — Tính địa chỉ.** Một mảng giá trị có kích thước cố định 8 byte, bắt đầu tại `base = 4096`. Địa chỉ phần tử ở chỉ số `7` là bao nhiêu? Thao tác này cần duyệt qua mấy phần tử trước đó?

*Gợi ý:* `4096 + 7 × 8 = 4152`; không cần duyệt phần tử trước, nên truy cập theo chỉ số `O(1)`.

**Bài 2 — Truy cập giữa dãy.** Với `n = 100000`, yêu cầu lấy ngẫu nhiên phần tử thứ `k` hàng nghìn lần mỗi giây. Vì sao mảng động thường phù hợp hơn danh sách liên kết, kể cả khi cả hai đều có thể lưu đủ dữ liệu?

*Gợi ý:* Mảng tính vị trí trực tiếp `O(1)`; linked list đi từ `head` tới `k` trong `O(k)` và có thể gặp nhiều lần truy cập bộ nhớ rời rạc.

**Bài 3 — Xóa cuối danh sách.** Cho danh sách liên kết đơn có `head` và `tail`. Có thể xóa nút cuối trong `O(1)` chỉ với hai tham chiếu này không? Nếu đổi sang danh sách liên kết kép thì điều gì thay đổi?

*Gợi ý:* Danh sách đơn thông thường vẫn phải tìm nút trước `tail`: `O(n)`. Danh sách kép có thể lấy `tail.prev` để gỡ đuôi trong `O(1)`, với điều kiện bất biến liên kết ngược được duy trì.

**Bài 4 — Bộ nhớ và thao tác.** Một nhóm cho rằng luôn nên dùng linked list vì “không cần cấp mảng lớn, chèn rất nhanh”. Đưa ra một phản ví dụ có mô hình thao tác cụ thể.

*Gợi ý:* Dữ liệu log chỉ thêm cuối, quét toàn bộ và truy cập theo chỉ số; mảng động thường có locality và truy cập ngẫu nhiên tốt hơn, trong khi `append` vẫn `O(1)` khấu hao.

**Bài 5 — Bảo toàn bất biến.** Sau khi `dequeue()` lấy phần tử duy nhất của một linked queue, lập trình viên chỉ đặt `head = None` và giảm `size = 0`, nhưng quên đặt `tail = None`. Nêu bất biến nào bị vi phạm và một lỗi có thể xảy ra ở lần `enqueue` tiếp theo.

*Gợi ý:* Trạng thái rỗng yêu cầu `head = tail = None`. Nếu `tail` vẫn trỏ nút cũ, `enqueue` có thể nối nút mới sau một nút không còn nằm trong queue, làm `head` vẫn rỗng và mất khả năng tiếp cận phần tử mới.

**Bài 6 — Heap.** Vì sao binary heap thường tiết kiệm liên kết hơn so với một cây nhị phân tổng quát? Khi nào việc tìm theo chỉ số cha–con hiệu quả?

*Gợi ý:* Heap nhị phân có hình dạng gần hoàn chỉnh; đánh số theo thứ tự mức cho phép suy chỉ số cha/con bằng công thức, không cần lưu `left`/`right` riêng cho từng nút.

---

**Điểm cần nắm:** Lưu trữ liên tiếp đánh đổi chi phí dịch chuyển hoặc cấp lại bộ đệm để lấy truy cập theo chỉ số và tính cục bộ bộ nhớ tốt; lưu trữ bằng nút liên kết đánh đổi thêm tham chiếu, cấp phát và truy cập tuần tự để đổi liên kết nhanh **khi đã có vị trí phù hợp**. Chọn cách biểu diễn dựa trên thao tác thực tế, bất biến cấu trúc và chi phí thời gian lẫn bộ nhớ, thay vì chỉ dựa vào tên cấu trúc dữ liệu.
