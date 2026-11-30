# Duyệt tuần tự và chi phí truy cập theo vị trí

Trong chương **Danh sách liên kết** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**, câu hỏi quan trọng không chỉ là “có thể lưu bao nhiêu phần tử?” mà còn là **muốn tìm phần tử tiếp theo, phần tử thứ `i`, hoặc duyệt hết danh sách thì phải đi qua những nút nào?** Danh sách liên kết tổ chức dữ liệu bằng các nút nối với nhau qua tham chiếu, nên có cách truy cập rất khác mảng.

Bài này giải thích cơ chế **duyệt tuần tự**, chứng minh **truy cập theo vị trí thường tốn O(n)**, chỉ ra bẫy **lặp truy cập theo chỉ số gây O(n²)**, và so sánh danh sách liên kết đơn, đôi với mảng động về thời gian, bộ nhớ và tính phù hợp theo bài toán. Những nguyên tắc này cũng hỗ trợ việc lựa chọn cấu trúc cho stack, queue, bảng băm, cây, heap và đồ thị.

## 1. Danh sách liên kết được biểu diễn thế nào?

Một **danh sách liên kết đơn** (*singly linked list*) gồm các nút (*node*). Mỗi nút lưu:

- **Giá trị hoặc dữ liệu** của phần tử.
- **Tham chiếu `next`** đến nút tiếp theo, hoặc giá trị rỗng khi không có nút tiếp theo.

Biến `head` tham chiếu đến nút đầu tiên. Một số cài đặt còn lưu `tail` trỏ đến nút cuối và `size` đếm số phần tử.

```text
         head
          │
          ▼
       ┌──────┬──────┐    ┌──────┬──────┐    ┌──────┬──────┐
       │  10  │ next ├───►│  20  │ next ├───►│  30  │ None │
       └──────┴──────┘    └──────┴──────┘    └──────┴──────┘
          nút 0              nút 1              nút 2
                                                   ▲
                                                   │
                                                  tail
```

Danh sách trên có ba phần tử, nhưng **nút thứ hai không nhất thiết nằm ngay sau nút thứ nhất trong bộ nhớ vật lý**. Liên kết `next` cho biết nút kế tiếp là ai. Không có phép cộng địa chỉ đơn giản nào từ `head` để xác định nút thứ `i` như cách tính địa chỉ phần tử trong mảng liên tiếp.

### 1.1. Bất biến cấu trúc (invariant)

Với một danh sách liên kết đơn tuyến tính, không có chu trình, có thể đặt các invariant:

1. Nếu `size == 0` thì `head is None` và `tail is None`.
2. Nếu `size > 0` thì `head` và `tail` đều trỏ tới các nút hợp lệ của danh sách.
3. Đi từ `head`, theo `next`, sẽ gặp đúng `size` nút trước khi gặp `None`.
4. Nếu có `tail`, nút cuối cùng khi duyệt là `tail` và `tail.next is None`.
5. Danh sách không tự tạo chu trình nếu API được đặc tả là danh sách tuyến tính.

Các invariant giúp phân tích tính đúng của thuật toán duyệt. Chúng cũng cho biết điều gì phải được cập nhật khi thêm/xóa: `head`, `tail`, `size` và các liên kết `next`.

**Lưu ý về biến thể:** danh sách liên kết vòng (*circular linked list*) có một liên kết quay lại đầu, nên điều kiện dừng bằng `None` không còn phù hợp. Danh sách có nút canh (*sentinel*) có thể biểu diễn danh sách rỗng và điểm kết thúc theo cách khác. Mỗi biến thể cần quy tắc duyệt riêng.

## 2. Duyệt tuần tự: từ nút hiện tại sang nút kế tiếp

Để đọc toàn bộ danh sách, ta bắt đầu từ `head` và lặp cho đến khi không còn nút:

```text
current = head
while current != None:
    process(current.value)
    current = current.next
```

Ở mỗi vòng:

- Xử lý dữ liệu của **nút hiện tại**.
- Lấy tham chiếu `next` để chuyển đến **nút kế tiếp**.
- Không cần biết vị trí số học của nút kế tiếp trong bộ nhớ.

Ví dụ danh sách `10 → 20 → 30`, các trạng thái duyệt là:

```text
Bước 1: current ─► [10] ─► [20] ─► [30] ─► None
                  đọc 10

Bước 2:                 current
                           │
                           ▼
                  [10] ─► [20] ─► [30] ─► None
                           đọc 20

Bước 3:                         current
                                   │
                                   ▼
                  [10] ─► [20] ─► [30] ─► None
                                   đọc 30

Bước 4: current = None → kết thúc.
```

Nếu danh sách có `n` nút và thao tác xử lý từng nút mất O(1), duyệt toàn bộ tốn **Θ(n) thời gian** vì mỗi nút được thăm một lần. Ngoài các biến con trỏ và bộ đếm, cách duyệt bằng vòng lặp chỉ cần **O(1) bộ nhớ phụ trợ**.

Nếu `process` bản thân mất O(k) ở từng nút hoặc tạo bản sao dữ liệu, tổng chi phí phải cộng thêm phần việc đó. Không được mặc định mọi thuật toán “duyệt danh sách” đều Θ(n) nếu công việc xử lý nút không phải hằng số.

### 2.1. Duyệt bằng vòng lặp và bằng đệ quy

Hai cách phổ biến:

```python
def traverse_iterative(head):
    node = head
    while node is not None:
        print(node.value)
        node = node.next


def traverse_recursive(node):
    if node is None:
        return
    print(node.value)
    traverse_recursive(node.next)
```

