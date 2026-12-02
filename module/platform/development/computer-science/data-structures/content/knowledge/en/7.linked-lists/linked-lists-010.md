# Đảo danh sách và cập nhật liên kết an toàn

Đảo một **danh sách liên kết** (*linked list*) có vẻ đơn giản: đổi thứ tự các phần tử từ **A → B → C** thành **C → B → A**. Nhưng khác với mảng có thể hoán đổi các ô theo chỉ mục, danh sách liên kết biểu diễn thứ tự bằng **tham chiếu giữa các nút**. Nếu đổi một liên kết trước khi lưu được phần còn lại, ta có thể làm mất đường đi tới nhiều nút, tạo vòng lặp không mong muốn hoặc để **head/tail** trỏ sai.

Bài này thuộc chương **Danh sách liên kết** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Trọng tâm là đảo danh sách liên kết đơn và đôi, hiểu **bất biến của các nút và liên kết**, cách cập nhật con trỏ an toàn, trường hợp biên, vòng đời đối tượng và độ phức tạp thời gian/bộ nhớ. Những nguyên tắc bảo toàn quan hệ khi sửa cấu trúc còn giúp đọc các thuật toán liên quan đến stack, queue, bảng băm, cây, heap và đồ thị.

## 1. Cần đảo cái gì: giá trị hay liên kết?

Xét danh sách liên kết đơn:

~~~text
head
 │
 ▼
[A | next] ──► [B | next] ──► [C | null]
~~~

Mỗi nút chứa dữ liệu (**value**) và một tham chiếu **next** tới nút kế tiếp, hoặc **null** nếu là nút cuối. Thứ tự của danh sách được xác định bởi đường đi từ **head** qua các **next**.

Có hai ý tưởng khác nhau:

1. **Đảo giá trị:** giữ nguyên các liên kết, nhưng tráo dữ liệu giữa các nút. Cách này có thể phá yêu cầu giữ nguyên danh tính dữ liệu ở từng nút, và thường cần truy cập tới những nút tương ứng.
2. **Đảo liên kết:** giữ nguyên từng đối tượng nút và giá trị bên trong, đổi hướng **next** để các nút xuất hiện theo thứ tự ngược lại khi duyệt từ **head**.

Bài này chủ yếu xét **đảo liên kết tại chỗ** (*in-place pointer reversal*).

~~~text
Trước:
head ──► A ──► B ──► C ──► null

Sau:
head ──► C ──► B ──► A ──► null

Các nút A, B, C vẫn là những đối tượng cũ.
Giá trị chứa trong từng nút không cần thay đổi.
~~~

Khi API cung cấp tham chiếu đến một nút cụ thể, sau phép đảo, tham chiếu đó **vẫn chỉ đúng đối tượng nút ấy**, nhưng vị trí logic và nút kế tiếp của nó đã thay đổi. Ví dụ nút A trước là đầu và sau trở thành cuối.

## 2. Đặc tả và bất biến của danh sách liên kết đơn

Giả sử danh sách **không vòng**, các nút được nối bằng **next**, và không có nút canh gác trong chuỗi dữ liệu:

- Nếu rỗng: **head = null**; nếu có tail thì **tail = null** và **size = 0**.
- Nếu có *n* phần tử: từ **head** đi theo **next** sẽ thăm đúng **n nút phân biệt** rồi đến **null**.
- Mỗi nút dữ liệu thuộc danh sách có **một vị trí duy nhất** trong chuỗi; không có chu trình.
- Nút cuối có **next = null**; nếu cấu trúc lưu **tail**, **tail** phải chỉ vào nút cuối.
- Nếu lưu **size**, đảo danh sách không làm thay đổi **size**.

Yêu cầu đầu ra của thao tác **reverse(head)**:

1. Danh sách kết quả chứa **đúng những nút ban đầu**, không thêm và không mất nút.
2. Thứ tự duyệt từ head mới là **thứ tự cũ đảo ngược**.
3. Mọi nút có thể truy cập từ head mới, nút cuối nối tới null, không có vòng lặp không mong muốn.
4. Các trường hợp **0 nút**, **1 nút** và nhiều nút đều hợp lệ.

**Giới hạn của đặc tả:** thuật toán đảo danh sách không vòng không thể đem áp dụng nguyên xi cho danh sách vòng. Với danh sách có chu trình, vòng lặp chờ **current = null** có thể không kết thúc. Phải biết kiểu danh sách và bất biến trước khi thao tác.

## 3. Lỗi quan trọng nhất: ghi đè next trước khi lưu đường đi

Giả sử hiện tại ta đang đứng ở nút B trong chuỗi **A → B → C → D** và muốn đổi **B.next** để trỏ ngược về A.

~~~text
Trước khi sửa:
... ──► A ──► B ──► C ──► D ──► null
                   │
                current

Sửa sai trước khi lưu nút kế tiếp:
    B.next = A
    current = B.next

Kết quả:
    A ◄── B       C ──► D ──► null
    Không còn đường đi từ B đến C qua next.
~~~

Nếu biến **current** là đường truy cập duy nhất tới C, việc ghi đè **B.next** khiến thuật toán không còn biết phải xử lý nút C ở đâu. Chỉ đơn thuần gán **current = current.next** sau bước đảo sẽ đưa thuật toán **quay ngược lại**, thay vì tới nút chưa xử lý.

