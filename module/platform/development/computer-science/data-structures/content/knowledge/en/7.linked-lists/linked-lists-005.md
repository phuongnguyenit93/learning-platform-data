# Xóa đầu, xóa sau nút và giới hạn khi chỉ biết nút cần xóa

Trong **danh sách liên kết đơn** (*singly linked list*), các phần tử không nhất thiết nằm liên tiếp trong bộ nhớ. Mỗi **nút** (*node*) chứa dữ liệu và một liên kết `next` đến nút tiếp theo. Vì vậy, thao tác xóa không giống mảng: không cần dịch hàng loạt phần tử, nhưng phải sửa **đúng liên kết trỏ tới nút bị xóa**.

Bài này thuộc chương **Danh sách liên kết** của mô-đun cấu trúc dữ liệu. Ta sẽ làm rõ ba tình huống dễ nhầm: **xóa nút đầu**, **xóa nút nằm ngay sau một nút đã biết** và **xóa khi chỉ được cung cấp chính nút cần xóa**. Từ đó, ta xác định được tiền điều kiện, bất biến, giới hạn thao tác và chi phí thời gian/bộ nhớ. Những nguyên tắc này còn giúp lựa chọn danh sách liên kết so với mảng, stack, queue, bảng băm, cây, heap và đồ thị theo nhu cầu thực tế.

Sau bài học, bạn có thể:

1. Mô tả thay đổi của `head`, `tail`, `next` và `size` khi xóa.
2. Thực hiện xóa đầu và xóa sau một nút đã biết trong **O(1)**, với những giả định được nói rõ.
3. Giải thích tại sao **chỉ biết con trỏ tới nút cần xóa** không đủ để xóa mọi nút của danh sách liên kết đơn trong O(1).
4. Phân biệt thủ thuật **sao chép dữ liệu từ nút kế tiếp** với thao tác thực sự gỡ bỏ đúng đối tượng nút.
5. Chọn cách xử lý phù hợp khi còn các tham chiếu ngoài, có metadata `tail/size` hoặc có yêu cầu giải phóng bộ nhớ.

## 1. Mô hình danh sách liên kết đơn và các bất biến

Xét danh sách chứa bốn nút với giá trị A, B, C, D:

```text
head                                         tail
 │                                            │
 ▼                                            ▼
[ A | next ] ──→ [ B | next ] ──→ [ C | next ] ──→ [ D | null ]

size = 4
```

Ở đây, **head** là tham chiếu tới nút đầu, **tail** là tham chiếu tới nút cuối (nếu cấu trúc có lưu), và **size** là số nút có thể đi tới từ head bằng cách đi theo `next`. Trong một danh sách đơn tuyến tính không có chu trình, các bất biến thường là:

- **Danh sách rỗng:** `head = null`, `tail = null`, `size = 0`.
- **Danh sách không rỗng:** `head` và `tail` cùng khác null, `size ≥ 1`.
- **Nút cuối:** `tail.next = null`.
- **Tính liên thông theo thứ tự:** bắt đầu từ `head`, lần theo `next` tới đúng `size` nút phân biệt rồi gặp null, không có chu trình.
- **Giá trị logic và thứ tự:** xóa một phần tử phải để lại các phần tử khác theo đúng thứ tự trước đó, trừ khi đặc tả cho phép thay đổi thứ tự.

Một nút có thể được cài đặt khái niệm như:

```python
class Node:
    def __init__(self, value, next_node=None):
        self.value = value
        self.next = next_node
```

**Phân biệt nút và giá trị:** hai nút có thể cùng chứa giá trị 7 nhưng vẫn là hai **đối tượng nút khác nhau**. Nếu bên ngoài giữ tham chiếu tới một nút cụ thể, thay dữ liệu trong nút đó không đồng nghĩa với việc đã xóa chính nút theo yêu cầu.

### Chỉnh con trỏ khác với tìm vị trí

Trong danh sách đơn, từ nút P ta biết `P.next` nhưng thông thường **không biết nút nào đang trỏ tới P**. Chỉ khi có tham chiếu tới `head` của cấu trúc, tới **nút đứng trước**, hoặc tới chính **ô liên kết** trỏ đến mục tiêu, ta mới có thể thay đổi liên kết đến mục tiêu một cách trực tiếp.

| Dữ kiện đã có | Điều có thể làm ngay | Điều còn thiếu |
| --- | --- | --- |
| Có quyền cập nhật `head` | Xóa nút đầu trực tiếp | Không cần tìm nút trước đầu |
| Có nút P hợp lệ và `P.next` | Xóa nút **sau P** trực tiếp | Không cần tìm nút trước mục tiêu |
| Chỉ có nút X cần xóa | Có thể đọc `X.next` | Không biết liên kết nào trỏ tới X; khó gỡ X đúng nghĩa |
| Có `head` và biết mục tiêu X | Duyệt tìm nút đứng trước X | Thường phải mất thời gian O(n) |