Cả hai cùng thăm `n` nút trong **O(n) thời gian** khi xử lý mỗi nút là O(1). Nhưng:

- **Vòng lặp:** O(1) bộ nhớ phụ trợ cho biến con trỏ.
- **Đệ quy:** O(n) độ sâu ngăn xếp lời gọi ở danh sách dài `n`, có thể vượt giới hạn đệ quy/ngăn xếp của runtime.

Với danh sách dài hoặc đầu vào không kiểm soát được độ dài, vòng lặp thường dễ dự đoán bộ nhớ hơn. Đệ quy vẫn hữu ích để diễn giải một số thuật toán xử lý liên kết, nhưng cần tính cả chi phí stack.

### 2.2. Duyệt tuần tự và truy cập tuần tự có giống nhau?

Trong bài này, **duyệt tuần tự** nghĩa là theo `next` để xem từng nút theo thứ tự liên kết, mỗi lần giữ nút hiện tại và tiến lên. Nếu sau khi vừa duyệt nút thứ `i`, ta muốn tới nút thứ `i+1`, thao tác chuyển sang `current.next` là **O(1)**.

Điều này **khác** yêu cầu “hãy cho tôi nút thứ `i+1`” khi chương trình **không còn con trỏ hiện tại** và chỉ giữ `head`. Khi đó có thể phải bắt đầu lại từ đầu rồi đi qua nhiều nút. Đây chính là điểm phân biệt hai mô hình chi phí.

## 3. Truy cập theo vị trí: tại sao `get(i)` không phải O(1)?

Giả sử danh sách liên kết đơn có `n` nút và chỉ lưu con trỏ `head`. Muốn lấy phần tử ở chỉ số `i` (đánh số từ 0), thuật toán thường làm:

1. Đặt `current = head`.
2. Đi theo `next` đúng `i` lần.
3. Trả về dữ liệu tại `current`.

```python
def get_at(head, index: int):
    if index < 0:
        raise IndexError("Chỉ số âm không được hỗ trợ")

    node = head
    for _ in range(index):
        if node is None:
            raise IndexError("Chỉ số vượt phạm vi")
        node = node.next

    if node is None:
        raise IndexError("Chỉ số vượt phạm vi")
    return node.value
```

Mỗi bước theo `next` mất O(1) trong mô hình con trỏ. Tới chỉ số `i` cần khoảng `i` bước; tính cả truy xuất giá trị, **O(i + 1)** thời gian cho chỉ số hợp lệ.

- `get(0)`: đọc từ `head`, **O(1)**.
- `get(1)`: đi qua một liên kết, **O(1)**.
- `get(n/2)`: đi khoảng một nửa danh sách, **Θ(n)**.
- `get(n-1)`: nếu chỉ đi từ `head`, phải qua `n-1` liên kết, **Θ(n)**.

Vì vậy, mô tả tổng quát của truy cập ngẫu nhiên theo chỉ số trong **danh sách liên kết đơn không có chỉ mục phụ** là **O(n) trường hợp xấu nhất**, dù một vài chỉ số gần đầu được truy cập nhanh.

### 3.1. Một lần `get(i)` không có nghĩa là “nhiều lần `get`”

Nếu một thuật toán chỉ cần phần tử ở chỉ số 4 của một danh sách dài 100.000 nút, số bước đi từ `head` là hằng số gần 4, nhanh theo độ phức tạp **O(i+1)**. Nhưng nếu chỉ số truy cập có thể nằm ở bất kỳ đâu trong danh sách và tăng cùng `n`, trường hợp xấu nhất vẫn là O(n).

Khi đánh giá API, cần nêu rõ **đầu vào của độ phức tạp**: độ dài tổng `n`, vị trí `i`, con trỏ nào đã có sẵn, và khả năng có chỉ mục phụ hay không.

### 3.2. Vì sao mảng truy cập theo chỉ số O(1)?

Trong mô hình **mảng liên tiếp** với kích thước ô cố định `w`, địa chỉ phần tử được tính:

```text
address(a[i]) = base_address + i * w
```

Không cần lần lượt đọc các phần tử từ 0 đến `i-1`. Do đó, truy cập theo chỉ số hợp lệ có **O(1)** thời gian theo mô hình RAM, bất kể `i` gần đầu hay gần cuối.

Với danh sách liên kết, không có thông tin đảm bảo nút thứ `i` nằm ở `base + i*w`. Muốn biết nút kế tiếp, phải đọc liên kết nằm **trong nút hiện tại**. Vì thế, truy cập “phần tử ở vị trí thứ 80.000” thường không thể nhảy thẳng đến đó khi chỉ giữ `head`.

Lưu ý rằng cấu trúc `list` của Python là **mảng động của các tham chiếu**, không phải danh sách liên kết. Dù hai kiểu đều thường được gọi chung là “list” trong lời nói, độ phức tạp của `python_list[i]` và `linked_list.get(i)` rất khác nhau.

## 4. Ví dụ Python: tự cài danh sách liên kết đơn

Để nhìn rõ bản chất, ta cài một danh sách liên kết đơn tối thiểu với `head`, `tail` và `size`. Ví dụ chỉ xét số nguyên, không hỗ trợ chỉ số âm và không dùng nút canh hoặc danh sách vòng.