Để không mất đường đi, hãy thực hiện theo đúng thứ tự:

~~~text
1. following = current.next   # Giữ đường đến phần chưa xử lý.
2. current.next = previous    # Đảo liên kết của nút hiện tại.
3. previous = current         # Mở rộng phần đã đảo.
4. current = following        # Tiến vào phần chưa xử lý.
~~~

**Nguyên tắc tổng quát:** trước khi thay một tham chiếu đang là **đường duy nhất** đến một phần cấu trúc, phải **lưu được tham chiếu cần thiết** trong biến tạm hoặc bảo đảm đã có đường thay thế hợp lệ.

## 4. Thuật toán lặp với ba con trỏ

Ta dùng ba biến:

- **previous**: nút đầu của đoạn **đã đảo**, ban đầu là null.
- **current**: nút đầu tiên của đoạn **chưa đảo**, ban đầu là head cũ.
- **following**: tham chiếu tạm lưu **current.next** trước khi sửa nó.

~~~text
Ban đầu:

previous = null     current
                       │
                       ▼
                    A ──► B ──► C ──► null

Sau xử lý A:
        A ──► null       B ──► C ──► null
        ▲                ▲
     previous         current

Sau xử lý B:
        B ──► A ──► null       C ──► null
        ▲                     ▲
     previous              current

Sau xử lý C:
        C ──► B ──► A ──► null
        ▲
     previous                current = null

head mới = previous = C
~~~

Mã giả đầy đủ:

~~~text
reverse(head):
    previous = null
    current = head

    while current != null:
        following = current.next
        current.next = previous
        previous = current
        current = following

    return previous
~~~

Không cần biết trước chiều dài danh sách. Mỗi lượt xử lý đúng một nút; vòng lặp dừng sau khi đi qua nút cuối.

### Ví dụ Python có thể chạy

~~~python
class Node:
    def __init__(self, value, next_node=None):
        self.value = value
        self.next = next_node


def reverse(head):
    previous = None
    current = head

    while current is not None:
        following = current.next  # Bắt buộc lưu trước khi sửa.
        current.next = previous
        previous = current
        current = following

    return previous


def to_list(head):
    values = []
    current = head
    while current is not None:
        values.append(current.value)
        current = current.next
    return values


a = Node("A")
b = Node("B")
c = Node("C")
a.next = b
b.next = c

head = reverse(a)
assert head is c
assert c.next is b
assert b.next is a
assert a.next is None
assert to_list(head) == ["C", "B", "A"]
assert reverse(None) is None
~~~

Lưu ý **head = reverse(head)**: nếu danh sách được đại diện bằng một biến head, người gọi phải dùng **head mới** mà hàm trả về. Giữ biến head cũ rồi tiếp tục duyệt từ A sẽ chỉ thấy A vì sau đảo **A.next = null**.

## 5. Bất biến vòng lặp và chứng minh thuật toán đúng

Thay vì chỉ thuộc lòng bốn phép gán, hãy hiểu vì sao chúng đúng bằng **bất biến vòng lặp**:

> Trước mỗi lượt lặp, các nút ban đầu đã đi qua nằm trong chuỗi bắt đầu tại **previous** theo **thứ tự đảo ngược**, kết thúc bằng null. Các nút chưa đi qua bắt đầu tại **current**, giữ nguyên thứ tự ban đầu. Hai đoạn không có nút chung và hợp lại thành đúng tập nút đầu vào.

### Khởi tạo

Trước lượt đầu:

- **previous = null**, nên đoạn đã xử lý rỗng.
- **current = head cũ**, nên toàn bộ danh sách còn ở đoạn chưa xử lý.
- Không có nút nào bị mất hoặc bị xử lý hai lần.

Vì thế, bất biến đúng ban đầu.

### Duy trì

Giả sử bất biến đúng đầu lượt và **current** trỏ đến nút X:

1. **following = current.next** giữ tham chiếu tới phần chưa xử lý sau X.
2. **current.next = previous** đặt X trước đoạn đã đảo, tạo đoạn đảo mới có thêm đúng một nút X.
3. **previous = current** chuyển đầu đoạn đã đảo tới X.
4. **current = following** chuyển đầu phần chưa xử lý tới nút kế tiếp ban đầu.

Sau lượt này, **đoạn đã đảo thêm X**, còn đoạn chưa xử lý mất X; không nút nào biến mất và không thêm vòng vì đoạn cũ đã đảo kết thúc tại null. Bất biến được giữ.

### Kết thúc

Danh sách đầu vào không vòng, hữu hạn *n* nút, và mỗi lượt giảm số nút chưa xử lý đi 1. Sau *n* lượt **current = null**. Theo bất biến, **previous** dẫn đến toàn bộ các nút theo thứ tự đảo ngược, kết thúc tại null. Trả về previous là đúng.

Lập luận này vừa chứng minh **tính đúng đắn**, vừa giải thích **điều kiện kết thúc**. Nếu đầu vào có chu trình, giả định “đoạn chưa xử lý hữu hạn kết thúc tại null” không còn đúng và cần quy tắc khác.