## 2. Xóa nút đầu: cập nhật head trước

Gọi `delete_front()` là thao tác xóa nút đầu và trả về giá trị của nó. Nếu danh sách không rỗng, có thể làm bằng ba bước:

1. Lưu tham chiếu `old_head = head` để giữ nút sẽ bị loại.
2. Gán `head = old_head.next` để đầu danh sách chuyển sang nút kế tiếp.
3. Giảm `size` một đơn vị; nếu `head == null` thì đặt `tail = null`. Cuối cùng giải phóng hoặc tách nút cũ theo cơ chế quản lý bộ nhớ.

```text
Trước:
head ──→ [ A ] ──→ [ B ] ──→ [ C ] ──→ null
tail ──────────────────────▲
size = 3

Sau delete_front() (trả về A):
         head
          │
          ▼
         [ B ] ──→ [ C ] ──→ null
                    ▲
                   tail
size = 2

Nút [ A ] bị tách khỏi danh sách logic.
```

Thao tác sửa **một số lượng hằng các liên kết/metadata**, không cần đi qua B hay C, nên tốn **O(1) thời gian** và **O(1) bộ nhớ phụ** với giả định hủy một nút/phần tử có chi phí hằng số.

### Hai trường hợp biên quan trọng

**Danh sách rỗng:** không có nút nào để xóa. API phải quy định trả một kết quả “không có”, báo lỗi hoặc ném ngoại lệ; tuyệt đối không truy cập `head.next` khi `head` đang null.

**Danh sách một nút:** sau xóa phải đặt **cả head và tail về null**, đồng thời `size = 0`:

```text
Trước: head, tail ──→ [ A | null ]     size = 1
Sau:   head = null, tail = null       size = 0
```

Quên cập nhật `tail` sẽ để lại **tham chiếu đuôi cũ** dù danh sách rỗng. Về sau thao tác `append` dựa vào `tail` có thể nối vào một nút đã bị tách hoặc đã giải phóng.

### Đặc tả ngắn cho delete_front

| Thành phần | Quy tắc |
| --- | --- |
| Tiền điều kiện thành công | Danh sách không rỗng và các bất biến cấu trúc đang đúng |
| Kết quả | Giá trị của nút đứng đầu trước khi xóa |
| Hậu điều kiện | Kích thước giảm 1; head trỏ tới nút thứ hai trước đây hoặc null |
| Bất biến phải giữ | Tail hợp lệ; tail.next = null; danh sách còn lại giữ nguyên thứ tự |
| Chi phí | O(1) thời gian và O(1) bộ nhớ phụ, không tính hủy dữ liệu phức tạp |

Nếu thuật toán chỉ được **truyền một bản sao con trỏ head** mà không có quyền cập nhật head do người gọi sở hữu, nó không thể làm người gọi nhìn thấy đầu mới bằng cách gán lại biến cục bộ. Trong C cần **trả head mới** hoặc truyền `Node **head` (con trỏ tới biến head); trong lớp đối tượng có thể cập nhật `self.head`.

## 3. Xóa nút nằm sau một nút đã biết

Cho một nút P **đã được xác nhận thuộc danh sách**. Mục tiêu của `delete_after(P)` là xóa **P.next**, tức nút ngay sau P.

```text
Trước:

head ──→ [ A ] ──→ [ B ] ──→ [ C ] ──→ [ D ] ──→ null
                     ▲          ▲
                     P       victim=P.next

Sau delete_after(P), trả về C:

head ──→ [ A ] ──→ [ B ] ──────────────→ [ D ] ──→ null
                     ▲
                     P
```

Các bước cần thực hiện:

1. Kiểm tra P hợp lệ và `P.next` khác null.
2. Lưu `victim = P.next`.
3. Chuyển liên kết: `P.next = victim.next`.
4. Nếu `victim == tail`, cập nhật `tail = P`.
5. Giảm `size`; tách/giải phóng `victim` theo quy tắc bộ nhớ, trả giá trị nếu API yêu cầu.

Không cần biết **nút đứng trước P**, vì đã có liên kết `P.next` cần thay đổi. Không cần duyệt qua phần còn lại của danh sách. Chi phí là **O(1)** với giả định P đã có sẵn, hợp lệ và thuộc đúng danh sách.

