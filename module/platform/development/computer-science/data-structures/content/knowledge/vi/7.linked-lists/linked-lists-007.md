# Chèn, xóa một nút trong danh sách đôi khi đã có tham chiếu

Một danh sách liên kết đôi (**doubly linked list**) lưu các phần tử thành những **nút**; mỗi nút biết nút đứng ngay trước và ngay sau nó. Nhờ hai liên kết này, khi đã có **tham chiếu hợp lệ đến một nút**, ta có thể chèn nút mới ngay trước/sau nút đó hoặc xóa chính nút đó chỉ bằng **một số cố định phép đổi liên kết**.

Điểm mấu chốt là điều kiện **“khi đã có tham chiếu”**. Tìm được nút cần thao tác trong một danh sách bất kỳ có thể tốn `O(n)`, nhưng **thao tác cập nhật cấu trúc sau khi đã biết vị trí** có thể là `O(1)`. Phân biệt hai phần chi phí này giúp tránh đánh giá sai ưu thế của danh sách liên kết.

Bài học thuộc chương **Danh sách liên kết** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; đồng thời học bất biến, thao tác và phân tích chi phí thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này đi sâu vào **chèn/xóa nút của danh sách liên kết đôi**, nhấn mạnh bất biến con trỏ, điều kiện về tham chiếu, vòng đời nút và chi phí thực tế.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả cấu tạo nút `value`, `prev`, `next` và vai trò của `head`, `tail`.
2. Phát biểu bất biến liên kết hai chiều và kiểm tra chúng sau mỗi phép cập nhật.
3. Chèn trước hoặc sau một nút **đã biết** bằng số phép gán liên kết không phụ thuộc `n`.
4. Xóa một nút **đã biết** mà không phải đi tìm nút đứng trước.
5. Xử lý chính xác danh sách rỗng, một nút, nút đầu, nút cuối và nút canh gác.
6. Phân biệt chi phí **định vị nút** với chi phí **thay đổi liên kết**, đồng thời hiểu giới hạn của tuyên bố `O(1)`.
7. Nhận ra khi nào tham chiếu trở nên không hợp lệ, và cách tránh xóa hai lần hoặc làm hỏng danh sách.

## 2. Cấu trúc và các bất biến của danh sách liên kết đôi

Một nút thường có dạng:

```text
┌──────────────────────────┐
│ prev │ value │ next      │
└──────────────────────────┘
```

Trong danh sách ba nút `A`, `B`, `C`:

```text
head                                        tail
 ↓                                           ↓
┌───┐   next   ┌───┐   next   ┌───┐
│ A │ ───────▶ │ B │ ───────▶ │ C │
└───┘ ◀─────── └───┘ ◀─────── └───┘
          prev             prev

A.prev = null                     C.next = null
A.next = B; B.prev = A
B.next = C; C.prev = B
```

Ở đây, `head` là tham chiếu đến nút đầu và `tail` là tham chiếu đến nút cuối. Với cách cài đặt **không dùng nút canh gác**, danh sách rỗng thỏa `head = tail = null`.

### Bất biến quan trọng

Giả sử các nút đã được liên kết hợp lệ và danh sách không tạo vòng theo chiều `next`:

1. Với mỗi nút `x` có `x.next = y` khác `null`, ta phải có **`y.prev is x`**.
2. Với mỗi nút `x` có `x.prev = p` khác `null`, ta phải có **`p.next is x`**.
3. Nếu danh sách không rỗng: `head.prev = null` và `tail.next = null`.
4. Đi từ `head` qua các liên kết `next` phải đến `tail` sau đúng `size` nút nếu cấu trúc có lưu `size`.
5. Một nút không được đồng thời xuất hiện hai lần trong cùng chuỗi liên kết; việc **liên kết lại một nút đang thuộc danh sách** phải tuân theo thao tác di chuyển riêng.

Bất biến ở mục 1–2 chính là nền tảng cho chèn/xóa `O(1)`: từ một nút hiện tại, ta tìm được **cả hai nút láng giềng trực tiếp** mà không cần duyệt từ đầu danh sách.

## 3. “Đã có tham chiếu” nghĩa là gì?

Giả sử đã có một biến `node` trỏ hoặc tham chiếu đến **chính nút** cần thao tác. Nút đó phải:

- **Còn sống:** vùng lưu trữ chưa bị giải phóng và đối tượng chưa kết thúc vòng đời.
- **Đang thuộc đúng danh sách:** không phải nút đã tách ra, nút của danh sách khác hoặc nút canh gác bị cấm sửa.
- **Có liên kết nhất quán:** `prev` và `next` đúng theo bất biến của cấu trúc.
- **Được phép sửa:** không có quy tắc sở hữu, khóa đồng bộ hoặc giới hạn API nào cấm thay đổi tại thời điểm đó.