## 6. Theo dõi từng bước bằng bảng trạng thái

Với đầu vào **A → B → C**, ký hiệu **đoạn đảo | đoạn chưa xử lý**:

| Thời điểm | previous (đầu đoạn đảo) | current (đầu đoạn chưa xử lý) | Hai đoạn sau mỗi lượt |
| --- | --- | --- | --- |
| Ban đầu | null | A | **null** \| **A → B → C → null** |
| Sau lượt 1 | A | B | **A → null** \| **B → C → null** |
| Sau lượt 2 | B | C | **B → A → null** \| **C → null** |
| Sau lượt 3 | C | null | **C → B → A → null** \| **null** |

Ba lưu ý khi mô phỏng:

- **following** chỉ tồn tại để giữ đường đi trong một lượt; nó không phải trường bắt buộc của nút.
- Sau khi xử lý nút đầu tiên, **head cũ** đã có **next = null**, nên sẽ trở thành nút cuối.
- Ta không tạo thêm nút dữ liệu; mỗi bước chỉ thay một liên kết **next** và cập nhật các biến cục bộ.

## 7. Trường hợp rỗng, một nút, hai nút và giá trị trùng

| Đầu vào | Đầu ra kỳ vọng | Vì sao thuật toán xử lý được? |
| --- | --- | --- |
| **null** | **null** | Không vào vòng lặp; previous vẫn null. |
| **A → null** | **A → null** | Một lượt đặt A.next = null rồi trả A. |
| **A → B → null** | **B → A → null** | Hai lượt, không cần nhánh riêng cho nút đầu/cuối. |
| **A → A → B → null** | **B → A → A → null** | Đảo **nút/liên kết**, không phụ thuộc tính duy nhất của giá trị. |
| **None → X → null** | **X → None → null** | Giá trị None hợp lệ nếu kiểu Node cho phép; kết thúc dựa trên **tham chiếu current is None**, không dựa vào value. |

Không được kiểm tra **current.value is None** để quyết định đã tới cuối danh sách, vì một **nút dữ liệu đang tồn tại** hoàn toàn có thể mang giá trị None. Điều kiện đúng là kiểm tra **tham chiếu nút**.

## 8. Cập nhật head, tail và size trong lớp quản lý danh sách

Nếu cấu trúc quản lý cả **head** và **tail**, đảo liên kết xong còn phải cập nhật hai trường này. Nút đầu cũ thành nút cuối mới, nút cuối cũ thành nút đầu mới.

~~~text
Trước: head=A, tail=C
       A ──► B ──► C ──► null

Sau:   head=C, tail=A
       C ──► B ──► A ──► null
~~~

Mã mẫu:

~~~python
class LinkedList:
    def __init__(self):
        self.head = None
        self.tail = None
        self.size = 0

    def append(self, value):
        node = Node(value)
        if self.tail is None:
            self.head = self.tail = node
        else:
            self.tail.next = node
            self.tail = node
        self.size += 1

    def reverse(self):
        old_head = self.head
        self.head = reverse(self.head)
        self.tail = old_head
        # size không thay đổi.


items = LinkedList()
items.reverse()
assert items.head is None and items.tail is None and items.size == 0

for value in [1, 2, 3]:
    items.append(value)
old_first = items.head
old_last = items.tail

items.reverse()
assert to_list(items.head) == [3, 2, 1]
assert items.head is old_last
assert items.tail is old_first
assert items.tail.next is None
assert items.size == 3
~~~

**Bất biến cần duy trì:** khi **size = 0**, cả head và tail đều null; khi **size > 0**, tail phải là nút cuối có **next = null**, và số nút đi từ head phải bằng size.

Nếu chỉ cập nhật head mà quên tail, thao tác **append** sau đó có thể nối vào nút sai. Với ví dụ A → B → C, sau đảo mà tail vẫn trỏ C, một lần append sẽ nối phần tử mới sau C (đang là đầu), có thể làm đứt chuỗi hiện tại từ head hoặc làm sai thứ tự. Lỗi thường chỉ lộ ra ở **thao tác tiếp theo**, nên cần kiểm thử chuỗi thao tác.

## 9. Độ phức tạp của phương pháp lặp

Với **n** nút:

- **Thời gian:** O(n), vì mỗi nút được thăm đúng một lượt và mỗi lượt thực hiện số thao tác tham chiếu hằng số.
- **Bộ nhớ phụ:** O(1), chỉ cần previous, current, following và vài biến cục bộ.
- **Số nút dữ liệu mới:** 0; các đối tượng nút giữ nguyên.
- **Chi phí đọc/ghi liên kết:** O(n) tổng cộng.

Đây là **đảo tại chỗ** vì không cần mảng phụ chứa n phần tử. Tuy nhiên, danh sách liên kết vẫn thường tốn thêm bộ nhớ tham chiếu **next** trên mỗi nút so với mảng liên tiếp, và việc duyệt tuần tự có thể kém tính cục bộ cache hơn mảng. Độ phức tạp Big-O không tự phản ánh chi phí cấp phát nút và cache.