```python
from __future__ import annotations
from dataclasses import dataclass
from typing import Iterator


@dataclass(slots=True)
class Node:
    value: int
    next: Node | None = None


class SinglyLinkedList:
    def __init__(self) -> None:
        self.head: Node | None = None
        self.tail: Node | None = None
        self.size = 0

    def append(self, value: int) -> None:
        new_node = Node(value)

        if self.tail is None:
            self.head = new_node
        else:
            self.tail.next = new_node

        self.tail = new_node
        self.size += 1

    def get(self, index: int) -> int:
        if not 0 <= index < self.size:
            raise IndexError("Chỉ số vượt phạm vi")

        current = self.head
        for _ in range(index):
            assert current is not None
            current = current.next

        assert current is not None
        return current.value

    def __iter__(self) -> Iterator[int]:
        current = self.head
        while current is not None:
            yield current.value
            current = current.next

    def __len__(self) -> int:
        return self.size


items = SinglyLinkedList()
for value in [10, 20, 30, 40]:
    items.append(value)

print(items.get(0))      # 10
print(items.get(3))      # 40
print(list(items))       # [10, 20, 30, 40]
print(sum(items))        # 100
print(len(items))        # 4
```

Cấu trúc này minh họa hai kiểu truy cập:

- `get(i)` **bắt đầu tại head**, đi theo `next` tới vị trí `i`: O(i+1).
- `for value in items` **tiếp tục từ nút đang có** sang nút kế tiếp: tổng O(n) để duyệt toàn bộ.

Việc lưu `tail` giúp `append` thêm cuối trong **O(1)** thời gian khi đã cấp phát nút mới, vì không phải duyệt tìm cuối. Nhưng **chỉ lưu tail không làm `get(i)` trở thành O(1)** cho mọi vị trí: liên kết đơn chỉ trỏ tới phía trước, còn các nút trung gian vẫn phải lần theo từ một điểm bắt đầu thích hợp.

`len(items)` là O(1) ở ví dụ vì cài đặt duy trì `size`. Nếu không lưu kích thước, muốn đếm độ dài phải duyệt hết `n` nút: O(n). Đây là một ví dụ về việc **metadata được duy trì thêm** có thể làm một thao tác nhanh hơn, đổi lại phải cập nhật đúng metadata sau mỗi lần sửa cấu trúc.

## 5. Bẫy quan trọng: lặp `get(i)` làm tăng chi phí lên O(n²)

Giả sử cần tính tổng `n` phần tử của danh sách.

### 5.1. Cách kém hiệu quả: truy cập từng chỉ số từ đầu

```python
def slow_sum(items: SinglyLinkedList) -> int:
    total = 0
    for i in range(len(items)):
        total += items.get(i)
    return total
```

Mỗi lần `get(i)` lại đi từ `head`:

```text
get(0): 0 bước đi theo next
get(1): 1 bước
get(2): 2 bước
get(3): 3 bước
...
get(n-1): n-1 bước
```

Tổng số bước theo `next` là:

\[
0 + 1 + 2 + \cdots + (n-1)
= \frac{n(n-1)}{2}
= \Theta(n^2).
\]

Cộng thêm `n` lần đọc và cộng giá trị không đổi bậc tăng trưởng: cách tính tổng này có **Θ(n²) thời gian**, dù công việc mong muốn chỉ là “đọc từng phần tử đúng một lần”.

### 5.2. Cách phù hợp: duyệt một lượt

```python
def fast_sum(items: SinglyLinkedList) -> int:
    total = 0
    for value in items:
        total += value
    return total
```

Vòng lặp sử dụng `__iter__` để giữ `current` giữa các bước. Mỗi liên kết được đi qua đúng một lần, nên **Θ(n) thời gian** và **O(1) bộ nhớ phụ trợ** ngoài đối tượng iterator và biến `total`.

Với danh sách có 10.000 phần tử, `slow_sum` thực hiện khoảng **49.995.000** bước theo `next`, trong khi `fast_sum` chỉ cần đi qua khoảng **10.000** nút. Đây là so sánh số bước trong mô hình thuật toán, **không phải số mili giây benchmark**; thời gian thật còn phụ thuộc chi phí mỗi bước, bộ nhớ và runtime.

### 5.3. Bài học ở mức API

Cách viết:

```python
for i in range(len(linked_list)):
    process(linked_list.get(i))
```

nhìn giống cách viết trên mảng, nhưng với danh sách liên kết, nó có thể đổi thuật toán một lượt từ O(n) thành O(n²). Khi làm việc với cấu trúc chỉ hỗ trợ truy cập tuần tự hiệu quả, hãy dùng **iterator**, **cursor** hoặc trực tiếp giữ con trỏ nút hiện tại:

```python
node = linked_list.head
while node is not None:
    process(node.value)
    node = node.next
```

Truy cập theo chỉ số không “sai”; nó chỉ cần được dùng khi chi phí phù hợp với tần suất và phạm vi chỉ số.

## 6. Danh sách liên kết đôi: nhanh hơn ở gần cuối nhưng vẫn không phải mảng

Một **danh sách liên kết đôi** (*doubly linked list*) có hai liên kết trong mỗi nút:

- `prev`: nút phía trước.
- `next`: nút phía sau.

Nếu duy trì `head` và `tail`, ta có thể duyệt thuận hoặc ngược:

```text
head                                                    tail
 │                                                        │
 ▼                                                        ▼
None ← [10] ⇄ [20] ⇄ [30] ⇄ [40] ⇄ [50] → None
```

Muốn lấy phần tử ở chỉ số `i` trong danh sách dài `n` nút, có thể chọn:

- Đi từ `head` nếu `i` gần đầu.
- Đi từ `tail` nếu `i` gần cuối.

Số bước cần đi khoảng:

\[
\min(i,\ n-1-i)
\]

trong mô hình duyệt hai chiều. Tính cả thao tác đọc nút, thời gian là **O(1 + min(i, n-1-i))**. Một số vị trí gần hai đầu truy cập trong O(1); nhưng vị trí giữa vẫn mất Θ(n), nên **truy cập ngẫu nhiên theo chỉ số vẫn O(n) trường hợp xấu nhất**.

Ví dụ, với `n=101` và `i=99`, đi từ `tail` chỉ cần một bước `prev`. Nhưng với `i=50`, dù chọn chiều tốt nhất vẫn cần 50 bước.

### 6.1. Danh sách đơn có tail cũng khác danh sách đôi

Nếu danh sách đơn có `tail`, lấy **giá trị nút cuối** trực tiếp có thể O(1). Nhưng `tail` không có `prev`, nên không thể lần ngược lại đến nút áp chót nếu không giữ con trỏ phụ. Muốn tìm **nút ngay trước tail** thường phải đi từ `head`, có thể O(n).

Trong danh sách đôi, `tail.prev` cho phép đi về nút ngay trước tail trong O(1), miễn là liên kết `prev` hợp lệ. Chi phí đổi lại là **thêm một tham chiếu mỗi nút**, thêm thao tác cập nhật liên kết khi chèn/xóa và nhiều trạng thái hơn phải giữ nhất quán.

### 6.2. Invariant bổ sung của danh sách đôi

Một danh sách đôi tuyến tính cần duy trì, với mọi cặp nút kề nhau:

```text
Nếu node.next = next_node thì next_node.prev = node.
Nếu node.prev = prev_node thì prev_node.next = node.

head.prev = None
tail.next = None
```

Nếu quên cập nhật `prev` khi chèn nút, duyệt xuôi có thể vẫn hoạt động nhưng duyệt ngược sẽ sai. Đây là một ví dụ cho thấy **tăng khả năng truy cập** dẫn tới **tăng chi phí duy trì bất biến**.

## 7. Bảng chi phí thao tác

Bảng dùng `n` là số phần tử; `i` là vị trí 0-based hợp lệ. Giả định danh sách liên kết đơn có `head` và `tail`, danh sách đôi có cả `head`/`tail`. Không xét chi phí bên trong thao tác xử lý giá trị, cấp phát nút hoặc đồng bộ, trừ khi ghi chú.

| Thao tác | Mảng động | Liên kết đơn | Liên kết đôi |
|---|---:|---:|---:|
| Đọc phần tử ở chỉ số `i` | **O(1)** | **O(i+1)** nếu đi từ head | **O(1 + min(i, n-1-i))** |
| Truy cập ngẫu nhiên theo chỉ số, trường hợp xấu nhất | O(1) | O(n) | O(n) |
| Đọc nút đầu khi có head | O(1) | O(1) | O(1) |
| Đọc nút cuối khi có tail/size | O(1) | O(1) nếu giữ tail | O(1) nếu giữ tail |
| Chuyển tới nút kế tiếp khi đã có nút hiện tại | O(1) để tăng chỉ số | O(1) qua next | O(1) qua next |
| Chuyển tới nút trước khi đã có nút hiện tại | O(1) nếu còn chỉ số trước đó | Không có liên kết prev; thường phải tìm lại | O(1) qua prev |
| Duyệt toàn bộ từ đầu | **O(n)** | **O(n)** | **O(n)** |
| Tính độ dài | O(1) nếu lưu size | O(1) nếu lưu size; nếu không O(n) | Tương tự |
| Thêm đầu | O(n) nếu giữ thứ tự phần tử | O(1) | O(1) |
| Thêm cuối | O(1) khấu hao với chính sách tăng capacity phù hợp | O(1) nếu giữ tail | O(1) nếu giữ tail |
| Chèn **sau nút đã biết** | O(n) để dịch phần tử khi cần | O(1) | O(1) |
| Xóa nút **đã biết**, không có thêm thông tin | O(n) nếu phải giữ thứ tự | Có thể O(n) để tìm nút trước | O(1) nếu biết nó thuộc danh sách và có liên kết prev/next hợp lệ |
| Tìm một giá trị khi không có chỉ mục phụ | O(n) nếu chưa sắp | O(n) | O(n) |

Giới hạn quan trọng của bảng: với liên kết đơn, **xóa nút sau một nút đã biết** là O(1), nhưng nếu chỉ có con trỏ tới nút cần xóa mà chưa có nút trước, không thể mặc định luôn xóa được trong O(1), đặc biệt với nút cuối. Một số mẹo chép giá trị từ nút tiếp theo thay đổi danh tính hoặc dữ liệu nút và không áp dụng cho mọi hợp đồng API.

Ngược lại, cột danh sách đôi ghi O(1) khi **đã biết đúng nút cần xóa** và nút đó có quan hệ với danh sách được duy trì hợp lệ. **Tìm nút đó từ một khóa** có thể vẫn O(n).

## 8. Bắt đầu từ đâu quyết định chi phí

Độ phức tạp của thao tác trên danh sách liên kết phụ thuộc vào **tham chiếu đã có sẵn**:

| Điều đang có | Điều muốn làm | Chi phí điển hình |
|---|---|---|
| Chỉ có `head` | Đọc nút thứ `i` | O(i+1). |
| Có `current` | Đọc nút tiếp theo | O(1). |
| Có `tail` của danh sách đơn | Đọc nút cuối | O(1). |
| Chỉ có `tail` của danh sách đơn | Đọc nút áp chót | Thường O(n), phải lần từ `head`. |
| Có `tail` của danh sách đôi | Đọc nút áp chót | O(1), theo `tail.prev`. |
| Có nút `before` của danh sách đơn | Xóa `before.next` | O(1) nếu tồn tại, và cập nhật tail/size phù hợp. |
| Chỉ có khóa cần tìm | Tìm nút mang khóa | O(n) nếu không có chỉ mục phụ. |
| Có map ID → nút | Định vị nút theo ID | O(1) kỳ vọng với bảng băm phù hợp, nhưng phải trả bộ nhớ và công cập nhật map. |

Ví dụ, phát biểu “chèn vào linked list là O(1)” cần bổ sung **chèn ở đâu, đã biết nút nào, có phải tìm vị trí không**. Nếu muốn chèn tại chỉ số `i` mà chỉ có `head`, cần O(i) thời gian đi đến nút trước vị trí đó, rồi O(1) đổi liên kết. Tổng là **O(i+1)**, hay O(n) trường hợp xấu nhất.

Tương tự, thao tác xóa một giá trị cụ thể có thể mất O(n) để tìm nút và nút trước nó, dù việc đổi liên kết sau đó chỉ O(1).

## 9. Vì sao danh sách liên kết thường kém mảng về truy cập ngẫu nhiên?

### 9.1. Chi phí đi theo con trỏ (pointer chasing)

Trong mảng liên tiếp, CPU có thể tính nhanh vị trí phần tử cần đọc. Các phần tử ở gần nhau trong bộ nhớ, giúp cơ chế **cache** và **prefetch** làm việc hiệu quả trong nhiều trường hợp.

Danh sách liên kết thường có các nút được cấp phát riêng lẻ ở những vị trí không liên tiếp. Để biết nơi đọc nút tiếp theo, chương trình phải đọc `current.next` từ nút hiện tại. Nếu dữ liệu của nút kế tiếp chưa có trong cache, quá trình có thể bị chậm do truy cập bộ nhớ.

Vì vậy, ngay cả **duyệt tuần tự** đều là O(n) đối với cả mảng và danh sách liên kết, **hằng số thời gian thực tế** có thể khác đáng kể. Trong nhiều khối lượng công việc, duyệt mảng liên tiếp có lợi thế về tính cục bộ bộ nhớ.

Không được coi đây là định luật mọi lúc: hiệu năng còn phụ thuộc allocator, độ lớn node, số mức cache, đường truy cập, lượng dữ liệu và cách triển khai. Big-O không mô tả trực tiếp số lần cache miss.

### 9.2. Chi phí bộ nhớ trên mỗi nút

Mảng lưu phần tử hoặc tham chiếu phần tử trong một bộ đệm. Danh sách liên kết cần thêm ít nhất một liên kết `next` cho mỗi nút, và danh sách đôi thường cần cả `next` và `prev`. Nếu mỗi nút được cấp phát riêng, còn có overhead quản lý đối tượng và cấp phát.

Với `n` phần tử:

- Mảng động: **O(n)** bộ nhớ dữ liệu, cộng các ô dự phòng do `capacity`.
- Danh sách đơn: **O(n)** bộ nhớ dữ liệu và các con trỏ `next`.
- Danh sách đôi: **O(n)** bộ nhớ dữ liệu và hai loại con trỏ.

Cả ba đều **O(n)** về bậc bộ nhớ, nhưng hệ số hằng và cách phân bố vùng nhớ khác nhau. Danh sách liên kết không mặc nhiên tiết kiệm bộ nhớ chỉ vì không có `capacity` dự phòng của mảng động.

### 9.3. Thời gian và bộ nhớ của một lần truy vấn

Một truy vấn `get(i)` trên danh sách liên kết đơn không phải tạo bản sao danh sách, nên **bộ nhớ phụ trợ O(1)** khi duyệt bằng vòng lặp. Vấn đề chính của nó là **thời gian O(i+1)** và tính cục bộ bộ nhớ, không phải phải cấp phát thêm O(i) bộ nhớ.

Nếu thay bằng cách đệ quy để tìm phần tử thứ `i`, có thể phát sinh O(i) bộ nhớ ngăn xếp. Độ phức tạp phụ trợ phụ thuộc cách **triển khai thuật toán truy cập**, không chỉ phụ thuộc loại cấu trúc.

## 10. Các lỗi dễ gặp khi duyệt và truy cập

### 10.1. Sai điều kiện dừng hoặc bỏ sót nút cuối

Với danh sách đơn tuyến tính, vòng lặp thông thường là:

```python
node = head
while node is not None:
    use(node.value)
    node = node.next
```

Đặt điều kiện `while node.next is not None` có thể bỏ sót nút cuối và còn gây lỗi khi danh sách rỗng (`node is None`). Phải kiểm tra **node hiện tại có tồn tại không**, sau đó mới đọc `node.value` hoặc `node.next`.

### 10.2. Không cập nhật con trỏ khi xóa

Nếu xóa một nút giữa danh sách, nút trước nó phải trỏ qua nút sau. Nếu xóa nút đầu, `head` phải đổi; nếu xóa nút cuối, `tail` phải đổi; khi danh sách rỗng phải xử lý cả `head` và `tail`. Quên một trong những bước đó có thể làm iterator duyệt sai, mất nút hoặc đụng tham chiếu không hợp lệ.