Tham chiếu có thể là con trỏ nút trong C/C++, một đối tượng nút trong Python hoặc iterator hợp lệ của cấu trúc cho phép thao tác tại vị trí đã biết. **Tham chiếu tới giá trị** không phải lúc nào cũng đủ: API có thể cần con trỏ/iterator trỏ đến *nút* để truy cập liên kết và xác định vị trí.

Ví dụ, nếu chỉ biết “cần xóa giá trị bằng `42`” mà chưa có tham chiếu tới nút chứa giá trị đó, danh sách vẫn có thể phải **tìm tuần tự `O(n)`**. Sau khi tìm thấy nút, bước xóa cấu trúc mới là `O(1)`.

## 4. Chèn một nút ngay sau nút đã biết

Giả sử muốn chèn nút mới `X` **sau `B`** trong chuỗi `A ⇄ B ⇄ C`. Gọi:

- `p`: nút đã biết, ở đây là `B`.
- `q = p.next`: nút đứng ngay sau `p`, ở đây là `C`.
- `x`: nút mới **chưa thuộc danh sách**.

```text
Trước:
A ◀──▶ B ◀──▶ C
        p       q

Sau:
A ◀──▶ B ◀──▶ X ◀──▶ C
        p       x       q
```

Phép cập nhật khi `q` tồn tại:

```text
q = p.next
x.prev = p
x.next = q
p.next = x
q.prev = x
```

Nếu `p` là nút cuối nên `q = null`, không có `q.prev` để cập nhật; thay vào đó cần đặt `tail = x`. Mã giả tổng quát cho danh sách **không có sentinel**:

```text
insert_after(list, p, x):
    require p belongs to list, x is detached
    q = p.next

    x.prev = p
    x.next = q
    p.next = x

    if q != null:
        q.prev = x
    else:
        list.tail = x

    list.size += 1
```

**Vì sao đúng?** Trước khi chèn, cạnh `p ↔ q` biểu diễn hai liên kết tương ứng. Sau khi chèn, nó được thay bằng `p ↔ x ↔ q`. Mỗi cặp nút đứng cạnh nhau vẫn thỏa `next.prev` và `prev.next`. Nếu `p` là tail, `x` trở thành tail mới, và `x.next = null`.

**Chi phí:** chỉ một số phép đọc/ghi trường con trỏ, nên **`O(1)` cho liên kết** khi đã có `p`. Nếu cần **cấp phát** nút `x` thì có thêm chi phí cấp phát và khởi tạo giá trị, vốn phụ thuộc ngôn ngữ, bộ cấp phát và kiểu phần tử; trong mô hình cơ bản thao tác này thường được xem là hằng số cho nút có kích thước cố định.

### Quy tắc quan trọng về thứ tự cập nhật

Nên **giữ `q = p.next` trước khi thay `p.next`**; nếu viết đè `p.next` quá sớm mà không giữ lại `q`, ta có thể mất đường tới phần còn lại của danh sách. Trong một chương trình có thể gặp lỗi khi cấp phát/khởi tạo, hãy **chuẩn bị nút mới hoàn chỉnh trước khi nối vào** để giảm nguy cơ để danh sách ở trạng thái cập nhật dở dang.

## 5. Chèn một nút ngay trước nút đã biết

Muốn chèn `X` trước nút `B` trong `A ⇄ B ⇄ C`, ta lấy trực tiếp `p = B.prev`. Đây là lợi thế của danh sách **đôi**: không cần quay về `head` để tìm nút đứng trước `B`.

```text
Trước:
A ◀──▶ B ◀──▶ C
p       q

Sau:
A ◀──▶ X ◀──▶ B ◀──▶ C
p       x       q
```

Mã giả cho danh sách không có sentinel:

```text
insert_before(list, q, x):
    require q belongs to list, x is detached
    p = q.prev

    x.prev = p
    x.next = q
    q.prev = x

    if p != null:
        p.next = x
    else:
        list.head = x

    list.size += 1
```

Trường hợp `q` vốn là nút đầu, `p = null` và cần cập nhật `head = x`. Sau đó `x.prev = null`; bất biến đầu danh sách được bảo toàn.

**Chi phí cập nhật liên kết:** `O(1)`; kết quả không phụ thuộc số nút đang có. Cả `insert_before` và `insert_after` đều không cần dịch chuyển hàng loạt phần tử như khi chèn vào giữa mảng liên tiếp.

## 6. Xóa chính nút đã có tham chiếu

Giả sử cần xóa `B` khỏi chuỗi `A ⇄ B ⇄ C`. Vì `B` có `prev = A` và `next = C`, ta nối trực tiếp hai láng giềng lại với nhau:

```text
Trước:
A ◀──▶ B ◀──▶ C
        x

Sau:
A ◀──────────▶ C       B (đã tách khỏi danh sách)
```

Gọi `x` là nút cần xóa, `p = x.prev` và `q = x.next`:

```text
remove(list, x):
    require x belongs to list and x is not a sentinel
    p = x.prev
    q = x.next

    if p != null:
        p.next = q
    else:
        list.head = q

    if q != null:
        q.prev = p
    else:
        list.tail = p

    x.prev = null
    x.next = null
    list.size -= 1

    // Sau bước này, x đã tách khỏi list.
    // Ai chịu trách nhiệm hủy/giải phóng x phụ thuộc hợp đồng sở hữu.
```

Đối với nút ở giữa, chỉ cần đổi `p.next` và `q.prev`. Nếu `x` là nút đầu, ta sửa `head`; nếu `x` là nút cuối, ta sửa `tail`. Nếu `x` là **nút duy nhất**, cả `head` lẫn `tail` thành `null`.

Lưu ý: **tách nút khỏi danh sách** và **hủy/giải phóng đối tượng nút** là hai hành động liên quan nhưng không đồng nhất. Trong C/C++ với quyền sở hữu độc quyền, thao tác xóa thường giải phóng nút sau khi tháo liên kết. Trong Python, một biến bên ngoài có thể vẫn tham chiếu đến đối tượng nút đã tháo; bộ nhớ chỉ được thu hồi khi cơ chế quản lý bộ nhớ xác định không còn tham chiếu phù hợp.

Đối với cấu trúc lưu giá trị có destructor phức tạp, **cập nhật liên kết `O(1)`** không đồng nghĩa toàn bộ chi phí hủy mọi tài nguyên bên trong giá trị chắc chắn `O(1)`.

## 7. Tại sao danh sách liên kết đơn không giống danh sách đôi?

Trong **danh sách liên kết đơn**, mỗi nút chỉ có `next`. Nếu ta được cho **tham chiếu tới nút `B`** nhưng không có tham chiếu tới **nút `A` đứng trước**, muốn xóa chính `B` thông thường phải tìm `A` từ `head`, tốn `O(n)` trong trường hợp xấu.

```text
Danh sách đơn:
head
 ↓
A ───▶ B ───▶ C ───▶ null
        ↑
     biết B, chưa biết A

Danh sách đôi:
A ◀──▶ B ◀──▶ C
        ↑
     biết B ⇒ đọc B.prev để lấy A
```

Có một mẹo dành riêng cho một số danh sách đơn: **chép giá trị/nội dung của nút kế tiếp vào nút hiện tại rồi xóa nút kế tiếp**. Nhưng mẹo này **không thực sự xóa đúng đối tượng nút đã được tham chiếu**; nó thay đổi danh tính logic, không dùng được nếu đang xóa nút cuối, và có thể phá vỡ các tham chiếu hoặc bất biến khác. Vì thế, không nên dùng mẹo đó để khẳng định thao tác “xóa chính nút bất kỳ đã biết” của danh sách đơn luôn `O(1)`.

Trong danh sách đôi, `prev` bổ sung chi phí bộ nhớ mỗi nút và công việc duy trì liên kết, đổi lại hỗ trợ việc xóa nút đã biết theo `O(1)` một cách trực tiếp.

## 8. Hai cách xử lý nút đầu/cuối: kiểm tra null hoặc dùng sentinel

Trong các mã giả ở trên, phải xét các nhánh `p = null` và `q = null` để cập nhật `head`/`tail`. Một thiết kế khác là dùng **hai nút canh gác**:

- `head_sentinel` là nút giả đứng trước phần tử đầu.
- `tail_sentinel` là nút giả đứng sau phần tử cuối.
- Nút canh gác **không phải dữ liệu người dùng** và không được xóa như nút thường.

```text
Danh sách rỗng:
HEAD ◀────────▶ TAIL
(giả)             (giả)

Danh sách có dữ liệu:
HEAD ◀──▶ A ◀──▶ B ◀──▶ C ◀──▶ TAIL
(giả)                          (giả)
```

Khi có sentinel, tất cả nút dữ liệu thật đều có **hai láng giềng khác null**. Vì vậy, có thể dùng cùng một phép chèn/xóa cho nút đầu, nút giữa và nút cuối; chúng chỉ khác giá trị `prev`/`next`.

Giả sử cần chèn `x` giữa hai nút kề nhau `left` và `right`:

```text
link_between(left, right, x):
    require left.next == right and right.prev == left
    require x is not linked into a list

    x.prev = left
    x.next = right
    left.next = x
    right.prev = x
```

Với nút dữ liệu `x` đang liên kết:

```text
unlink(x):
    require x is a real node in this list

    x.prev.next = x.next
    x.next.prev = x.prev
    x.prev = null
    x.next = null
```

Hai hàm lõi này không cần xử lý biên riêng. `head_sentinel.next` là nút đầu hoặc `tail_sentinel` nếu rỗng; `tail_sentinel.prev` là nút cuối hoặc `head_sentinel` nếu rỗng. Các kiểm tra “đang thuộc danh sách nào” và “đã tháo nút hay chưa” vẫn cần được đặt ở lớp giao diện công khai.