**Không thể đảo một danh sách liên kết đơn bất kỳ trong O(1) thời gian** nếu cần thay chiều *n - 1* quan hệ nối; ít nhất phải đi qua các nút để sửa liên kết. Điều O(1) ở đây là **bộ nhớ phụ**, không phải tổng thời gian.

## 10. Đảo bằng đệ quy: ngắn nhưng dùng ngăn xếp lời gọi

Một cách khác là đảo phần đuôi trước rồi nối nút đầu cũ vào sau nút kế tiếp:

~~~python
def reverse_recursive(head):
    if head is None or head.next is None:
        return head

    next_node = head.next
    new_head = reverse_recursive(next_node)
    next_node.next = head
    head.next = None
    return new_head


head = Node(1, Node(2, Node(3)))
assert to_list(reverse_recursive(head)) == [3, 2, 1]
~~~

Hình dung khi tháo các lời gọi:

~~~text
Gọi:  reverse(1 → 2 → 3 → null)
      reverse(2 → 3 → null)
      reverse(3 → null)          trả về nút 3

Quay về nút 2:  3.next = 2; 2.next = null
Quay về nút 1:  2.next = 1; 1.next = null

Kết quả: 3 → 2 → 1 → null
~~~

**Điểm an toàn:** biến **next_node** giữ tham chiếu đến nút kế tiếp cũ. Nếu đặt **head.next = None** quá sớm mà không giữ tham chiếu này, phần còn lại có thể mất đường truy cập.

| Tiêu chí | Lặp ba con trỏ | Đệ quy |
| --- | --- | --- |
| Thời gian | O(n) | O(n) |
| Bộ nhớ phụ | O(1) | O(n) ngăn xếp lời gọi |
| Nguy cơ vượt giới hạn stack | Không phụ thuộc độ sâu đệ quy | Có, khi danh sách dài |
| Dễ kiểm chứng từng lượt | Bất biến vòng lặp | Bất biến và hậu điều kiện đệ quy |

Trong Python, danh sách quá dài có thể dẫn tới **RecursionError**. Khi cần xử lý dữ liệu kích thước không dự đoán trước, phiên bản **lặp** thường là lựa chọn trực tiếp và tiết kiệm bộ nhớ phụ hơn.

## 11. Đảo danh sách liên kết đôi: phải đổi cả next và prev

Mỗi nút của **danh sách liên kết đôi** có hai tham chiếu:

~~~text
head                                      tail
 │                                         │
 ▼                                         ▼
null ◄── A ⇄ B ⇄ C ──► null

Sau đảo:
null ◄── C ⇄ B ⇄ A ──► null
         ▲         ▲
        head      tail
~~~

Để đảo, tại **mỗi nút** phải **hoán đổi next và prev**, sau đó đi sang nút kế tiếp **theo hướng ban đầu**. Sau hoán đổi, hướng ban đầu **next** nay nằm trong trường **prev**.

~~~python
class DoublyNode:
    def __init__(self, value):
        self.value = value
        self.prev = None
        self.next = None


class DoublyLinkedList:
    def __init__(self):
        self.head = None
        self.tail = None
        self.size = 0

    def append(self, value):
        node = DoublyNode(value)
        node.prev = self.tail
        if self.tail is None:
            self.head = node
        else:
            self.tail.next = node
        self.tail = node
        self.size += 1

    def reverse(self):
        current = self.head
        while current is not None:
            current.next, current.prev = current.prev, current.next
            current = current.prev  # prev mới chính là next cũ.
        self.head, self.tail = self.tail, self.head

    def forward_values(self):
        result = []
        current = self.head
        while current is not None:
            result.append(current.value)
            current = current.next
        return result


items = DoublyLinkedList()
for value in ["A", "B", "C"]:
    items.append(value)

items.reverse()
assert items.forward_values() == ["C", "B", "A"]
assert items.head.prev is None
assert items.tail.next is None
assert items.head.next.prev is items.head
assert items.size == 3
~~~

Sau mỗi thao tác, danh sách đôi phải duy trì:

\[
x.next=y \Rightarrow y.prev=x,\qquad
x.prev=y \Rightarrow y.next=x
\]

cho những cặp nút kề trong danh sách, đồng thời **head.prev = null** và **tail.next = null** nếu không dùng sentinel vòng. Thao tác đảo vẫn tốn **O(n) thời gian, O(1) bộ nhớ phụ**.

**Tránh lỗi:** không chỉ đảo trường next mà quên prev; không đổi head/tail khi hoàn tất; không đi tiếp bằng **current.next** sau khi đã hoán đổi hai liên kết.

## 12. Danh sách có nút canh gác và danh sách vòng

Một số danh sách dùng **nút canh gác** (*sentinel/dummy node*) để giảm nhánh xử lý đầu/cuối. Đặc tả đảo phải tính rõ nút giả có thuộc đoạn dữ liệu cần đảo hay không.

### Danh sách đơn có dummy head và null cuối

Nếu **dummy.next** trỏ đến phần tử đầu tiên, ta **không đảo chính dummy như nút dữ liệu**:

~~~text
dummy ──► A ──► B ──► C ──► null

dummy ──► C ──► B ──► A ──► null
~~~

Mã cập nhật chỉ cần:

~~~python
dummy.next = reverse(dummy.next)
~~~