**Điều kiện quan trọng:** `P.next` phải tồn tại. Nếu P chính là nút cuối, **không có nút sau P để xóa**. Việc P có thuộc danh sách đang thao tác hay không cũng phải được bảo đảm bởi **tiền điều kiện** hoặc một cơ chế xác minh khác.

### Khi nút bị xóa là tail

```text
Trước:
head ──→ [ A ] ──→ [ B ] ──→ [ C | null ]
                     ▲          ▲
                     P         tail

Sau delete_after(P):
head ──→ [ A ] ──→ [ B | null ]
                     ▲
                  P = tail
```

Nếu chỉ sửa `P.next` mà không đổi `tail`, danh sách nhìn từ head có thể vẫn đúng, nhưng metadata tail đã sai. Do đó, độ phức tạp O(1) của xóa sau một nút chỉ áp dụng **đầy đủ** khi thao tác có quyền cập nhật metadata của cấu trúc, nếu metadata đó tồn tại.

## 4. Cài đặt mẫu trong Python: giữ đồng bộ head, tail và size

Ví dụ sau sử dụng một danh sách liên kết đơn không có chu trình. `append` chỉ để tạo dữ liệu thử, còn hai thao tác chính là `delete_front` và `delete_after`.

```python
class Node:
    def __init__(self, value):
        self.value = value
        self.next = None


class SinglyLinkedList:
    def __init__(self):
        self.head = None
        self.tail = None
        self.size = 0

    def append(self, value):
        node = Node(value)
        if self.head is None:
            self.head = node
            self.tail = node
        else:
            self.tail.next = node
            self.tail = node
        self.size += 1
        return node

    def delete_front(self):
        if self.head is None:
            raise IndexError("Danh sách rỗng")

        victim = self.head
        self.head = victim.next
        if self.head is None:
            self.tail = None
        self.size -= 1

        victim.next = None    # Tách nút cũ khỏi chuỗi liên kết
        return victim.value

    def delete_after(self, predecessor):
        # Tiền điều kiện: predecessor là nút thuộc danh sách này.
        if predecessor is None or predecessor.next is None:
            raise IndexError("Không tồn tại nút phía sau")

        victim = predecessor.next
        predecessor.next = victim.next
        if victim is self.tail:
            self.tail = predecessor
        self.size -= 1

        victim.next = None    # Tách nút, tránh giữ phần đuôi qua victim
        return victim.value

    def values(self):
        current = self.head
        while current is not None:
            yield current.value
            current = current.next


items = SinglyLinkedList()
for value in ["A", "B", "C", "D"]:
    items.append(value)

print(items.delete_front())       # A
print(list(items.values()))       # ['B', 'C', 'D']

print(items.delete_after(items.head()))  # C
print(list(items.values()))              # ['B', 'D']

print(items.delete_after(items.head()))  # D (đang là tail)
print(items.tail.value, items.size)      # B 1

print(items.delete_front())       # B
print(items.head, items.tail, items.size)  # None None 0
```

**Vì sao không xác minh predecessor thuộc danh sách?** Để xác minh một tham chiếu tùy ý có nằm trên chuỗi bắt đầu từ head hay không, cách đơn giản phải duyệt danh sách **O(n)**. Mã ở trên chọn **hợp đồng tiền điều kiện**: người gọi chỉ đưa nút thuộc đúng danh sách, vẫn còn hiệu lực. Nếu không bảo đảm điều đó, thao tác có thể sửa một chuỗi nút ngoài danh sách và làm `size/tail` sai.

Trong Python, việc ngắt liên kết không bắt buộc giải phóng đối tượng nút lập tức: một nút còn tham chiếu từ nơi khác vẫn có thể tồn tại. Còn trong C/C++ với cấp phát động, chương trình phải giải phóng nút bị xóa đúng cơ chế và không tiếp tục dùng con trỏ trỏ tới bộ nhớ đã giải phóng.

## 5. Chỉ biết chính nút cần xóa: tại sao không thể xóa tổng quát trong O(1)?

Đây là khác biệt quan trọng giữa **xóa sau một nút** và **xóa một nút đã biết**.

Cho danh sách:

```text
head ──→ [ A ] ──→ [ B ] ──→ [ C ] ──→ [ D | null ]
                     ▲
              chỉ được cho X=B
```

Muốn **thực sự gỡ B khỏi chuỗi**, phải khiến nút A trỏ sang C: `A.next = C`. Nhưng từ **chỉ con trỏ X=B**, danh sách liên kết đơn chỉ cho biết `B.next = C`; nó **không cung cấp liên kết A.next**. Nếu không có head, predecessor hoặc một chỉ mục ngược, ta không thể tìm ra và cập nhật liên kết từ A chỉ bằng phép truy cập theo `next` từ B.