## 9. Cài đặt Python với sentinel và tham chiếu nút

Ví dụ sau minh họa **nút tự chứa `prev`/`next`**, hai sentinel, và việc từ chối thao tác với **nút đã bị tách** hoặc **nút thuộc danh sách khác**. Trường `owner` là dấu nhận biết thành viên được duy trì bởi lớp, nhờ đó kiểm tra tư cách thành viên trong ví dụ diễn ra `O(1)`.

```python
class Node:
    __slots__ = ("value", "prev", "next", "owner")

    def __init__(self, value, owner):
        self.value = value
        self.prev = None
        self.next = None
        self.owner = owner


class DoublyLinkedList:
    def __init__(self):
        self.head = Node(None, self)  # Sentinel đầu.
        self.tail = Node(None, self)  # Sentinel cuối.
        self.head.next = self.tail
        self.tail.prev = self.head
        self.size = 0

    def _require_member(self, node):
        if (not isinstance(node, Node)
                or node.owner is not self
                or node is self.head
                or node is self.tail):
            raise ValueError("Nút không hợp lệ trong danh sách này")

    def _insert_between(self, left, right, value):
        # Chỉ gọi nội bộ khi left và right đang là hai nút kề nhau.
        new_node = Node(value, self)
        new_node.prev = left
        new_node.next = right
        left.next = new_node
        right.prev = new_node
        self.size += 1
        return new_node

    def append(self, value):
        return self._insert_between(self.tail.prev, self.tail, value)

    def prepend(self, value):
        return self._insert_between(self.head, self.head.next, value)

    def insert_after(self, node, value):
        self._require_member(node)
        return self._insert_between(node, node.next, value)

    def insert_before(self, node, value):
        self._require_member(node)
        return self._insert_between(node.prev, node, value)

    def remove(self, node):
        self._require_member(node)
        left = node.prev
        right = node.next

        left.next = right
        right.prev = left
        self.size -= 1

        node.prev = None
        node.next = None
        node.owner = None  # Tham chiếu cũ không còn là nút của list.
        return node.value

    def values(self):
        cursor = self.head.next
        while cursor is not self.tail:
            yield cursor.value
            cursor = cursor.next


items = DoublyLinkedList()
a = items.append("A")
c = items.append("C")
b = items.insert_after(a, "B")
print(list(items.values()))   # ['A', 'B', 'C']

print(items.remove(b))        # B
print(list(items.values()))   # ['A', 'C']
print(items.size)             # 2

try:
    items.remove(b)           # Không được xóa lần thứ hai.
except ValueError as error:
    print(error)              # Nút không hợp lệ trong danh sách này
```

### Những gì ví dụ bảo đảm

- `append`, `prepend`, `insert_after`, `insert_before` và `remove` cập nhật **một số cố định liên kết**, do đó `O(1)` theo mô hình thao tác trên nút.
- `values()` phải đi qua từng phần tử, tốn `O(n)` để duyệt toàn bộ.
- `size` được cập nhật trong `O(1)` sau mỗi phép thay đổi, nên đọc `size` không cần đếm lại.
- Kiểm tra `owner is self` ngăn thao tác với tham chiếu đã tháo và phần lớn trường hợp nhầm danh sách, với điều kiện người gọi không tự ý sửa các trường nội bộ của nút.
- Nút `b` sau `remove` vẫn có thể tồn tại trong Python vì biến `b` còn giữ tham chiếu; tuy nhiên `b.owner = None`, nên **không còn hợp lệ như một nút của danh sách**.

Đây là **mã minh họa cấu trúc dữ liệu**, không có cơ chế khóa cho truy cập đồng thời. Các lớp `Node` và `DoublyLinkedList` dùng Python cho dễ quan sát; việc gán `prev`/`next` từ mã bên ngoài hoặc chỉnh `owner` thủ công có thể phá bất biến. Một thư viện dùng trong sản phẩm thường sẽ **đóng gói** trạng thái nội bộ và quy định rõ các thao tác được hỗ trợ.

## 10. Nhìn rõ chi phí O(1) và chi phí bị bỏ sót

Giả sử danh sách có `n` nút:

| Thao tác | Đã có tham chiếu cần thiết? | Chi phí thường gặp |
|---|---|---|
| Chèn sau một nút đã biết | Có | `O(1)` cập nhật liên kết |
| Chèn trước một nút đã biết | Có | `O(1)` cập nhật liên kết |
| Xóa chính nút đã biết | Có | `O(1)` cập nhật liên kết |
| Thêm đầu khi lưu `head` hoặc sentinel | Có vị trí đầu | `O(1)` |
| Thêm cuối khi lưu `tail` hoặc sentinel | Có vị trí cuối | `O(1)` |
| Tìm nút có giá trị `v` từ đầu | Chưa | `O(n)` trường hợp xấu |
| Truy cập “phần tử thứ `i`” từ đầu | Chưa có tham chiếu nút thứ `i` | `O(n)` trường hợp xấu |
| Duyệt tất cả nút | Không cần vị trí cụ thể | `\Theta(n)` |
| Xóa mọi nút và thu hồi cấu trúc | Phải xử lý toàn bộ nút | `O(n)` thao tác duyệt/hủy, nếu hủy mỗi nút là `O(1)` |
| Kiểm tra thành viên bằng cách **duyệt từ head** | Chưa có metadata owner | `O(n)` |
| Kiểm tra thành viên bằng **owner được duy trì đúng** | Có metadata owner | `O(1)` |

Các kết luận `O(1)` về chèn/xóa **không bao gồm** chi phí đi tìm nút theo giá trị nếu nút chưa được định vị. Chúng cũng giả định không phát sinh công việc không hằng số để sao chép giá trị, cấp phát nút, chạy destructor hoặc kiểm tra tư cách thành viên bằng cách quét.

Một chương trình liên tục “tìm phần tử bằng `42` rồi xóa” có thể vẫn mất **`O(n)` cho mỗi lần** vì phần tìm kiếm. Nhưng một chương trình đã giữ handle tới phần tử, như khi kết hợp **bảng băm ánh xạ khóa → nút**, có thể tìm khóa với chi phí kỳ vọng `O(1)` rồi xóa nút bằng `O(1)`; cần đồng bộ map với danh sách sau mọi thay đổi và tính thêm chi phí của bảng băm.

## 11. Tham chiếu cũ, quyền sở hữu và giải phóng nút

Khi `remove(x)` hoàn thành, phải phân biệt:

1. **Trạng thái trong danh sách:** `x` không còn thuộc chuỗi `prev`/`next` hợp lệ.
2. **Vòng đời đối tượng:** `x` có còn tồn tại trong bộ nhớ không?
3. **Quyền sở hữu:** ai chịu trách nhiệm thu hồi hoặc tái sử dụng vùng nhớ của `x`?

Trong ví dụ Python, biến `x` bên ngoài có thể giữ đối tượng sống sau khi tháo khỏi danh sách, nhưng `owner` đã được xóa để từ chối thao tác lần nữa. Trong C/C++, nếu danh sách quản lý nút bằng cấp phát động và `remove` giải phóng nút, **mọi con trỏ hoặc tham chiếu đến nút đã giải phóng trở thành không hợp lệ**; việc dùng lại có thể gây **use-after-free**, và giải phóng thêm lần nữa có thể gây **double free**.

### Những lỗi dễ gặp

| Lỗi | Điều gì hỏng? | Cách phòng tránh |
|---|---|---|
| Chỉ cập nhật `p.next`, quên `q.prev` | Hai chiều trỏ không nhất quán | Luôn cập nhật hai liên kết của cặp nút kề |
| Chèn cùng một nút đang thuộc danh sách lần nữa | Tạo liên kết lặp hoặc vòng không mong muốn | Chỉ chèn nút mới/tách rời; muốn di chuyển dùng thao tác riêng |
| Xóa nút đầu/cuối mà quên `head`/`tail` | Tham chiếu biên sai | Xử lý nhánh biên hoặc dùng hai sentinel |
| Xóa sentinel | Mất cấu trúc khung | Cấm xóa sentinel ở giao diện công khai |
| Xóa nút đã tháo | `prev`/`next` không còn hợp lệ | Kiểm tra trạng thái membership; vô hiệu handle |
| Xóa nút của danh sách khác | Phá cả hai danh sách | Kiểm tra owner hoặc bảo đảm tiền điều kiện |
| Dùng con trỏ nút sau `free`/`delete` | Use-after-free | Không sử dụng lại; thiết kế ownership rõ ràng |
| Mỗi lần “xóa” lại duyệt toàn danh sách để tìm nút | Thời gian thành `O(n)` | Chuyển đúng tham chiếu/iterator; dùng metadata nếu cần kiểm tra nhanh |

Trong hệ thống có **nút pool** hoặc tái sử dụng vùng nhớ, con trỏ cũ còn nguy hiểm hơn: địa chỉ có thể được tái sử dụng cho nút khác. Các thiết kế cần handle bền vững thường dùng **ID/generation** hoặc cơ chế kiểm tra hiệu lực thay vì dựa hoàn toàn vào địa chỉ thô.

## 12. Di chuyển một nút đã biết sang vị trí khác

Chèn/xóa có thể kết hợp để **chuyển vị trí** một nút đã biết mà không cần cấp phát một nút mới. Ví dụ muốn di chuyển `B` ra sau `D`:

```text
Ban đầu:
A ◀──▶ B ◀──▶ C ◀──▶ D

Tách B:
A ◀──▶ C ◀──▶ D       B (đã tháo liên kết)

Liên kết lại sau D:
A ◀──▶ C ◀──▶ D ◀──▶ B
```

Nếu `B` và `D` đều thuộc **cùng một danh sách**, không phải sentinel, thì:

1. Kiểm tra `B is D`: di chuyển sau chính nó là phép không làm gì.
2. Kiểm tra `B` đang đứng ngay sau `D`: cũng không cần thao tác.
3. Tách `B` bằng cách nối `B.prev` với `B.next`.
4. Nối `B` vào sau `D` bằng cách cập nhật bốn liên kết ở vị trí mới.

Số trường con trỏ thay đổi là hằng số, nên **di chuyển một nút trong cùng danh sách là `O(1)`** khi đã có hai tham chiếu hợp lệ. `size` không đổi. Cần tránh chèn nút khi nó vẫn đang được liên kết theo vị trí cũ vì dễ tạo vòng và làm mất các nút nằm giữa.

**Chuyển giữa hai danh sách** cần thêm quy tắc về ownership và tư cách thành viên. Nếu cấu trúc lưu `node.owner`, chuyển một nút phải đổi owner và cập nhật `size` ở cả hai danh sách. Với thao tác chuyển **một nút**, số cập nhật vẫn có thể là `O(1)`; với chuyển **một đoạn gồm nhiều nút**, việc cập nhật owner cho từng nút có thể mất `O(k)` dù riêng thay đổi liên kết ở hai đầu đoạn chỉ cần `O(1)`.

## 13. Ứng dụng: bộ nhớ đệm LRU và danh sách đôi

Một ví dụ kinh điển cần **xóa hoặc di chuyển nút đã có tham chiếu** là cache theo chính sách **Least Recently Used (LRU)**. Cache thường duy trì:

- **Bảng băm:** ánh xạ `key → node` trong danh sách đôi, để tìm nhanh nút của khóa.
- **Danh sách liên kết đôi:** sắp xếp các nút theo thời điểm sử dụng gần nhất, ví dụ đầu danh sách là mới dùng nhất, cuối là ít dùng gần đây nhất.

Khi đọc thành công một khóa đã tồn tại:

1. Tra bảng băm tìm nút tương ứng, **kỳ vọng `O(1)`** theo giả định về hàm băm và hệ số tải.
2. Tháo nút khỏi vị trí cũ trong danh sách đôi, **`O(1)`**.
3. Đưa chính nút đó về đầu danh sách, **`O(1)`**.

Khi cache đầy và phải đẩy một phần tử ra, nó lấy nút cuối `tail.prev` (nếu dùng sentinel), xóa nút khỏi danh sách `O(1)` và xóa khóa tương ứng khỏi bảng băm **kỳ vọng `O(1)`**.

```mermaid
flowchart TD
    A["Yêu cầu key"] --> B{"Key có trong bảng băm?"}
    B -->|"Có"| C["Lấy tham chiếu nút"]
    C --> D["Tháo nút khỏi vị trí cũ"]
    D --> E["Gắn nút lên đầu danh sách đôi"]
    B -->|"Không"| F["Tạo dữ liệu và nút mới"]
    F --> G["Thêm vào đầu và cập nhật bảng băm"]
    G --> H{"Vượt sức chứa?"}
    H -->|"Có"| I["Xóa nút cuối và mục băm tương ứng"]
    H -->|"Không"| J["Kết thúc"]
    E --> J
    I --> J
```

Điểm đáng học ở đây là **kết hợp hai cấu trúc dữ liệu có thế mạnh bổ sung**. Danh sách đôi tự nó không tìm khóa nhanh, bảng băm tự nó không duy trì thứ tự LRU bằng phép cập nhật liên kết đơn giản. Khi giữ tham chiếu từ bảng băm tới đúng nút, thao tác thường gặp có thể đạt **thời gian kỳ vọng `O(1)`**. Nếu cần bộ nhớ giới hạn chính xác, còn phải tính metadata của bảng băm, hai con trỏ ở mỗi nút và chi phí lưu khóa/giá trị.

## 14. C++ std::list: iterator là vị trí đã biết

Trong thư viện chuẩn C++, `std::list<T>` là danh sách liên kết đôi. Những thao tác `insert` và `erase` **tại vị trí iterator hợp lệ đã có sẵn** có độ phức tạp `O(1)` cho một phần tử.

```cpp
#include <iostream>
#include <list>

int main() {
    std::list<int> numbers{10, 20, 30};

    auto it = numbers.begin();
    ++it;                          // it trỏ tới phần tử 20.

    auto inserted = numbers.insert(it, 15); // Chèn 15 trước 20.
    auto following = numbers.erase(it);     // Xóa 20, trả iterator tới 30.

    // KHÔNG dùng it sau erase: iterator đã bị vô hiệu.
    std::cout << *inserted << " " << *following << '\n'; // 15 30

    for (int value : numbers) {
        std::cout << value << " "; // 10 15 30
    }
}
```