Nếu cấu trúc còn lưu tail, phải cập nhật tail như trong mục 8. Nếu danh sách rỗng (**dummy.next is None**), gọi reverse trên None vẫn an toàn.

### Danh sách đơn vòng có sentinel

Với một sentinel **S** và các nút dữ liệu tạo vòng **S → A → B → C → S**, điều kiện kết thúc là **current is S**, không phải **current is None**. Có thể đảo các nút dữ liệu mà giữ chính sentinel làm mốc:

~~~python
def reverse_circular_with_sentinel(sentinel):
    previous = sentinel
    current = sentinel.next

    while current is not sentinel:
        following = current.next
        current.next = previous
        previous = current
        current = following

    sentinel.next = previous
~~~

Giả sử đầu vào có **một sentinel hợp lệ** và một vòng đơn đi qua đúng các nút dữ liệu rồi quay lại sentinel:

~~~text
Trước: S ──► A ──► B ──► C ──► S
Sau:   S ──► C ──► B ──► A ──► S
~~~

Nếu rỗng (**S.next is S**), vòng lặp không chạy và **S.next** vẫn là S. Phép đảo này tốn O(n) thời gian, O(1) bộ nhớ phụ. Nếu còn lưu tail hoặc size, chúng phải được duy trì tương ứng. **Đừng dùng phương pháp này cho vòng không có sentinel hoặc cho danh sách có chu trình do lỗi**; cần xác định ranh giới và đầu vào riêng.

### Danh sách đôi vòng có sentinel

Một sentinel đôi có thể giữ cả **S.next** và **S.prev**, trỏ về S khi rỗng. Đảo chiều vòng yêu cầu đổi **next/prev của tất cả nút liên quan, kể cả sentinel**, rồi tiếp tục duyệt theo hướng cũ. Nếu quên đổi liên kết sentinel, các bất biến **x.next.prev is x** và **x.prev.next is x** sẽ hỏng.

## 13. Đảo một đoạn: xử lý an toàn ranh giới trước và sau

Nhiều bài toán chỉ yêu cầu đảo các vị trí từ **left** đến **right**, đánh số từ 1 và bao gồm cả hai đầu. Ví dụ:

~~~text
Ban đầu: 1 ──► 2 ──► 3 ──► 4 ──► 5 ──► null
Đảo [2,4]:
Kết quả: 1 ──► 4 ──► 3 ──► 2 ──► 5 ──► null
~~~

Đây không phải đảo cả danh sách. Phải bảo toàn liên kết từ **phần trước đoạn** vào đầu đoạn mới, và từ **đuôi đoạn mới** đến **phần sau đoạn**.

Một kỹ thuật là dùng nút **dummy** đứng trước head và liên tục **rút nút ngay sau đuôi đoạn** lên đầu đoạn:

~~~python
def reverse_between(head, left, right):
    """Đảo vị trí [left, right] (1-based, inclusive).

    Ném ValueError khi khoảng không hợp lệ;
    IndexError nếu right lớn hơn chiều dài danh sách.
    Giả định danh sách đầu vào không có chu trình.
    """
    if left < 1 or right < left:
        raise ValueError("Khoảng đảo không hợp lệ")

    # Kiểm tra đủ nút trước để tránh sửa dở rồi mới báo lỗi.
    probe = head
    for _ in range(right):
        if probe is None:
            raise IndexError("right vượt chiều dài")
        probe = probe.next

    if left == right:
        return head

    dummy = Node(None, head)
    before = dummy
    for _ in range(left - 1):
        before = before.next

    tail_of_segment = before.next
    for _ in range(right - left):
        moved = tail_of_segment.next
        tail_of_segment.next = moved.next
        moved.next = before.next
        before.next = moved

    return dummy.next


head = Node(1, Node(2, Node(3, Node(4, Node(5)))))
head = reverse_between(head, 2, 4)
assert to_list(head) == [1, 4, 3, 2, 5]
~~~

**Vì sao cần biến before?** Nó giữ nút đứng trước đoạn cần đảo. Khi **left = 1**, nút dummy đóng vai trò before, nên vẫn dùng được cùng logic mà không phải viết nhánh riêng cho trường hợp đổi head.

**Vì sao cần giữ tail_of_segment?** Nó chính là nút đầu cũ của đoạn, dần trở thành **đuôi của đoạn đã đảo**. Sau mỗi lượt, phần tử đứng ngay sau đuôi được đưa lên trước, còn đuôi tiếp tục nối tới các phần tử còn lại.

**An toàn khi tham số sai:** vòng **probe** chạy trước khi sửa liên kết nên nếu **right** vượt chiều dài, phương thức báo lỗi mà không làm thay đổi danh sách. Với tham số hợp lệ, tổng thời gian O(n) trường hợp xấu, bộ nhớ phụ O(1), ngoài **một nút dummy tạm**. Khi trả kết quả, không đưa dummy vào chuỗi dữ liệu.

Nếu lớp có **tail**, việc đảo một đoạn kết thúc ở phần tử cuối có thể đổi tail; cần cập nhật theo danh sách sau thao tác. Không được giữ tail cũ chỉ vì head không đổi.

## 14. Khi đầu vào có vòng, dùng phát hiện chu trình trước khi đảo