Tình huống càng rõ ràng với **nút cuối**:

```text
head ──→ [ A ] ──→ [ B ] ──→ [ C | null ]
                                  ▲
                             chỉ có X=C
```

Để gỡ C, phải sửa `B.next = null`. Nhưng C không biết B là ai và `C.next` bằng null, nên không có nút kế tiếp để dùng cho bất kỳ thủ thuật thay thế nào. **Không có thuật toán O(1) tổng quát** để gỡ đúng mọi nút từ danh sách đơn chỉ từ con trỏ tới chính nút cần xóa, khi không có quyền truy cập liên kết trỏ tới nó.

### Thủ thuật thường gặp: sao chép nút kế tiếp vào nút hiện tại

Khi X **không phải nút cuối** và cấu trúc không yêu cầu giữ nguyên **định danh nút**, có thể gặp cách làm sau:

1. Lấy `successor = X.next`.
2. Sao chép dữ liệu của successor vào X.
3. Đặt `X.next = successor.next`.
4. Loại successor khỏi chuỗi.

```text
Trước, người gọi cho X=B:
head ──→ [ A ] ──→ [ B ] ──→ [ C ] ──→ [ D ] ──→ null
                     ▲          ▲
                     X       successor

Sau sao chép dữ liệu C vào X và bỏ successor:
head ──→ [ A ] ──→ [ C ] ─────────────→ [ D ] ──→ null
                     ▲
              vẫn là đối tượng nút X cũ
```

Đây là **xóa giá trị logic của X bằng cách thay bằng dữ liệu kế tiếp**, còn **đối tượng nút vật lý bị gỡ là successor**, không phải X. Với kiểu dữ liệu nhỏ, có thể thao tác trong **O(1)** dưới những giả định chặt chẽ; nhưng nó **không tương đương** thao tác xóa đúng đối tượng nút nếu các nơi khác còn tham chiếu tới X hoặc successor.

Ví dụ một hàm mang tính **minh họa giới hạn**, chỉ phù hợp với danh sách đơn thuần có trường `value`, `next` và không cần cập nhật metadata `tail/size`:

```python
def overwrite_with_successor(node):
    """Chỉ mô phỏng loại bỏ giá trị logic; yêu cầu node.next tồn tại."""
    if node is None or node.next is None:
        raise ValueError("Không áp dụng được cho nút cuối")

    successor = node.next
    node.value = successor.value
    node.next = successor.next


# Ví dụ: A -> B -> C -> D; giữ tham chiếu đến B.
a, b, c, d = (Node(x) for x in ("A", "B", "C", "D"))
a.next, b.next, c.next = b, c, d
overwrite_with_successor(b)

print(a.value, a.next.value, a.next.next.value)  # A C D
print(b is a.next)  # True: nút B cũ vẫn nằm trong chuỗi
print(c is b.next)  # False: nút C cũ đã bị bỏ qua
```

**Không gọi hàm này trên lớp SinglyLinkedList ở mục trước:** lớp đó lưu `tail` và `size`. Chỉ có tham chiếu node không đủ để cập nhật chắc chắn các metadata này; thủ thuật sẽ phá bất biến nếu không có thêm ngữ cảnh. Mã trên cũng không bảo đảm loại bỏ mọi tham chiếu ngoài tới successor.

### Những giới hạn mà cách “sao chép nút sau” không giải quyết được

| Điều kiện thực tế | Vấn đề |
| --- | --- |
| X là **nút cuối** | `X.next = null`; không tồn tại successor để sao chép. |
| Cấu trúc lưu **tail** và successor chính là tail | Sau thao tác, tail vẫn tham chiếu nút successor đã tách; cần cập nhật tail nhưng không có quyền truy cập đối tượng danh sách. |
| Cấu trúc lưu **size** | Số nút giảm nhưng metadata size không được cập nhật nếu chỉ có X. |
| Nơi khác giữ con trỏ/tham chiếu tới X | X vẫn tồn tại nhưng nội dung đã trở thành của successor; danh tính/ý nghĩa thay đổi. |
| Nơi khác giữ con trỏ tới successor | Successor đã bị bỏ khỏi chuỗi; trong C, nếu đã free thì con trỏ ngoài trở thành con trỏ treo. |
| Payload có sở hữu tài nguyên hoặc không thể sao chép | Gán đè có thể gây rò rỉ, cấp phát/hủy sai hoặc vi phạm hợp đồng của đối tượng. |
| Giá trị gắn với địa chỉ nút (ID, handle, callback, khóa chỉ mục) | Sao chép value không làm các tham chiếu/định danh ngoài chuyển sang nút mới đúng cách. |