Ở đây, phép tăng iterator `++it` chỉ minh họa cách lấy vị trí thứ hai trong ví dụ nhỏ. Trong danh sách dài, nếu phải **duyệt để lấy iterator tới vị trí cần thao tác** thì thời gian tìm vị trí vẫn có thể là `O(n)`.

Trong `std::list`, việc chèn một phần tử thường **không làm mất hiệu lực iterator/tham chiếu tới các phần tử đang có**; việc xóa một phần tử làm mất hiệu lực iterator/tham chiếu **tới chính phần tử bị xóa**. Không dùng lại `it` sau `erase(it)`. `erase` trả về iterator của phần tử kế tiếp để việc tiếp tục duyệt thuận tiện hơn.

Một số thư viện hỗ trợ `splice`, cho phép chuyển nút giữa các vị trí mà không chép lại giá trị. Tuy nhiên, quy tắc độ phức tạp của `splice` phụ thuộc overload và quan hệ giữa các danh sách, nên cần đọc hợp đồng API cụ thể thay vì mặc định mọi thao tác chuyển cả đoạn đều `O(1)`.

## 15. Đồng thời và tính nguyên tử của cập nhật liên kết

Các phép chèn/xóa vừa học thực hiện **nhiều phép ghi con trỏ**. Trong chương trình đơn luồng, từng bước có thể được thực hiện liên tiếp theo đúng thứ tự; nhưng trong chương trình đa luồng, một luồng khác có thể nhìn thấy **trạng thái cập nhật dở dang** nếu không có cơ chế đồng bộ.

Ví dụ, khi xóa `B` khỏi `A ⇄ B ⇄ C`, luồng thứ nhất có thể đã ghi `A.next = C` nhưng chưa ghi `C.prev = A`. Luồng thứ hai lúc này có thể đi theo liên kết ngược và thấy cấu trúc không nhất quán.

Vì vậy, **`O(1)` về số phép gán không đồng nghĩa thao tác là nguyên tử (atomic) hoặc an toàn luồng (thread-safe)**. Nếu nhiều luồng cùng thao tác, cần khóa hoặc thuật toán đồng thời có cơ chế bảo vệ và thu hồi bộ nhớ riêng. Với danh sách lock-free, an toàn vòng đời nút còn có thể cần kỹ thuật như hazard pointers hoặc epoch-based reclamation; không thể chỉ áp dụng mã giả thông thường.

## 16. Quy trình kiểm tra khi viết thao tác chèn/xóa

Khi cài đặt danh sách đôi mới, có thể tự kiểm tra theo trình tự:

1. **Xác định hợp đồng:** thao tác nhận tham chiếu tới nút hay giá trị cần tìm? Nút có chắc thuộc đúng danh sách không?
2. **Chọn mô hình biên:** dùng `head`/`tail` với `null`, hay dùng hai sentinel?
3. **Giữ láng giềng trước khi sửa:** lấy `p = x.prev` và `q = x.next` để không làm mất đường liên kết.
4. **Sửa đủ hai chiều:** sau khi chèn/xóa, bảo đảm với mọi cặp nút kề `a.next = b` thì `b.prev = a`.
5. **Cập nhật metadata:** `size`, `head`, `tail` và `owner` nếu có.
6. **Quy định vòng đời:** nút vừa xóa được giải phóng, chuyển giao quyền sở hữu hay chỉ tách khỏi danh sách?
7. **Tính đúng chi phí:** phân biệt thời gian tìm vị trí, cấp phát/hủy giá trị và thời gian cập nhật liên kết.
8. **Kiểm tra trường hợp biên:** danh sách rỗng, một nút, chèn trước đầu, chèn sau cuối, xóa đầu/cuối, xóa hai lần, dùng nút thuộc danh sách khác.

### Một vài bất biến có thể kiểm thử

Với danh sách **dùng hai sentinel**:

- `head.prev is None` và `tail.next is None`.
- `head.next.prev is head` và `tail.prev.next is tail`.
- Khi duyệt từ `head.next` theo `next`, gặp `tail` sau đúng `size` nút dữ liệu.
- Từ mỗi nút dữ liệu `node`, cả `node.prev.next is node` và `node.next.prev is node` đều đúng.
- Sau khi `remove(node)` thành công, `node.owner` không còn là danh sách cũ (nếu dùng metadata owner), và lần xóa lại bị từ chối.

Việc kiểm tra **toàn bộ danh sách** sau mỗi phép cập nhật sẽ tốn `O(n)`; nó rất hữu ích khi phát triển và gỡ lỗi, nhưng nếu làm sau **mọi thao tác trong sản phẩm**, ta không thể tiếp tục gọi tổng thao tác ấy là `O(1)`. Phân tích phải tính luôn công việc kiểm tra thực sự được thực thi.