Một danh sách được thiết kế **không vòng** nhưng vô tình nối ngược **C.next → B** sẽ không có null kết thúc:

~~~text
A ──► B ──► C
       ▲     │
       └─────┘
~~~

Thuật toán lặp thông thường có thể rơi vào vòng vô hạn hoặc sửa các liên kết theo cách không còn đáp ứng đặc tả. Có thể dùng thuật toán **hai con trỏ nhanh/chậm** (*Floyd’s cycle detection*) để kiểm tra:

~~~python
def has_cycle(head):
    slow = head
    fast = head

    while fast is not None and fast.next is not None:
        slow = slow.next
        fast = fast.next.next
        if slow is fast:
            return True
    return False


def reverse_checked(head):
    if has_cycle(head):
        raise ValueError("Danh sách có chu trình")
    return reverse(head)
~~~

Phát hiện chu trình tốn **O(n) thời gian** và **O(1) bộ nhớ phụ** với danh sách hữu hạn không vòng, hoặc với phần tiền tố + chu trình khi có vòng. Với đầu vào từ nguồn không tin cậy, việc kiểm tra trước có thể giúp tránh treo hoặc phá cấu trúc. Nếu bất biến “không vòng” đã được bảo đảm bởi lớp và toàn bộ các thao tác của nó, kiểm tra mọi lần đảo có thể không cần thiết.

**Cần phân biệt:** danh sách **vòng có chủ đích** với sentinel là một kiểu dữ liệu khác, trong đó vòng là bất biến bình thường. Hàm **has_cycle** sẽ thấy chu trình ở loại này; đừng xem kết quả ấy là lỗi nếu API đã định nghĩa danh sách vòng.

## 15. Chia sẻ nút, vòng đời đối tượng và thao tác đồng thời

Đảo liên kết **thay đổi trực tiếp các đối tượng nút**. Khi một phần mềm khác cũng nắm tham chiếu đến các nút ấy, hậu quả cần được hiểu rõ.

### Aliasing: nhiều tên cùng trỏ đến một nút

~~~python
first = Node("A", Node("B", Node("C")))
saved_second = first.next
new_head = reverse(first)

assert saved_second.value == "B"
assert saved_second.next is first   # B nay trỏ về A.
assert new_head.value == "C"
~~~

Người gọi giữ **saved_second** không được bảo đảm nó vẫn là nút thứ hai tính từ một head cố định nếu danh sách đã thay đổi. Nếu có **hai danh sách chia sẻ cùng nút**, đảo một bên tại chỗ cũng có thể làm hỏng đường đi của bên còn lại. Vì vậy các kiểu collection mutable thường phải có chính sách **sở hữu và chia sẻ nút** rõ ràng.

Trong ngôn ngữ quản lý bộ nhớ thủ công, sau khi đổi liên kết cần chú ý ai chịu trách nhiệm hủy và có còn tham chiếu treo hay không. Trong ngôn ngữ có GC, việc không còn nối nút vào danh sách không tự bảo đảm nó bị giải phóng ngay; một biến, cache hoặc iterator khác có thể vẫn giữ tham chiếu.

### Không đảo tại chỗ trên danh sách đang bị sửa đồng thời nếu chưa đồng bộ

Trong khi đảo, có những thời điểm hai đoạn đang được nối theo hướng khác nhau; một luồng duyệt hoặc ghi khác có thể thấy **trạng thái trung gian** và cho kết quả sai. Với cấu trúc dùng chung giữa nhiều luồng, cần thiết kế **đồng bộ hóa**, phiên bản hóa hoặc mô hình dữ liệu bất biến phù hợp. Thuật toán ba con trỏ tự nó không cung cấp an toàn đồng thời.

### Nếu danh sách là bất biến

Một danh sách **persistent/immutable** không cho phép sửa **next** của nút cũ. Muốn tạo thứ tự đảo mà giữ nguyên cấu trúc đầu vào, có thể tạo **nút mới** cho kết quả:

~~~python
def reversed_copy(head):
    result = None
    current = head
    while current is not None:
        result = Node(current.value, result)
        current = current.next
    return result


original = Node(1, Node(2, Node(3)))
copied = reversed_copy(original)
assert to_list(original) == [1, 2, 3]
assert to_list(copied) == [3, 2, 1]
assert copied is not original
~~~

Phương pháp này tốn **O(n) thời gian, O(n) bộ nhớ cho nút mới**. Các **giá trị bên trong nút** vẫn có thể là tham chiếu đến cùng đối tượng mutable; muốn độc lập hoàn toàn ở cấp dữ liệu con phải xét thêm sao chép sâu hoặc kiểu dữ liệu bất biến.

## 16. Kiểm thử tính đúng đắn bằng thuộc tính

Đảo danh sách rất thích hợp cho **kiểm thử thuộc tính** (*property-based thinking*): thay vì chỉ so sánh một kết quả, đặt ra các điều luôn đúng.

### Những thuộc tính cần xác minh