Vì vậy, trong một API công khai, **không nên hứa “xóa nút bất kỳ O(1) khi chỉ biết nút đó”** mà không nêu rõ những giới hạn trên. Đặc biệt không thể dùng thủ thuật này để giải quyết bài toán **xóa nút cuối**.

## 6. Khi cần xóa chính xác nút đã biết, nên làm thế nào?

### Cách 1: Có head và duyệt để tìm predecessor

Nếu có quyền truy cập head, ta có thể duyệt từ đầu đến khi tìm được nút P sao cho `P.next is target`, sau đó gọi logic xóa sau P. Nếu target chính là head, dùng `delete_front`.

```python
def delete_exact_node(items, target):
    """Xóa đúng đối tượng target từ SinglyLinkedList."""
    if target is None or items.head is None:
        raise ValueError("Nút không có trong danh sách")

    if items.head is target:
        return items.delete_front()

    predecessor = items.head
    while predecessor is not None and predecessor.next is not target:
        predecessor = predecessor.next

    if predecessor is None:
        raise ValueError("Nút không có trong danh sách")

    return items.delete_after(predecessor)
```

Ở đây dùng `is` để so sánh **định danh đối tượng nút**, tránh nhầm hai nút có cùng value. Tìm predecessor có thể phải đi qua hầu hết danh sách, nên thao tác là **O(n)** trường hợp xấu; sau khi tìm thấy, sửa liên kết chỉ cần O(1).

Nếu target không thuộc danh sách, việc quét vẫn dừng ở null và báo lỗi. Không thể coi toàn bộ xóa là O(1) chỉ vì lệnh `predecessor.next = target.next` mất thời gian hằng số.

### Cách 2: Lưu nút đứng trước hoặc vị trí liên kết trỏ đến target

Khi thuật toán đã có `predecessor` (và target là `predecessor.next`), xóa mục tiêu đúng nghĩa trong O(1). Một API có thể chọn truyền **con trỏ tới ô liên kết** cần chỉnh thay vì chỉ truyền con trỏ tới nút.

Trong C, ví dụ ý tưởng sau nhận **Node \*\*link**, tức con trỏ tới biến head hoặc trường `next` của nút đứng trước:

```c
#include <stdbool.h>
#include <stdlib.h>

typedef struct Node {
    int value;
    struct Node *next;
} Node;

bool erase_at_link(Node **link) {
    if (link == NULL || *link == NULL) {
        return false;
    }

    Node *victim = *link;
    *link = victim->next;  /* Sửa đúng liên kết đang trỏ tới victim. */
    free(victim);          /* Giả định victim cấp phát bằng malloc. */
    return true;
}

/* Nếu muốn xóa đầu: erase_at_link(&head).
   Nếu muốn xóa sau P: erase_at_link(&P->next). */
```

Mã này minh họa **cơ chế nối lại liên kết**; nó giả định các nút cấp phát hợp lệ, không có con trỏ ngoài dùng sau khi free, và **không quản lý tail/size**. Nếu cấu trúc có tail/size, caller phải cập nhật những metadata đó như các mục trước. `Node **link` cung cấp **thông tin mạnh hơn chỉ biết Node *victim**: nó cho biết *địa chỉ của tham chiếu đang trỏ tới victim*.

### Cách 3: Danh sách liên kết đôi

Trong **danh sách liên kết đôi**, mỗi nút có `prev` và `next`:

```text
head         prev          next                 tail
 │            ↕             ↕                    │
 ▼            ↕             ↕                    ▼
[ A ] ⇄ [ B ] ⇄ [ C ] ⇄ [ D ]
```

Nếu đã có con trỏ tới nút C thuộc danh sách, có thể sửa `C.prev.next = C.next` và `C.next.prev = C.prev`, xử lý riêng head/tail khi C nằm ở biên. Với quyền cập nhật cấu trúc chủ và nút hợp lệ, thao tác này mất **O(1)** mà không cần tìm predecessor từ đầu.

Đổi lại, mỗi nút phải lưu thêm `prev`, cập nhật nhiều liên kết hơn và duy trì bất biến `next/prev` tương ứng. Chọn danh sách đôi khi nhu cầu xóa **đúng nút theo handle** thường xuyên đủ lớn để bù chi phí bộ nhớ và quản lý.

## 7. Cẩn thận với vòng đời con trỏ và bộ nhớ

Xóa một nút có hai mặt: **gỡ nút khỏi cấu trúc logic** và **xử lý bộ nhớ/tài nguyên của nút**. Trong C/C++, con trỏ tới nút đã `free` hoặc `delete` không còn hợp lệ để truy cập. Trong Python, một đối tượng đã bị bỏ khỏi chuỗi `next` vẫn có thể sống nếu còn tham chiếu khác.