### 10.3. Duyệt trong lúc đang thay đổi liên kết

Nếu một vòng lặp xóa nút hiện tại rồi đọc `current.next`, cần hiểu thao tác xóa có làm thay đổi hoặc hủy liên kết đó hay không. Một kỹ thuật phổ biến là **lưu `next_node` trước khi đổi liên kết**, sau đó tiếp tục từ tham chiếu đã lưu, miễn là điều này phù hợp với API và quyền sở hữu nút.

```text
next_node = current.next
remove_current_using_known_links(...)
current = next_node
```

Đây là giả mã về thứ tự thao tác; trong triển khai có nhiều luồng, còn phải giải quyết an toàn bộ nhớ và đồng bộ. Đối với iterator của thư viện, quy tắc sửa cấu trúc trong lúc duyệt tùy API; có iterator chủ động báo lỗi, có iterator chỉ cho sửa qua chính iterator.

### 10.4. Không phát hiện chu trình

Nếu một liên kết `next` vô tình tạo vòng, duyệt theo điều kiện `node is not None` có thể không bao giờ kết thúc:

```text
A → B → C
    ▲   │
    └───┘
```

Trong danh sách tuyến tính, nên coi tính **không có chu trình** là một invariant. Khi cần kiểm tra dữ liệu liên kết có thể bị lỗi, thuật toán hai con trỏ nhanh/chậm (*Floyd's cycle detection*) có thể phát hiện chu trình bằng O(n) thời gian và O(1) bộ nhớ:

```python
def has_cycle(head: Node | None) -> bool:
    slow = head
    fast = head

    while fast is not None and fast.next is not None:
        assert slow is not None
        slow = slow.next
        fast = fast.next.next

        if slow is fast:
            return True

    return False
```

Với danh sách hợp lệ không có chu trình, `fast` sẽ tới cuối. Nếu có chu trình, `fast` sẽ bắt kịp `slow` ở một nút nào đó. **Không áp dụng điều kiện dừng bằng `None` cho danh sách vòng có chủ đích**; danh sách vòng cần duyệt theo số phần tử, nút canh hoặc điểm trở lại đầu.

## 11. Các cách cải thiện truy cập theo vị trí

Không thể biến một danh sách liên kết đơn thuần chỉ chứa `next` thành mảng có truy cập ngẫu nhiên O(1) bằng một thay đổi nhỏ không tốn gì. Một số chiến lược giúp tối ưu đúng mẫu truy cập:

### 11.1. Giữ cursor hoặc iterator

Nếu thường đọc các phần tử liên tiếp theo thứ tự tăng, giữ con trỏ `current` giữa các thao tác để bước sang nút mới mất O(1). Ví dụ: duyệt từng công việc trong queue hoặc từng phần tử trong danh sách liên kết.

**Điều kiện:** cursor phải còn hợp lệ khi cấu trúc bị thay đổi. Nếu nút bị xóa hoặc có chèn/xóa xung quanh, quy tắc xử lý phải được xác định rõ.

### 11.2. Lưu head/tail/size

Duy trì `tail` cho phép đọc và thêm cuối O(1) trong danh sách đơn. Duy trì `size` cho phép đọc độ dài O(1) và kiểm tra chỉ số ngoài phạm vi sớm. Nhưng **không cung cấp truy cập bất kỳ `i` trong O(1)**.

Mọi thao tác thêm/xóa phải cập nhật metadata để giữ invariant; nhanh hơn ở một thao tác đồng nghĩa có thêm trách nhiệm duy trì trạng thái.

### 11.3. Dùng danh sách đôi khi cần duyệt ngược

Nếu khối lượng công việc thường xuyên xử lý cả hai đầu hoặc quay lại nút vừa đi qua, `prev` giúp chuyển ngược O(1) khi đã có nút hiện tại. Chi phí là thêm con trỏ và thao tác duy trì liên kết. Truy cập giữa danh sách vẫn O(n) trong trường hợp xấu nhất.

### 11.4. Thêm chỉ mục phụ khi truy cập theo khóa

Nếu mỗi nút có ID ổn định, có thể duy trì một **bảng băm ID → nút**. Tìm nút theo ID sẽ thường O(1) kỳ vọng trong điều kiện phù hợp, nhưng phải cập nhật map khi thêm/xóa và trả chi phí O(n) bộ nhớ phụ.

Điều này **không đồng nghĩa truy cập theo chỉ số thứ tự `i` là O(1)**. Khi chèn/xóa ở giữa, chỉ số vị trí của nhiều phần tử phía sau thay đổi. Nếu map lưu `index → node`, việc cập nhật các chỉ số có thể tốn O(n); thiết kế này không tự động tốt hơn.

### 11.5. Chọn cấu trúc khác nếu cần truy cập ngẫu nhiên thường xuyên

Nếu yêu cầu chính là `get(i)`, hãy cân nhắc **mảng động**. Nếu vừa cần thao tác theo thứ tự khóa và chèn/xóa thường xuyên, xem **cây tìm kiếm cân bằng** hoặc cấu trúc chuyên dụng có lưu kích thước cây con (*order-statistics tree*) để truy cập theo thứ hạng trong O(log n), khi được duy trì đúng.

**Skip list** và các cấu trúc có nút bỏ qua cũng có thể rút ngắn tìm kiếm theo khóa hoặc vị trí với các chỉ mục phù hợp; hiệu năng phụ thuộc cách cài đặt. Không nên gắn cận O(log n) cho danh sách liên kết thông thường khi nó không có thông tin bổ sung.

## 12. Ứng dụng thực tế và cách lựa chọn

### 12.1. Queue xử lý tác vụ

Một queue triển khai bằng danh sách liên kết đơn có `head` và `tail` có thể thêm công việc ở đuôi và lấy ở đầu trong **O(1)** mỗi thao tác, không cần truy cập ngẫu nhiên theo chỉ số. Ở đây ưu điểm của cấu trúc liên kết nằm ở việc **chỉ sửa vài con trỏ**; không cần duyệt mọi phần tử.

Nếu hệ thống lại yêu cầu tìm tác vụ bất kỳ theo ID, một bảng băm phụ có thể giúp định vị. Cần tính thêm chi phí đồng bộ giữa bảng băm và queue khi xóa hoặc hoàn tất tác vụ.

### 12.2. Danh sách phát nhạc có nút đang chọn

Khi ứng dụng giữ tham chiếu đến bài hát hiện tại, muốn phát bài tiếp theo chỉ cần `current.next`: O(1). Nếu dùng danh sách liên kết đôi, có thể quay về bài trước bằng `current.prev`: O(1).

Nhưng nếu người dùng nhảy trực tiếp tới bài thứ 5.000 mà không có chỉ mục, chương trình có thể phải duyệt nhiều nút. Nếu thao tác nhảy theo số thứ tự rất phổ biến, mảng động có thể phù hợp hơn.

### 12.3. Lưu 100.000 mẫu đo rồi phân tích toàn bộ

Nếu ứng dụng liên tục duyệt từ đầu đến cuối để tính tổng, trung bình hoặc bộ lọc, cả mảng động và danh sách liên kết đều có O(n) thời gian duyệt. Mảng thường có lợi thế về tính cục bộ bộ nhớ và overhead lưu trữ thấp hơn. Nếu việc thêm/xóa nút ở những vị trí đã có con trỏ là yêu cầu quan trọng, danh sách liên kết có thể đáng xem xét.

Không nên chọn danh sách liên kết chỉ vì “thêm/xóa O(1)” mà chưa xem **cách tìm vị trí** và **tần suất truy cập theo chỉ số**.

### 12.4. Danh sách kề trong đồ thị

Trong biểu diễn đồ thị bằng **danh sách kề**, các hàng xóm của một đỉnh được lưu theo một cấu trúc tập hợp/chuỗi phần tử. Nếu dùng linked list để lưu từng danh sách hàng xóm, duyệt tất cả hàng xóm của đỉnh `v` mất O(deg(v)). Nhưng kiểm tra liệu có cạnh `v → u` hay không có thể tốn O(deg(v)) nếu không có chỉ mục theo khóa.

Nếu danh sách hàng xóm dùng mảng động, duyệt cũng O(deg(v)), thường khác về locality. Nếu dùng tập hợp băm (*hash set*), kiểm tra có hàng xóm `u` thường O(1) kỳ vọng, đổi lại chi phí quản lý bảng băm. Việc chọn cấu trúc hàng xóm phụ thuộc độ thưa/dày và thao tác thường dùng.

### 12.5. Liên hệ stack, heap và cây

- **Stack:** thao tác `push`/`pop` chỉ ở đầu danh sách liên kết đơn có thể O(1). Không cần đọc phần tử ở vị trí bất kỳ.
- **Heap:** binary heap thường được lưu bằng mảng để tính nhanh chỉ số cha/con: `parent(i)`, `2i+1`, `2i+2`; danh sách liên kết tuyến tính thông thường không có lợi thế tương tự cho truy cập theo chỉ số.
- **Cây:** nút cây cũng nối bằng tham chiếu, nhưng từ gốc có thể có nhiều nhánh. Tìm một khóa trong cây tìm kiếm cân bằng có thể O(log n), khác việc đi từng `next` trong danh sách tuyến tính. Độ phức tạp phụ thuộc hình dạng và invariant của cây.
- **Bảng băm:** có thể dùng linked list trong các bucket xử lý xung đột bằng chaining. Khi đó việc tìm phần tử trong một bucket bằng liên kết vẫn là duyệt tuyến tính theo chiều dài bucket; phân bố băm tốt là điều kiện để tra cứu có kỳ vọng nhanh.

Các cấu trúc dùng liên kết không mặc nhiên có cùng Big-O: số nhánh, chỉ mục bổ sung và invariant quyết định đường truy cập.

## 13. Quy trình phân tích trước khi dùng danh sách liên kết

Khi thiết kế một thao tác hoặc chọn cấu trúc cho ứng dụng, nên hỏi:

1. **Đầu vào cung cấp gì?** `head`, `tail`, tham chiếu đến nút hiện tại, chỉ số `i` hay khóa/ID?
2. **Cần đi theo liên kết bao nhiêu lần?** Một bước `next` O(1); muốn tới vị trí xa từ `head` có thể O(n).
3. **Thao tác xuất hiện bao nhiêu lần?** Một lần `get(i)` O(n) có thể chấp nhận; `n` lần `get(i)` trong một vòng lặp có thể thành O(n²).
4. **Có phải giữ thứ tự và metadata không?** Khi thêm/xóa, cần cập nhật `head`, `tail`, `size`, `prev` và các chỉ mục phụ nào?
5. **Độ phức tạp thời gian và bộ nhớ là gì?** Phân biệt truy cập tới nút, xử lý nút, cấp phát và bộ nhớ stack nếu dùng đệ quy.
6. **Mẫu truy cập thực tế ra sao?** Duyệt xuôi liên tục, nhảy theo chỉ số, duyệt ngược, tra theo ID hay nhiều lần sửa tại vị trí đã biết?
7. **Cấu trúc khác có phù hợp hơn không?** So sánh mảng động, deque, bảng băm, cây, heap hoặc graph theo đúng các thao tác cần thiết, không theo tên gọi.

## 14. Tự kiểm tra

**Câu 1.** Có một danh sách liên kết đơn với 1.000 nút và chỉ giữ `head`. Truy cập phần tử chỉ số 900 cần bao nhiêu bước `next` theo thuật toán thông thường?

**Đáp án:** Khoảng **900 bước** từ `head` đến nút ở chỉ số 900. Độ phức tạp là O(i+1), tức O(n) nếu `i` có thể tăng theo `n`.

**Câu 2.** Tại sao duyệt `n` nút bằng `current = current.next` có O(n), nhưng gọi `get(0), get(1), ..., get(n-1)` có thể Θ(n²)?

**Đáp án:** Cách duyệt giữ con trỏ hiện tại và chỉ đi qua mỗi liên kết một lần. Mỗi `get(i)` lại khởi động từ `head`, tạo tổng `0 + 1 + ... + (n-1) = Θ(n²)` bước đi theo liên kết.

**Câu 3.** Danh sách liên kết đôi có `head` và `tail`. Truy cập vị trí giữa có O(1) không?

**Đáp án:** Không. Có thể chọn đầu gần hơn, nhưng vị trí giữa vẫn cách hai đầu Θ(n) nút. Truy cập ngẫu nhiên trường hợp xấu nhất vẫn O(n).

**Câu 4.** Giữ `tail` trong danh sách liên kết đơn có làm tất cả `get(i)` thành O(1) không?

**Đáp án:** Không. `tail` giúp đọc/thêm cuối O(1) trong cài đặt phù hợp, nhưng không cung cấp liên kết trực tiếp đến mọi vị trí hoặc khả năng duyệt ngược.

**Câu 5.** Vì sao `for value in python_list` và `for value in linked_list` đều O(n) nhưng có thể khác thời gian thực tế?

**Đáp án:** Cùng đọc `n` phần tử, nhưng `python_list` dùng bộ đệm các tham chiếu liên tiếp, thường thuận lợi hơn về tính cục bộ bộ nhớ. Linked list phải lần theo các con trỏ tới các nút có thể nằm rải rác, tạo overhead và cache miss.

**Câu 6.** Trong danh sách liên kết đơn, đã có tham chiếu tới nút `before`. Xóa nút `before.next` có nhất thiết O(n) không?

**Đáp án:** Không, nếu `before.next` tồn tại và API cho phép đổi liên kết, có thể nối `before.next` sang nút tiếp theo và cập nhật `tail`/`size` trong O(1). Nếu **chưa biết `before`**, việc tìm nút trước có thể O(n).

**Câu 7.** Danh sách liên kết đôi có con trỏ `prev` không nhất quán. Duyệt xuôi vẫn đúng thì có coi cấu trúc hợp lệ không?

**Đáp án:** Không. Invariant của danh sách đôi đòi hỏi liên kết hai chiều tương ứng. Một thuật toán duyệt ngược hoặc xóa nút có thể sai dù duyệt xuôi chưa phát hiện lỗi.

**Câu 8.** Hệ thống cần thường xuyên đọc phần tử `i` bất kỳ, nhưng hiếm khi chèn/xóa giữa dãy. Mảng động hay danh sách liên kết thông thường phù hợp hơn?

**Đáp án:** Thường ưu tiên **mảng động** vì truy cập chỉ số O(1), trong khi linked list phải đi O(n) ở trường hợp xấu nhất. Vẫn cần xét bộ nhớ, giới hạn dung lượng và những thao tác khác.

**Câu 9.** Nếu dùng đệ quy để duyệt 100.000 nút, bộ nhớ phụ trợ vẫn O(1) như vòng lặp không?

**Đáp án:** Không. Đệ quy có thể giữ O(n) khung lời gọi, và runtime có thể giới hạn độ sâu. Duyệt bằng vòng lặp với biến `current` chỉ cần O(1) bộ nhớ phụ trợ.

## Ghi nhớ

- **Duyệt tuần tự** danh sách liên kết bằng `next` mất **O(n)** thời gian cho `n` nút; giữ nút hiện tại giúp chuyển sang nút kế tiếp **O(1)**.
- **Truy cập theo chỉ số** `i` từ `head` trong danh sách liên kết đơn mất **O(i+1)**, nên **O(n) trường hợp xấu nhất**; danh sách đôi chỉ rút ngắn quãng đi bằng cách chọn đầu gần hơn, không tạo truy cập ngẫu nhiên O(1).
- **Không dùng vòng lặp chỉ số với `get(i)` nếu cần duyệt toàn bộ** mà mỗi `get` phải đi lại từ đầu: tổng số bước có thể **Θ(n²)**. Hãy dùng iterator hoặc cursor để duyệt một lần.
- Chi phí thao tác phụ thuộc vào **tham chiếu đã có**: `head`, `tail`, nút hiện tại hoặc nút trước. “Chèn/xóa O(1)” chỉ đúng khi đã xác định được vị trí thích hợp và giữ invariant.
- So sánh linked list với mảng động, stack, queue, bảng băm, cây, heap và đồ thị theo **mẫu truy cập thực tế**, khả năng duy trì bất biến và **cả thời gian lẫn bộ nhớ**.