1. **Đúng thứ tự:** giá trị khi duyệt sau đảo bằng dãy giá trị ban đầu theo thứ tự ngược.
2. **Giữ tập nút:** mỗi nút ban đầu có mặt chính xác một lần, không phát sinh nút dữ liệu mới trong thuật toán đảo tại chỗ.
3. **Không vòng:** danh sách được đảo vẫn kết thúc ở null nếu đầu vào thuộc kiểu danh sách không vòng.
4. **Đảo hai lần khôi phục:** reverse(reverse(head)) trở về cùng các nút theo thứ tự ban đầu.
5. **Metadata đúng:** size không đổi; head, tail và các liên kết prev/next (nếu có) phản ánh trạng thái mới.
6. **Trường hợp biên:** danh sách rỗng, một nút, hai nút, giá trị None, giá trị trùng và danh sách dài.

Đoạn kiểm thử ví dụ dùng đúng các hàm ở các mục trước:

~~~python
def collect_nodes(head):
    nodes = []
    seen = set()
    current = head
    while current is not None:
        ident = id(current)
        assert ident not in seen, "Phát hiện vòng"
        seen.add(ident)
        nodes.append(current)
        current = current.next
    return nodes


def make_list(values):
    head = None
    for value in reversed(values):
        head = Node(value, head)
    return head


for values in [[], [1], [1, 2], [1, 1, None, 3], list(range(100))]:
    head = make_list(values)
    before = collect_nodes(head)
    reversed_head = reverse(head)
    after = collect_nodes(reversed_head)

    assert [node.value for node in after] == list(reversed(values))
    assert after == before[::-1]  # So sánh định danh nút theo thứ tự.
    assert len(after) == len(before)

    restored = reverse(reversed_head)
    assert collect_nodes(restored) == before
~~~

**Lưu ý về độ phức tạp của kiểm thử:** hàm **collect_nodes** dùng một set định danh và tốn O(n) bộ nhớ để phát hiện vòng trong bộ kiểm thử. Điều đó không làm thay đổi kết luận rằng bản thân hàm **reverse** lặp chỉ dùng O(1) bộ nhớ phụ.

### Kiểm thử chuỗi thao tác

Ngoài **reverse**, nên kiểm tra những chuỗi sau trên chính lớp danh sách:

~~~text
empty -> reverse -> append(A) -> reverse -> pop

append(A) -> append(B) -> append(C)
-> reverse -> append(D) -> reverse -> pop

append(A) -> append(B) -> append(C)
-> reverse_between(1, 2) -> reverse_between(2, 3)

đối với danh sách đôi:
append(A) -> append(B) -> reverse
-> duyệt từ head và duyệt ngược từ tail
~~~

Những chuỗi này dễ phát hiện lỗi **tail không được cập nhật**, liên kết **prev/next** không đối xứng hoặc phần tử đầu/cuối bị nối sai dù thao tác reverse đơn lẻ có vẻ đúng.

## 17. Những lỗi thường gặp và cách tránh

| Lỗi | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Không truy cập được các nút phía sau | Gán **current.next = previous** trước khi lưu next cũ | Lưu **following = current.next** trước khi sửa. |
| Danh sách chỉ còn một nút khi duyệt bằng head cũ | Người gọi quên cập nhật biến head | Gán **head = reverse(head)** hoặc cập nhật **self.head**. |
| Append sau đảo nối sai | **tail** vẫn chỉ vào nút cuối cũ, nay là đầu mới | Gán **tail = old_head** sau đảo. |
| Vòng lặp vô hạn | Áp dụng thuật toán danh sách không vòng lên chu trình | Kiểm tra đặc tả, phát hiện vòng hoặc dùng thuật toán danh sách vòng tương ứng. |
| Danh sách đôi bị lỗi prev/next | Chỉ sửa **next**, quên **prev** | Hoán đổi cả hai và kiểm tra bất biến hai chiều. |
| Đảo đoạn làm mất phần đầu/cuối | Không giữ nút **before** và đường nối sau đoạn | Dùng dummy và bảo toàn hai ranh giới của đoạn. |
| Trả về đúng giá trị nhưng sai nút | Tráo dữ liệu thay vì đảo liên kết | Xác minh **định danh nút**, không chỉ dãy value. |
| Stack overflow ở danh sách dài | Dùng đệ quy tuyến tính | Ưu tiên thuật toán lặp O(1) bộ nhớ phụ. |
| Nút dữ liệu có value None bị coi là kết thúc | Kiểm tra value thay vì tham chiếu | Dừng khi **current is None** với danh sách null-terminated. |
| Danh sách chia sẻ nút bị hỏng | Sửa trực tiếp nút đang thuộc nhiều cấu trúc | Quy định sở hữu, copy nếu cần độc lập. |
| Nhiều luồng thấy trạng thái trung gian | Đảo mutable mà không đồng bộ | Đặt ranh giới đồng bộ hoặc dùng cấu trúc/phiên bản bất biến. |

## 18. Liên hệ với các cấu trúc dữ liệu khác