Ví dụ xóa đầu trong C, giả định `List` có head/tail/size và mọi nút được cấp bằng `malloc`:

```c
#include <stdbool.h>
#include <stddef.h>
#include <stdlib.h>

typedef struct Node {
    int value;
    struct Node *next;
} Node;

typedef struct {
    Node *head;
    Node *tail;
    size_t size;
} List;

bool pop_front(List *list, int *result) {
    if (list == NULL || result == NULL || list->head == NULL) {
        return false;
    }

    Node *victim = list->head;
    *result = victim->value;
    list->head = victim->next;
    list->size--;
    if (list->head == NULL) {
        list->tail = NULL;
    }

    free(victim);
    return true;
}

bool erase_after(List *list, Node *predecessor, int *result) {
    /* Precondition: predecessor thuộc list và còn hiệu lực. */
    if (list == NULL || result == NULL ||
        predecessor == NULL || predecessor->next == NULL) {
        return false;
    }

    Node *victim = predecessor->next;
    *result = victim->value;
    predecessor->next = victim->next;
    if (list->tail == victim) {
        list->tail = predecessor;
    }
    list->size--;

    free(victim);
    return true;
}
```

**Lưu ý:** hàm `erase_after` không tự kiểm tra predecessor có thuộc list không; để làm vậy có thể phải duyệt O(n) hoặc dùng cơ chế định danh/ownership riêng. Hai hàm chỉ phù hợp nếu nút và cấu trúc ở trạng thái hợp lệ theo tiền điều kiện. Không được gọi `free` hai lần trên cùng vùng nhớ, truy cập `victim` sau khi giải phóng, hoặc dùng con trỏ đã giữ tới nút vừa xóa.

Với payload sở hữu vùng nhớ riêng (chuỗi cấp phát động, đối tượng có destructor, khóa liên kết tài nguyên), trước khi giải phóng nút cần thực hiện chính sách giải phóng/chuyển quyền sở hữu payload phù hợp. Chi phí của destructor hoặc xử lý nghiệp vụ phức tạp **không nhất thiết O(1)**, dù việc sửa con trỏ vẫn O(1).

## 8. Bảng độ phức tạp và tiền điều kiện

Gọi n là số nút trong danh sách; giả định thao tác trên con trỏ và giải phóng một nút có chi phí hằng số, không tính việc duyệt hoặc hủy payload phức tạp nếu không nêu khác.

| Thao tác trên danh sách đơn | Dữ kiện cần có | Thời gian | Bộ nhớ phụ | Ghi chú |
| --- | --- | --- | --- | --- |
| Xóa nút đầu | Quyền cập nhật head | **O(1)** | O(1) | Phải cập nhật tail nếu thành rỗng; giảm size. |
| Xóa ngay sau P | P hợp lệ thuộc danh sách, `P.next` tồn tại; quyền sửa metadata | **O(1)** | O(1) | Nếu xóa tail, cập nhật tail = P. |
| Xóa nút được chỉ định chính xác | Có head và target | **O(n)** trường hợp xấu | O(1) | Phải tìm predecessor trước khi nối lại. |
| Xóa nút cuối khi chỉ có tail | Chỉ biết tail, không có predecessor | **Không đủ thông tin để xóa trực tiếp** | — | Nếu có head, tìm predecessor mất O(n). |
| “Xóa” bằng sao chép successor | Chỉ có X, `X.next` tồn tại, không cần giữ định danh/metadata | **O(1)** có điều kiện | O(1) | Gỡ successor vật lý; không áp dụng cho nút cuối hoặc payload phức tạp tùy ý. |
| Xóa nút trong danh sách đôi | Có target hợp lệ và quyền cập nhật owner | **O(1)** | O(1) | Phải bảo toàn cả liên kết prev/next. |

### Vì sao O(1) là một kết luận có điều kiện?

Nếu yêu cầu nghiệp vụ là “xóa công việc có mã T42” nhưng hệ thống chỉ lưu danh sách liên kết đơn theo thứ tự thêm, chương trình vẫn phải **tìm nút T42**, thường O(n). Chỉ sau khi đã tìm được nút đứng trước, việc gỡ liên kết mới O(1). Với bảng băm tra theo ID hoặc danh sách đôi có handle, có thể có thiết kế khác, nhưng phải tính cả bộ nhớ chỉ mục và việc đồng bộ khi chèn/xóa.

Với danh sách n nút, thao tác `find_predecessor` có thể thăm gần n nút; các thao tác `next` sau đó chỉ vài lệnh. Không được chỉ tính vài lệnh cuối để tuyên bố toàn bộ thao tác xóa theo giá trị là O(1).