## 17. Bài tập vận dụng

**Bài 1 — Chèn ở giữa.** Danh sách `A ⇄ B ⇄ C`; đã có tham chiếu `p` tới `B`. Hãy viết giá trị của bốn liên kết cần cập nhật khi chèn nút mới `X` sau `B`.

**Gợi ý:** Lưu `q = B.next` (tức `C`), đặt `X.prev = B`, `X.next = C`, `B.next = X` và `C.prev = X`.

**Bài 2 — Chèn trước đầu.** Danh sách không có sentinel đang có `head = tail = A`. Chèn `X` trước `A` thì `head`, `tail` và các trường liên kết ra sao?

**Gợi ý:** `X.prev = null`, `X.next = A`, `A.prev = X`, `head = X`; `tail` vẫn là `A`, `A.next = null`.

**Bài 3 — Xóa nút duy nhất.** Trong danh sách không có sentinel, chỉ có nút `N`. Sau `remove(N)`, `head` và `tail` phải bằng gì?

**Gợi ý:** Cả hai thành `null`, `size` giảm từ 1 về 0; `N` phải được tách liên kết và xử lý vòng đời đúng hợp đồng.

**Bài 4 — So sánh độ phức tạp.** Có `n` nút và cần xóa một nút chứa khóa `k`. (a) Chỉ có `head`; (b) đã có handle tới đúng nút; (c) có bảng băm `key → node`. Phân tích chi phí.

**Gợi ý:** (a) tìm `O(n)` rồi xóa `O(1)`, tổng `O(n)`. (b) xóa liên kết `O(1)`. (c) tra bảng băm **kỳ vọng `O(1)`** và xóa liên kết `O(1)`, đồng thời cập nhật bảng băm đúng hợp đồng.

**Bài 5 — Phát hiện lỗi.** Đoạn sau xóa nút giữa `x`:

```text
x.prev.next = x.next
// quên cập nhật x.next.prev
```

**Gợi ý:** Duyệt theo `next` có thể bỏ qua `x`, nhưng nút bên phải vẫn giữ `prev` trỏ ngược về `x`; bất biến hai chiều bị phá. Phải cập nhật `x.next.prev = x.prev`.

**Bài 6 — Tham chiếu đã xóa.** Đã gọi `remove(x)` thành công; một thành phần khác vẫn giữ `x`. Thành phần ấy có được tiếp tục gọi `insert_after(x, v)` không?

**Gợi ý:** Không. `x` không còn là nút hợp lệ trong danh sách; với bộ nhớ quản lý thủ công, nó có thể đã bị giải phóng. Với Python, đối tượng có thể còn sống nhưng `owner`/liên kết đã bị xóa. Cần có handle mới hợp lệ hoặc một giao thức gắn lại nút tách rời được thiết kế rõ.

**Bài 7 — Nhiều thao tác di chuyển.** Một ứng dụng cần thường xuyên đưa nút được truy cập lên đầu danh sách. Vì sao một danh sách đôi kết hợp bảng băm phù hợp hơn chỉ dùng danh sách đơn?

**Gợi ý:** Bảng băm cho tham chiếu nút **kỳ vọng `O(1)`**, danh sách đôi cho phép biết cả hai láng giềng rồi tách/gắn nút `O(1)`. Với danh sách đơn, chỉ biết nút nhưng không biết nút trước có thể phải tìm lại người đứng trước.

## 18. Tổng kết

**Danh sách liên kết đôi đổi thêm một liên kết `prev` ở mỗi nút để hỗ trợ cập nhật hai chiều hiệu quả.** Khi đã có tham chiếu hợp lệ tới nút cần thao tác, chèn trước/sau hoặc xóa nút chỉ cần **một số hằng định phép gán liên kết**, nên có **chi phí cập nhật `O(1)`** trong mô hình thông dụng.

Độ phức tạp đó có **tiền điều kiện**: nút phải còn sống, thuộc đúng danh sách, có liên kết hợp lệ và không cần duyệt để xác định vị trí. Khi chỉ biết giá trị cần tìm, tổng thời gian vẫn có thể là `O(n)`. Sau thao tác, phải duy trì bất biến `next.prev` và `prev.next`, xử lý đúng `head`/`tail` hoặc sentinel, cập nhật `size`, và xác định rõ vòng đời của nút đã xóa.

Nắm chắc những điều kiện này giúp bạn không chỉ cài đặt đúng danh sách đôi mà còn hiểu vì sao nó phù hợp với **LRU cache, hàng đợi nút và các cấu trúc cần di chuyển phần tử tại vị trí đã biết**, cũng như khi nào **mảng động, bảng băm hoặc cấu trúc khác** là lựa chọn hợp lý hơn.