- **Mảng và mảng động:** có thể đảo các phần tử bằng hoán đổi tại chỉ mục đối xứng, thường O(n) thời gian và O(1) bộ nhớ phụ. Với linked list, không truy cập ngẫu nhiên theo chỉ mục O(1), nên đổi hướng **liên kết** thường là cách trực tiếp hơn.
- **Stack:** khi stack cài bằng danh sách liên kết, đổi liên kết sẽ thay đổi thứ tự các phần tử mà pop trả ra. Đây là thay đổi **ngữ nghĩa LIFO** đối với dữ liệu đang có; chỉ làm khi đặc tả cho phép.
- **Queue:** queue giữ cả head và tail để enqueue/dequeue hiệu quả. Đảo chuỗi nút mà không cập nhật tail/head có thể làm hỏng hàng đợi, và đảo queue thường trái với thứ tự FIFO ban đầu.
- **Bảng băm:** cách xử lý xung đột bằng danh sách liên kết có thể nối nhiều mục trong một bucket. Đảo thứ tự bucket không tự thay đổi các cặp khóa–giá trị, nhưng không được làm mất nút hoặc phá quy tắc tìm kiếm/chèn/xóa của bucket.
- **Cây:** đảo đường nối trong linked list khác với đổi **left/right** của cây. Đổi con trái/phải có thể tạo cây gương nhưng không nhất thiết giữ bất biến BST.
- **Heap:** bất biến heap dựa trên quan hệ ưu tiên giữa cha/con; đảo thứ tự nút hoặc mảng biểu diễn heap tùy tiện có thể phá bất biến.
- **Đồ thị:** đảo một cạnh có hướng là thay đổi quan hệ giữa hai đỉnh, không giống phép đảo toàn bộ thứ tự tuyến tính của linked list; đồ thị có thể có nhiều chu trình và nhiều đường đi.

Điểm chung là: **trước khi cập nhật liên kết, phải định nghĩa rõ bất biến nào cần được giữ và đối tượng nào đang sở hữu quan hệ đó**.

## 19. Quy trình thực hành khi viết thao tác đảo

1. **Xác định loại danh sách:** đơn, đôi, vòng, có sentinel hay không; có head/tail/size không; các nút có được chia sẻ không?
2. **Chốt hậu điều kiện:** đảo liên kết tại chỗ hay tạo bản sao; giá trị ở từng nút có cần giữ nguyên; head/tail mới phải là ai?
3. **Vẽ sơ đồ tối thiểu:** thử với **A → B → C**, sau đó xét rỗng và một nút.
4. **Lưu đường truy cập trước khi sửa:** với danh sách đơn, luôn lấy **following = current.next** trước khi trỏ current.next về previous.
5. **Dùng bất biến để kiểm tra:** đoạn đã đảo và chưa xử lý phải ghép thành đúng tập nút, không mất nút hay tạo chu trình.
6. **Cập nhật metadata:** head, tail, size và quan hệ prev/next theo đặc tả; giữ nguyên size nếu đảo không thêm/xóa nút.
7. **Thử thao tác tiếp theo:** append, pop, insert, delete hoặc duyệt ngược sau đảo để phát hiện lỗi liên kết tiềm ẩn.
8. **Đánh giá chi phí:** đảo toàn bộ danh sách đơn bằng vòng lặp là O(n) thời gian, O(1) bộ nhớ phụ; xác định rõ nếu biến thể có thêm đệ quy, nút giả, cấp phát hoặc kiểm tra chu trình.

### Câu hỏi tự kiểm tra

1. Vì sao phải lưu **following = current.next** trước **current.next = previous**? Nếu đảo thứ tự hai lệnh, có thể xảy ra chuyện gì?
2. Đâu là bất biến của **previous** và **current** ở đầu mỗi lượt đảo?
3. Với **A → B → C → D**, sau hai lượt vòng lặp, previous và current trỏ tới nút nào, và hai đoạn có hình dạng gì?
4. Vì sao **reverse(None)** trả về None mà không cần viết một nhánh đặc biệt?
5. Nếu cấu trúc lưu **tail**, sau đảo thì tail mới là nút nào? Vì sao việc quên tail có thể chỉ gây lỗi ở lần append kế tiếp?
6. Đảo danh sách đôi khác danh sách đơn thế nào? Sau khi hoán đổi next/prev, nên đi theo trường nào để xử lý nút kế tiếp trong thứ tự cũ?
7. Vì sao đệ quy sử dụng O(n) bộ nhớ phụ dù không tạo thêm nút dữ liệu?
8. Với danh sách đơn vòng có sentinel, điều kiện kết thúc khi đảo phải là gì? Có thể dùng current = null không?
9. Vì sao đảo **giá trị** có thể không tương đương với đảo **liên kết** khi người dùng giữ tham chiếu tới các nút?
10. Muốn đảo các vị trí [2, 4] trong danh sách năm phần tử, phải giữ những ranh giới nào để nối lại phần trước và sau?

**Ghi nhớ:** khi đảo danh sách liên kết, điều quan trọng nhất là **bảo toàn đường đi đến những nút chưa xử lý**. Với danh sách đơn không vòng, thứ tự **lưu next → đảo next → dịch previous → dịch current** giúp đổi toàn bộ liên kết trong **O(n) thời gian và O(1) bộ nhớ phụ**. Một phép đảo chỉ đúng khi **mọi nút vẫn còn**, **thứ tự được đảo**, **head/tail hợp lệ** và **bất biến liên kết** được duy trì. Các biến thể danh sách đôi, danh sách vòng, nút canh gác và đảo một đoạn đều cần điều chỉnh thao tác theo cấu trúc thực tế.