## 9. Những lỗi thường gặp khi triển khai

| Lỗi | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Xóa đầu nhưng quên xử lý danh sách rỗng | Truy cập `head.next` khi head null | Kiểm tra trước khi đọc head. |
| Xóa nút duy nhất nhưng không đặt tail = null | Tail trỏ tới nút đã tách hoặc đã free | Sau khi head = null, đặt tail = null. |
| Xóa sau P khi `P.next` bằng null | Truy cập sai hoặc hủy con trỏ null | Kiểm tra sự tồn tại của nút đích. |
| Quên cập nhật tail khi xóa sau P mà mục tiêu là tail | Metadata sai, append sau đó có thể nối lạc | Nếu `victim is tail`, gán `tail = P`. |
| Giảm size trước khi bảo đảm nút hợp lệ | `size` lệch khỏi số nút thật | Chỉ giảm sau khi xác định thao tác có thể thực hiện. |
| Dùng P đã bị xóa hoặc thuộc danh sách khác | Sửa sai chuỗi và phá bất biến | Quy định và kiểm soát vòng đời/ownership của handle. |
| Dùng thủ thuật sao chép successor nhưng yêu cầu giữ định danh nút | Nút vật lý bị xóa không phải nút được chỉ định | Dùng predecessor, con trỏ tới liên kết hoặc danh sách đôi. |
| Dùng con trỏ tới victim sau `free` | Use-after-free trong C/C++ | Cấm dùng alias cũ và định nghĩa quy tắc sở hữu rõ ràng. |
| Cho rằng danh sách đơn truy cập chỉ số O(1) | Tính sai hiệu năng khi tìm vị trí xóa | Duyệt tới chỉ số mất O(n); mảng mới có truy cập chỉ số O(1) thông thường. |

### Cần chú ý khi nhiều luồng cùng sửa

Những thuật toán ở trên giả định **một luồng thao tác tại một thời điểm**. Nếu hai luồng cùng đọc/ghi `head`, `next`, `tail` hoặc `size` mà thiếu cơ chế đồng bộ, bất biến có thể bị phá vỡ dù từng hàm riêng lẻ đúng. Danh sách liên kết đồng thời hoặc lock-free là chủ đề nâng cao, phải xét riêng tính nguyên tử, thứ tự bộ nhớ và vòng đời nút; không thể chỉ thay một phép gán con trỏ bằng thao tác nguyên tử rồi coi hoàn chỉnh.

## 10. Chọn cấu trúc dữ liệu từ yêu cầu xóa

Danh sách liên kết đơn phù hợp khi thuật toán làm việc ở **đầu danh sách**, hoặc thường giữ sẵn **nút đứng trước** vị trí cần xóa:

- **Stack dùng danh sách đơn:** `push`/`pop` ở đầu thường O(1), không cần quản lý dung lượng như mảng động.
- **Queue dùng danh sách đơn có head và tail:** lấy đầu và thêm cuối đều có thể O(1); cần xử lý chính xác khi queue trở nên rỗng.
- **Duyệt và lọc tại chỗ:** khi vòng lặp đã giữ predecessor, có thể xóa `predecessor.next` mà không phải tìm lại, miễn cập nhật tail/size.
- **Danh sách kề của đồ thị:** một danh sách đơn có thể chứa các cạnh đi ra từ một đỉnh; xóa cạnh theo ID vẫn có thể phải tìm trong danh sách.

Nếu yêu cầu chủ đạo là **xóa đúng một nút được cung cấp bằng handle** ở vị trí bất kỳ, hãy cân nhắc danh sách liên kết đôi hoặc API trả về **handle của liên kết đứng trước**. Nếu cần thường xuyên **truy cập chỉ số**, mảng/mảng động có ưu thế O(1) truy cập và tính cục bộ bộ nhớ tốt hơn; đổi lại xóa giữa mảng thường dịch O(n) phần tử.

### Ví dụ: lọc các nút có giá trị chẵn

Giả sử cần xóa các nút có giá trị chẵn khỏi danh sách đơn `1 → 2 → 3 → 4 → 5`. Cách xử lý có thể là:

1. Xóa các nút đầu liên tiếp nếu chúng không thỏa điều kiện giữ lại.
2. Giữ một nút `predecessor` đang còn trong danh sách.
3. Nếu `predecessor.next` cần xóa, thực hiện `delete_after(predecessor)` và **giữ nguyên predecessor** để xét nút mới vừa nối vào.
4. Nếu nút sau cần giữ, tiến `predecessor` sang nút sau.

```python
def remove_even(items):
    while items.head is not None and items.head.value % 2 == 0:
        items.delete_front()

    predecessor = items.head
    while predecessor is not None and predecessor.next is not None:
        if predecessor.next.value % 2 == 0:
            items.delete_after(predecessor)
        else:
            predecessor = predecessor.next


values = SinglyLinkedList()
for x in [1, 2, 3, 4, 5]:
    values.append(x)
remove_even(values)
print(list(values.values()))  # [1, 3, 5]
print(values.size)            # 3
```

Toàn bộ phép lọc duyệt mỗi nút một số lần hữu hạn, nên **O(n) thời gian**, **O(1) bộ nhớ phụ** (không tính xử lý payload), mặc dù mỗi lần xóa sau một nút đã có chỉ O(1). Đây là ví dụ cho việc phân biệt **chi phí một phép gỡ liên kết** với **chi phí tổng thể của thuật toán**.

## 11. Bài tập tự kiểm tra

**Bài 1 — Xóa đầu một danh sách đơn.** Danh sách `A → B → C` có head=A, tail=C, size=3. Sau `delete_front()`, các biến và kết quả phải là gì?

*Đáp án:* Trả A; head=B, tail=C, size=2; chuỗi còn lại B → C.

**Bài 2 — Xóa nút duy nhất.** Danh sách chỉ có A với head=tail=A và size=1. Sau khi xóa đầu, có được giữ tail=A không?

*Đáp án:* Không. Phải đặt head=tail=null, size=0.

**Bài 3 — Xóa sau một nút.** Với `A → B → C → D`, tail=D, `P=B`. `delete_after(P)` xóa nút nào, chi phí bao nhiêu khi P đã biết?

*Đáp án:* Xóa C, nối B → D, tail vẫn là D; O(1) thời gian sửa liên kết và metadata.

**Bài 4 — Xóa sau P khi nút đó là tail.** Với `A → B → C`, P=B và tail=C. Cần cập nhật gì sau xóa?

*Đáp án:* B.next=null, tail=B, size giảm một; head vẫn là A.

**Bài 5 — Chỉ có con trỏ X tới nút cuối.** Vì sao không thể xóa chính X trong O(1) khỏi danh sách liên kết đơn nếu không có head, predecessor hay liên kết trỏ đến X?

*Đáp án:* Cần sửa trường next của nút đứng trước X, nhưng X không cung cấp liên kết ngược và cũng không có successor để sao chép.

**Bài 6 — Nhận diện thủ thuật gây sai.** Cho X=B trong `A → B → C → D`, có tham chiếu ngoài tới cả B và C. Sau khi sao chép C vào B rồi bỏ nút C vật lý, có thực sự xóa đối tượng B không?

*Đáp án:* Không. Nút B cũ vẫn ở trong danh sách nhưng mang dữ liệu của C; nút C cũ bị tách. Các tham chiếu ngoài có thể quan sát kết quả trái kỳ vọng.

**Bài 7 — So sánh chi phí.** Tại sao `delete_after(P)` là O(1) nhưng “xóa nút có giá trị 42” trên danh sách đơn chưa có chỉ mục thường O(n)?

*Đáp án:* Phép xóa sau P nhận sẵn liên kết phải thay. Tìm nút đứng trước nút chứa 42 cần duyệt tới vị trí thích hợp, trường hợp xấu O(n).

**Bài 8 — Lựa chọn cấu trúc.** Hệ thống thường xuyên cần xóa một nút bất kỳ đã có handle chính xác và phải bảo toàn định danh các nút còn lại. Nên dùng danh sách đơn với thủ thuật sao chép successor hay danh sách đôi?

*Gợi ý đáp án:* Danh sách đôi thường phù hợp hơn vì có `prev` để gỡ đúng đối tượng nút trong O(1), khi có quyền cập nhật head/tail/size; cần chấp nhận thêm bộ nhớ cho liên kết ngược.

---

**Ghi nhớ:** Xóa đầu của danh sách liên kết đơn là **O(1)** khi cập nhật được `head`; xóa nút ngay sau P cũng **O(1)** khi P là nút hợp lệ đã biết và cập nhật được `tail/size`. Chỉ có **con trỏ tới nút cần xóa** thì không thể gỡ đúng mọi nút trong O(1), đặc biệt là **nút cuối**. Thủ thuật sao chép dữ liệu của nút kế tiếp chỉ là giải pháp có điều kiện và có thể phá vỡ định danh, quyền sở hữu hoặc metadata. Hãy xét **dữ kiện đầu vào**, **bất biến** và **vòng đời tham chiếu** trước khi kết luận chi phí thao tác.
