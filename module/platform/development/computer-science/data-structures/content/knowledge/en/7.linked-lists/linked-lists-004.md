# Chèn đầu, chèn sau nút và thêm cuối

> **Học phần:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Phạm vi:** Xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị. Học bất biến, thao tác và độ phức tạp về thời gian, bộ nhớ để lựa chọn cấu trúc phù hợp với từng bài toán.  
> **Chương:** Danh sách liên kết

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Diễn giải cấu trúc **danh sách liên kết đơn** và vai trò của **head**, **tail**, **next** và **size**.
2. Thực hiện đúng ba phép toán: **chèn đầu** (prepend), **chèn sau một nút đã biết** (insert after), **thêm cuối** (append).
3. Xử lý an toàn các trường hợp **danh sách rỗng**, **một nút**, **chèn sau nút cuối** và **chèn giữa hai nút**.
4. Giữ các **bất biến biểu diễn** sau mỗi phép chèn, đặc biệt là không mất chuỗi liên kết và cập nhật đúng nút cuối.
5. Phân biệt **chi phí chèn O(1) khi đã biết nút** với **chi phí O(n) để tìm nút**; so sánh đánh đổi với mảng động.

## 1. Từ dãy giá trị đến chuỗi nút

Giả sử hệ thống quản lý một danh sách tác vụ theo thứ tự. Ta cần thêm việc khẩn cấp vào **đầu**, chèn việc bổ sung **sau một tác vụ cụ thể**, hoặc ghi việc mới vào **cuối**.

Một **danh sách liên kết đơn (singly linked list)** lưu mỗi phần tử trong một **nút (node)** gồm:

- **value:** Dữ liệu của phần tử.
- **next:** Tham chiếu/con trỏ đến nút tiếp theo; bằng **None/null** nếu không có nút kế tiếp.

Danh sách thường giữ thêm **head** trỏ đến nút đầu, **tail** trỏ đến nút cuối và, nếu muốn lấy độ dài O(1), một biến **size**.

~~~text
head                                        tail
  |                                           |
  v                                           v
[ A | next ] ---> [ B | next ] ---> [ C | null ]

Thứ tự logic: A, B, C
size = 3
~~~

**Các nút không bắt buộc nằm liền nhau trong bộ nhớ.** Thứ tự logic do các liên kết **next** xác định, không phải do địa chỉ bộ nhớ tăng dần như trong một mảng liên tiếp.

Nếu chỉ giữ **head** mà không giữ **tail**, ta vẫn có thể duyệt đến cuối, nhưng muốn thêm cuối thường phải lần theo từng nút từ đầu. Việc giữ **tail** giúp thêm cuối nhanh hơn, đổi lấy một tham chiếu cần duy trì nhất quán.

## 2. Bất biến biểu diễn phải đúng trước và sau mỗi phép chèn

Đặt **n = size**. Với danh sách liên kết đơn tuyến tính có head và tail, ta chọn các bất biến:

1. **n ≥ 0**.
2. **n = 0** khi và chỉ khi **head is None** và **tail is None**.
3. **n > 0** thì head và tail đều trỏ đến nút thuộc danh sách.
4. Bắt đầu từ head rồi đi theo next phải gặp **đúng n nút** trước khi đến None; không có chu trình.
5. Với danh sách không rỗng, **tail** là nút cuối có thể tới được từ head và **tail.next is None**.
6. Thứ tự các nút đang có không bị đảo hoặc bỏ mất khi thực hiện phép chèn; nút mới xuất hiện tại vị trí mà hợp đồng thao tác quy định.

Ba trạng thái biên cần nhớ:

~~~text
RỖNG                       MỘT NÚT                   NHIỀU NÚT
head = None                head ─┐                   head
tail = None                tail ─┴> [ A | None ]       |
size = 0                   size = 1                   v
                                                    [A] -> [B] -> [C] -> None
                                                                  ^
                                                                 tail
~~~

Trong trường hợp **một nút**, head và tail trỏ tới **cùng đối tượng nút**, không phải hai bản sao dữ liệu độc lập.

## 3. Chèn đầu (prepend)

**Hợp đồng:** Cho giá trị x, tạo một nút chứa x ở **đầu danh sách**. Các nút cũ giữ nguyên thứ tự phía sau nút mới; size tăng 1.

### Danh sách đang có phần tử

Ban đầu:

~~~text
head -> [ A ] -> [ B ] -> [ C ] -> None
                                    ^
                                   tail
~~~

Muốn chèn X vào đầu:

1. Tạo **new_node** chứa X, đặt **new_node.next = head cũ**.
2. Cập nhật **head = new_node**.
3. Giữ nguyên tail vì nút cuối không đổi; tăng size.

~~~text
new_node.next = old_head
          |
          v
new_node [ X ] ---> [ A ] ---> [ B ] ---> [ C ] ---> None
          ^
          |
        head mới                              tail vẫn là C
~~~

Thứ tự sau phép chèn là **X, A, B, C**. Ta chỉ cần thay đổi một số tham chiếu, không phải dịch chuyển các nút A, B, C.

### Danh sách rỗng

Ban đầu **head = tail = None**. Khi chèn X:

~~~text
head ----+
         v
       [ X | None ]
         ^
tail ----+

size = 1
~~~

Vì nút mới vừa là nút đầu vừa là nút cuối, phải cập nhật **cả head lẫn tail**. Nếu quên gán tail, phép **append** sau này có thể hỏng vì cấu trúc báo đang có nút đầu nhưng không có nút cuối.

### Mã giả

~~~text
prepend(x):
    new = Node(x)
    new.next = head
    head = new
    if tail == null:
        tail = new
    size = size + 1
    return new
~~~

**Độ phức tạp:** O(1) thời gian để thay đổi liên kết, O(1) bộ nhớ phụ cho **một nút mới**, theo mô hình cấp phát nút có chi phí hằng số. Tổng bộ nhớ của danh sách vẫn là O(n) với n nút.

## 4. Chèn sau một nút đã biết (insert after)

**Hợp đồng:** Cho tham chiếu **target** đến một nút **đang thuộc chính danh sách** và giá trị x, chèn một nút chứa x **ngay sau target**. Thứ tự của các nút cũ không đổi.

Ví dụ:

~~~text
Trước:
head -> [ A ] -> [ B ] -> [ C ] -> None
                  ^                  ^
                target              tail

Sau khi insert_after(B, X):
head -> [ A ] -> [ B ] -> [ X ] -> [ C ] -> None
                                           ^
                                          tail
~~~

### Thứ tự cập nhật con trỏ là cốt lõi

Giả sử target là B, **target.next** hiện trỏ đến C. Thực hiện theo trình tự:

1. Tạo nút mới X.
2. **new_node.next = target.next** — giữ được đường đi tới phần còn lại (C).
3. **target.next = new_node** — gắn X ngay sau B.
4. Nếu **target is tail**, gán **tail = new_node**; cuối cùng tăng size.

~~~text
Trước:       B --------> C

Bước 1, 2:  B --------> C
             \       ^
              X -----+
          (X.next = C)

Bước 3:     B ---> X ---> C
~~~

Nếu viết **target.next = new_node** trước rồi mới làm **new_node.next = target.next**, thì target.next đã là new_node; kết quả có thể thành **new_node.next = new_node**, tạo **chu trình tự trỏ**, đồng thời làm mất đường nối đến C nếu không lưu C vào biến tạm.

Một thứ tự thay thế cũng đúng là **lưu old_next = target.next trước**, rồi thực hiện liên kết với old_next. Điều quan trọng không phải cú pháp cụ thể mà là **không đánh mất tham chiếu đến phần còn lại**.

### Khi target là nút cuối

~~~text
Trước: head -> [ A ] -> [ B ] -> None
                         ^
                        tail

Sau insert_after(B, X):
       head -> [ A ] -> [ B ] -> [ X ] -> None
                                   ^
                                  tail mới
~~~

Nếu chỉ sửa **B.next** mà **không chuyển tail sang X**, danh sách vẫn có thể duyệt thấy X từ head, nhưng bất biến **tail.next is None** bị vi phạm và lần append tiếp theo có thể nối sai vị trí.

### Có chèn sau None khi danh sách rỗng không?

Không có nút nào để chèn **sau**. Trong đặc tả này, **insert_after(None, x)** là thao tác **không hợp lệ** và báo lỗi, **không tự động** được hiểu thành prepend. Nếu muốn hỗ trợ riêng việc chèn tại vị trí đầu, hãy dùng **prepend** hoặc định nghĩa rõ API khác.

### Một tiền điều kiện thường bị bỏ qua

**target phải thực sự thuộc danh sách hiện tại.** Nếu truyền một nút của danh sách khác, hoặc nút đã bị tách ra, phép gán next trên target có thể sửa nhầm danh sách, còn size/tail của danh sách được gọi trở nên không chính xác.

Kiểm tra target thuộc danh sách bằng cách **duyệt từ head** thường tốn **O(n)**. Do đó, khi nói **insert_after O(1)**, ta ngầm giả định **đã có một tham chiếu hợp lệ đến nút đích** và API được phép tin vào tiền điều kiện đó. Chi phí tìm nút hoặc xác minh tư cách thành viên là việc riêng.

### Mã giả

~~~text
insert_after(target, x):
    require target != null and target belongs to this list
    new = Node(x)
    new.next = target.next
    target.next = new
    if tail == target:
        tail = new
    size = size + 1
    return new
~~~

**Độ phức tạp:** O(1) để chèn **khi target đã biết**; O(n) nếu phải tìm target từ đầu dựa trên giá trị hoặc vị trí.

## 5. Thêm cuối (append) khi có tail

**Hợp đồng:** Thêm giá trị x vào sau phần tử cuối hiện có; x trở thành phần tử cuối mới. Size tăng 1.

### Danh sách không rỗng

~~~text
Trước: head -> [ A ] -> [ B ] -> None
                         ^
                        tail

Sau append(X):
       head -> [ A ] -> [ B ] -> [ X ] -> None
                                   ^
                                  tail mới
~~~

Trình tự:

1. Tạo new_node với **new_node.next = None**.
2. **tail.next = new_node** để nối vào cuối.
3. **tail = new_node**; tăng size.

Nếu cập nhật **tail = new_node** trước rồi mới làm **tail.next = new_node**, ta đang sửa **next của nút mới**, không phải next của nút cuối cũ; có thể tạo chu trình tự trỏ và để nút mới không thể tới được từ head. Cần dùng **tham chiếu đến tail cũ** lúc nối.

### Danh sách rỗng

~~~text
append(X) trên danh sách rỗng:
head -> [ X | None ] <- tail
size = 1
~~~

Tương tự prepend trên danh sách rỗng, nút mới phải được gán cho **cả head và tail**.

### Mã giả

~~~text
append(x):
    new = Node(x)           # new.next = null
    if tail == null:
        head = new
        tail = new
    else:
        tail.next = new
        tail = new
    size = size + 1
    return new
~~~

Với **tail**, append cần O(1) thời gian để nối một nút mới. **Không có tail**, để tìm nút cuối ta thường phải:

~~~text
current = head
while current.next != null:
    current = current.next
current.next = new
~~~

Nếu n nút đã tồn tại, bước tìm cuối tốn **O(n)**. Vì vậy, lựa chọn có quản lý tail hay không ảnh hưởng trực tiếp tới độ phức tạp của append.

## 6. Ví dụ Python đầy đủ: ba phép chèn trong cùng một cấu trúc

Ví dụ dưới đây cài **danh sách liên kết đơn có head, tail và bộ đếm**. Mỗi thao tác chèn trả về **tham chiếu nút mới** để có thể chèn tiếp sau đúng nút đó mà không phải tìm từ đầu.

~~~python
class Node:
    __slots__ = ("value", "next")

    def __init__(self, value, next_node=None):
        self.value = value
        self.next = next_node


class SinglyLinkedList:
    def __init__(self):
        self.head = None
        self.tail = None
        self._size = 0

    def __len__(self):
        return self._size

    def prepend(self, value):
        new_node = Node(value, self.head)
        self.head = new_node

        if self.tail is None:
            self.tail = new_node

        self._size += 1
        return new_node

    def insert_after(self, target, value):
        if target is None:
            raise ValueError("target must be an existing node")

        # Tiền điều kiện: target đang thuộc CHÍNH danh sách này.
        # Để giữ O(1), phiên bản học tập không duyệt xác minh thành viên.
        new_node = Node(value, target.next)
        target.next = new_node

        if self.tail is target:
            self.tail = new_node

        self._size += 1
        return new_node

    def append(self, value):
        new_node = Node(value)

        if self.tail is None:
            self.head = new_node
            self.tail = new_node
        else:
            self.tail.next = new_node
            self.tail = new_node

        self._size += 1
        return new_node

    def find_first(self, value):
        current = self.head
        while current is not None:
            if current.value == value:
                return current
            current = current.next
        return None

    def to_list(self):
        result = []
        current = self.head
        while current is not None:
            result.append(current.value)
            current = current.next
        return result
~~~

### Dùng cùng một danh sách theo nhiều cách

~~~python
tasks = SinglyLinkedList()
assert len(tasks) == 0
assert tasks.head is None and tasks.tail is None

first = tasks.append("A")       # A
second = tasks.append("B")      # A -> B
tasks.prepend("START")          # START -> A -> B

third = tasks.insert_after(second, "C")
# START -> A -> B -> C; second là B (tail cũ).
assert tasks.tail is third

node_a = tasks.find_first("A")
tasks.insert_after(node_a, "X")
# START -> A -> X -> B -> C

assert tasks.to_list() == ["START", "A", "X", "B", "C"]
assert len(tasks) == 5
assert tasks.tail.value == "C"
assert tasks.tail.next is None
~~~

Trong ví dụ này, **first**, **second**, **third** là các tham chiếu đến đối tượng nút. Chúng giúp phân biệt **định danh nút** với **giá trị nút**: hai nút hoàn toàn có thể cùng lưu giá trị "A" nhưng là hai nút khác nhau.

> **Giới hạn của ví dụ:** Thuộc tính **head**, **tail**, **next** và các tham chiếu Node được lộ ra để minh họa. Trong API sản xuất, nên cân nhắc đóng gói hoặc dùng handle/iterator có hợp đồng rõ ràng để tránh người gọi tự sửa liên kết và phá bất biến. **insert_after** ở đây kiểm tra target khác None nhưng **không** xác minh target thuộc đúng danh sách; đó là tiền điều kiện của người gọi.

### Kiểm tra bất biến khi học và gỡ lỗi

Đoạn sau chỉ dùng để **kiểm tra**, không phải phần bắt buộc của mỗi thao tác chèn:

~~~python
def assert_linked_list_valid(linked):
    if len(linked) == 0:
        assert linked.head is None
        assert linked.tail is None
        return

    assert linked.head is not None
    assert linked.tail is not None

    visited = 0
    current = linked.head
    last = None

    while current is not None:
        visited += 1
        assert visited <= len(linked), "cycle or incorrect size"
        last = current
        current = current.next

    assert visited == len(linked)
    assert last is linked.tail
    assert linked.tail.next is None


assert_linked_list_valid(tasks)
~~~

Việc duyệt để kiểm tra có chi phí **O(n)**, nhưng **không làm thay đổi** độ phức tạp O(1) của ba phép chèn khi chúng được thực hiện **không kèm bước kiểm tra này**. Với cấu trúc dữ liệu thực tế, phép xác minh toàn bộ bất biến thường được tách khỏi đường đi xử lý thường xuyên.

## 7. Theo dõi các trường hợp biên

| Trạng thái trước | Thao tác | Head sau | Tail sau | Liên kết quan trọng |
| --- | --- | --- | --- | --- |
| Rỗng | prepend(X) | X | X | X.next = None |
| Rỗng | append(X) | X | X | X.next = None |
| Chỉ A | prepend(X) | X | A | X.next = A |
| Chỉ A | append(X) | A | X | A.next = X |
| A → B → C | insert_after(B, X) | A | C | B.next = X, X.next = C |
| A → B → C | insert_after(C, X) | A | X | C.next = X, X.next = None |
| Rỗng | insert_after(None, X) | Không đổi | Không đổi | Báo lỗi theo hợp đồng |

Một số điều dễ nhầm:

- **Chèn đầu khi danh sách rỗng** và **thêm cuối khi danh sách rỗng** dẫn đến cùng trạng thái một nút.
- **Chèn sau tail** có hiệu quả về vị trí tương tự append; cả hai khiến nút mới trở thành tail.
- **Chèn sau một nút giữa danh sách** không đổi head hoặc tail.
- **Chèn đầu danh sách không rỗng** không đổi tail.
- Với mọi phép chèn thành công, **size tăng đúng một**; một phép chèn không hợp lệ **không nên sửa danh sách**.

## 8. Vì sao O(1) có điều kiện: “đã biết nút” khác “phải tìm nút”

Giả sử danh sách có **n** nút và ta được yêu cầu “chèn X sau phần tử có giá trị 50”.

Hai bước khác nhau:

1. **Tìm nút đầu tiên chứa 50:** Từ head, kiểm tra từng nút cho đến khi gặp. Trường hợp xấu nhất **O(n)**; có thể không tìm thấy.
2. **Chèn X sau nút đã tìm được:** Chỉ cập nhật một vài liên kết, **O(1)**.

Vậy **tổng thời gian** của yêu cầu “tìm theo giá trị rồi chèn” trong trường hợp xấu nhất là **O(n)**.

~~~python
target = tasks.find_first("B")  # Có thể O(n)
if target is not None:
    tasks.insert_after(target, "after-B")  # O(1) khi target hợp lệ
~~~

Nếu đã giữ sẵn tham chiếu đến đúng nút B (chẳng hạn **second** trong ví dụ trước), ta bỏ được bước tìm. Tuy nhiên, chương trình cần quản lý sao cho tham chiếu đó không trỏ đến một nút đã bị xóa hoặc chuyển sang danh sách khác.

### Trùng giá trị và tính đúng của nút đích

~~~text
head -> [A] -> [B] -> [A] -> None
          ^             ^
        nút A1         nút A2
~~~

Lệnh “chèn sau giá trị A” là **mơ hồ** nếu đặc tả không nói chọn A đầu tiên, A cuối cùng hay một nút xác định theo danh tính. API **insert_after(node, x)** rõ ràng hơn: tham chiếu đến một **nút cụ thể**. Nếu API nhận giá trị, phải quy định cách chọn kết quả tìm kiếm.

### Chèn sau nút đã biết khác chèn vào vị trí chỉ số

Muốn chèn sau **phần tử ở chỉ số i** trong một danh sách liên kết đơn mà chỉ có head, ta thường phải duyệt đến nút thứ i; chi phí **O(i + 1)**, trường hợp xấu nhất **O(n)**. Ngược lại, với mảng động, truy cập phần tử ở chỉ số i là O(1), nhưng **chèn giữa mảng** thường phải dịch chuyển phần tử phía sau nên tốn O(n).

Vì thế, kết luận “linked list chèn nhanh hơn mảng” chỉ đúng dưới những **giả định cụ thể về vị trí đã biết và công việc phải làm**.

## 9. So sánh chi phí các phép chèn

Giả định **danh sách liên kết đơn có head, tail và size**, thao tác cấp phát một nút có chi phí hằng số trong mô hình thuật toán.

| Thao tác | Linked list có tail | Linked list chỉ có head | Mảng động thông thường |
| --- | --- | --- | --- |
| Chèn đầu | **O(1)** | **O(1)** | **O(n)** do dịch chuyển |
| Chèn sau một **nút đã biết** | **O(1)** | **O(1)** | Không có nút liên kết; chèn sau **chỉ số đã biết** thường O(n) do dịch chuyển |
| Thêm cuối | **O(1)** | **O(n)** nếu phải dò cuối | **O(1) trung bình phân bổ**; một lần mở rộng có thể O(n) |
| Tìm nút theo giá trị | **O(n)** | **O(n)** | **O(n)** nếu tìm tuyến tính |
| Lấy phần tử ở chỉ số i | **O(n)** trường hợp xấu nhất | **O(n)** | **O(1)** |
| Bộ nhớ cho n phần tử | **O(n)**; mỗi nút có next và chi phí cấp phát | **O(n)** | **O(n)**; có thể dự trữ capacity lớn hơn size |

**Thời gian thực tế** còn chịu ảnh hưởng từ cấp phát nhiều nút, tính cục bộ bộ nhớ (cache locality), chi phí con trỏ và cách biểu diễn payload. Mảng liên tiếp thường có lợi thế khi truy cập ngẫu nhiên hoặc duyệt tuần tự; linked list có lợi khi cần **tái liên kết nút đã biết** mà không phải dịch chuyển cả dãy.

### Chèn và bộ nhớ

Mỗi phép chèn trong linked list thường cần cấp phát **một nút mới**, gồm payload và ít nhất một tham chiếu **next**. Trên nền tảng có căn chỉnh và padding, kích thước thật của nút có thể lớn hơn tổng byte payload. Ngoài ra còn có chi phí do allocator hoặc runtime; vì thế, **O(1) bộ nhớ cho một phép chèn** không có nghĩa chi phí byte thực tế nhỏ như một phần tử mảng.

## 10. Các lỗi thường gặp khi thay đổi liên kết

### Lỗi 1 — Nối mất phần phía sau

~~~python
# Sai: target.next cũ bị thay trước khi được giữ lại.
target.next = new_node
new_node.next = target.next  # Lúc này là chính new_node!
~~~

**Hậu quả:** Tạo chu trình tự trỏ ở nút mới, các nút phía sau có thể không còn đến được từ head.

**Đúng:**

~~~python
new_node.next = target.next
target.next = new_node
~~~

### Lỗi 2 — Quên cập nhật tail

Nếu target là tail và ta thêm sau target nhưng không làm **tail = new_node**, thì **tail** vẫn chỉ nút không còn cuối. Việc duyệt từ head và giá trị trả về có thể tạm đúng, nhưng bất biến đã sai; append sau đó thường dẫn đến lỗi.

**Cách sửa:** Trong insert_after, sau khi nối, kiểm tra **if self.tail is target** và chuyển tail.

### Lỗi 3 — Chỉ cập nhật head khi chèn vào danh sách rỗng

~~~text
Sau prepend(X) sai:
head -> X -> None
tail = None
~~~

**Cách sửa:** Khi danh sách ban đầu rỗng, gán **head = tail = new_node**.

### Lỗi 4 — Chuyển tail quá sớm khi append

~~~python
# Sai với danh sách không rỗng:
self.tail = new_node
self.tail.next = new_node  # Tự trỏ, không nối vào tail cũ.
~~~

**Đúng:** Dùng tail cũ để nối **self.tail.next = new_node**, sau đó mới **self.tail = new_node**.

### Lỗi 5 — Quên tăng size

Linked list không nhất thiết tự biết số lượng nút nếu chỉ có head và next. Nếu có biến **size**, mọi phép chèn thành công phải tăng **đúng một lần**, kể cả ở danh sách rỗng và khi chèn sau tail.

### Lỗi 6 — Dùng nút của danh sách khác

Nếu một nút từ list A được đưa vào **list B.insert_after**, phiên bản tin vào tiền điều kiện có thể gắn nút mới vào A nhưng lại tăng **size của B**. Đây là lý do một API công khai có thể cần **handle thuộc về đúng container**, hoặc xác minh thành viên trước khi chèn (đổi chi phí thời gian).

### Lỗi 7 — Nhầm chèn sau nút với chèn trước nút

Trong linked list **đơn**, nếu chỉ có tham chiếu đến nút B mà không có tham chiếu đến nút trước B, việc chèn **trước B** nói chung không giống với chèn **sau B**. Muốn nối A → X → B, cần sửa **A.next**, nên thường phải có nút trước hoặc tìm nó từ head.

## 11. Chứng minh ngắn rằng ba phép chèn giữ bất biến

Giả sử trước thao tác danh sách đang hợp lệ, có n nút và không có chu trình.

**Prepend:** Nút mới trỏ tới head cũ. Do nút mới chưa thuộc chuỗi cũ, thêm nó ở đầu không tạo chu trình; từ head mới đi qua n + 1 nút rồi tới None. Nếu danh sách rỗng, cả head và tail trở thành nút mới. Nếu không rỗng, tail cũ vẫn là nút cuối.

**Insert after:** Nút mới trước hết trỏ tới nút kế tiếp của target, rồi target trỏ tới nút mới. Nút mới được chèn đúng một lần vào đường đi head → ... → tail. Nếu target là tail, tail đổi sang nút mới; ngược lại tail không đổi. Với điều kiện target thuộc danh sách và nút mới chưa được liên kết trước, chuỗi mới có n + 1 nút và không có chu trình.

**Append:** Nếu danh sách rỗng, nút mới là cả head và tail. Nếu không rỗng, tail cũ trỏ tới nút mới, nút mới trỏ None, tail đổi sang nút mới. Mọi nút cũ vẫn đi được từ head theo thứ tự trước đó; tổng số nút là n + 1.

Trong cả ba trường hợp, tăng size từ n lên **n + 1** khớp với số nút thực tế. Vì những phép chèn này **không duyệt danh sách** nếu đã có head/tail/target thích hợp, việc thay đổi liên kết là O(1).

## 12. Mở rộng: danh sách liên kết đôi và nút giả

### 12.1. Nếu nút có cả prev và next

**Danh sách liên kết đôi (doubly linked list)** giữ cả liên kết tới nút trước và nút sau:

~~~text
None <- [ A ] <-> [ B ] <-> [ C ] -> None
          ^                    ^
         head                 tail
~~~

Chèn X sau B phải cập nhật **hai hướng**, không chỉ next:

~~~text
old_next = B.next
X.prev = B
X.next = old_next
B.next = X
if old_next != null:
    old_next.prev = X
else:
    tail = X
~~~

Tương tự, chèn đầu phải sửa **head cũ.prev** nếu head cũ tồn tại. Độ phức tạp vẫn O(1) khi biết nút đích, nhưng có thêm con trỏ prev, thao tác cập nhật và bất biến hai chiều (**a.next.prev is a** ở những liên kết tương ứng).

### 12.2. Nút giả (sentinel/dummy head)

Một số cấu trúc dùng **nút giả ở đầu** để giảm số nhánh xử lý danh sách rỗng. Nút giả **không phải phần tử dữ liệu**, vì vậy size phải đếm riêng các nút thật.

~~~text
dummy -> [ A ] -> [ B ] -> None
           ^              ^
       nút dữ liệu đầu   tail thật
~~~

Với sentinel, thao tác chèn sau dummy tương đương chèn vào đầu dãy dữ liệu. Tuy nhiên, nếu có tail, vẫn phải xử lý đúng trường hợp không có phần tử thật. Bài này dùng phiên bản **không có nút giả** để làm rõ chuyển trạng thái head/tail.

### 12.3. Danh sách vòng là một đặc tả khác

Trong **danh sách liên kết vòng**, nút cuối có thể trỏ về head thay vì None. Khi đó bất biến **tail.next is None** của bài này **không còn đúng**; nếu chọn cấu trúc vòng, phải định nghĩa lại cách nhận biết điểm dừng và cập nhật liên kết cho các phép chèn. Đừng áp dụng máy móc mã giả của danh sách tuyến tính cho danh sách vòng.

## 13. Ví dụ quyết định cấu trúc theo thao tác cần tối ưu

### Tình huống A — Hàng đợi công việc

Một hàng đợi FIFO cần **thêm cuối** và **lấy đầu**:

~~~text
enqueue(x)  -> append(x) vào tail
dequeue()   -> bỏ head, chuyển head sang head.next
~~~

Với danh sách liên kết đơn có **head và tail**, cả hai thao tác có thể O(1), miễn là khi lấy phần tử cuối cùng phải cập nhật **tail = None**. Tuy nhiên, một **deque** hoặc **mảng vòng** cũng thường là ứng viên tốt nhờ locality và chi phí bộ nhớ.

### Tình huống B — Chèn một bước sau nhiệm vụ đang xử lý

Nếu hệ thống đã có **tham chiếu đến đúng nút nhiệm vụ hiện tại**, có thể dùng **insert_after(current_node, extra_task)** trong O(1). Nếu chỉ biết mã nhiệm vụ và phải đi tìm nút, tổng thời gian có thể O(n).

### Tình huống C — Danh sách chủ yếu truy cập theo chỉ số

Nếu liên tục cần phần tử thứ i, danh sách liên kết đơn thường phải duyệt từ head với chi phí O(i + 1). **Mảng động** có thể phù hợp hơn vì hỗ trợ truy cập ngẫu nhiên O(1) và duyệt liên tiếp thuận lợi cho cache.

**Kết luận lựa chọn:** Không quyết định chỉ dựa vào câu “chèn linked list là O(1)”. Hãy xác định **vị trí đích được cung cấp bằng cách nào**, thao tác tìm kiếm có thường xuyên không, và chi phí bộ nhớ của từng nút có chấp nhận được không.

## 14. Quy trình tự rà soát một phép chèn

Trước khi kết luận mã đúng, hãy kiểm tra:

1. **Trạng thái ban đầu:** Danh sách rỗng hay đã có nút? head, tail và size hiện khớp nhau chứ?
2. **Vị trí chèn:** Đầu, sau một nút cụ thể, hay cuối? Nếu chèn sau, target có hợp lệ và thuộc danh sách không?
3. **Đường nối cũ:** Có giữ được tham chiếu đến phần còn lại trước khi ghi đè next không?
4. **Đầu/cuối mới:** Có cần cập nhật head hoặc tail không? Đặc biệt khi chèn vào danh sách rỗng hoặc sau tail.
5. **Kích thước:** Size tăng đúng một lần trong mọi nhánh thành công chưa?
6. **Bất biến:** Từ head có duyệt đúng size nút rồi tới None không? tail.next có là None không? Có chu trình không?
7. **Chi phí:** Có vô tình duyệt toàn bộ danh sách trong thao tác được tuyên bố O(1) không? Nếu phải tìm target, đã tính riêng chi phí đó chưa?

Một bộ dữ liệu nhỏ giúp phát hiện đa số lỗi:

~~~text
[]
[A]
[A, B]
[A, B, C]
~~~

Thử lần lượt prepend, append, insert_after ở nút giữa và ở tail; sau mỗi bước đối chiếu thứ tự logic, head, tail và size. Với insert_after trên danh sách rỗng hoặc target không hợp lệ, bảo đảm hợp đồng lỗi được thực hiện nhất quán.

## 15. Tự kiểm tra

**Câu 1.** Với danh sách A → B → C, sau **prepend(X)**, head và tail trỏ đến nút nào? Thứ tự mới là gì?

**Câu 2.** Tại sao prepend vào danh sách rỗng phải gán **cả head và tail** cho nút mới?

**Câu 3.** Với A → B → C, chèn X sau B. Hãy viết theo đúng thứ tự hai phép gán next quan trọng.

**Câu 4.** Với A → B → C và tail = C, sau **insert_after(C, X)**, tail phải trỏ đến nút nào? Nếu quên cập nhật thì bất biến gì sai?

**Câu 5.** Vì sao append có tail là O(1), còn append chỉ có head thường là O(n)?

**Câu 6.** Nếu phải chèn X sau phần tử có giá trị 42 mà chưa biết nút nào chứa 42, thời gian trường hợp xấu nhất là bao nhiêu? Vì sao?

**Câu 7.** Một danh sách có hai nút khác nhau nhưng cùng chứa "A". Lệnh “chèn sau A” có đủ rõ không? Hãy đề xuất một đặc tả tốt hơn.

**Câu 8.** Cách viết sau sai ở đâu?

~~~python
target.next = new_node
new_node.next = target.next
~~~

**Câu 9.** Sau append vào danh sách rỗng, người viết gán head = new_node nhưng quên tail. Lỗi có thể bộc lộ khi thực hiện thao tác nào tiếp theo?

**Câu 10.** Dùng danh sách liên kết đơn có head, tail và size, hãy mô tả bất biến cần kiểm tra sau mỗi phép chèn thành công.

**Câu 11.** So sánh chèn sau nút đã biết trong linked list với chèn sau chỉ số đã biết trong mảng động: cấu trúc nào thường phải dịch chuyển các phần tử?

**Câu 12.** Với danh sách liên kết đôi, chèn X sau B nhưng quên cập nhật **C.prev** khi B.next cũ là C gây bất nhất gì?

<details>
<summary>Gợi ý đáp án</summary>

1. Thứ tự **X → A → B → C**; head = X, tail vẫn = C.
2. Vì chỉ có một nút nên nút ấy đồng thời là đầu và cuối. Nếu tail còn None, bất biến bị vi phạm.
3. **new_node.next = B.next** rồi **B.next = new_node**.
4. Tail phải là X; nếu vẫn là C thì **tail.next** trỏ X, không phải None, và tail không còn là nút cuối.
5. Có tail, nối vào cuối bằng một số phép gán; chỉ có head phải duyệt qua các nút tới nút cuối.
6. **O(n)** nếu tìm tuyến tính từ head, rồi chèn sau nút tìm được O(1).
7. Không rõ đang nói nút A nào. Nên truyền **tham chiếu nút cụ thể** hoặc quy định “sau nút đầu tiên có giá trị A”.
8. Sau phép gán thứ nhất, target.next đã là new_node. Phép gán thứ hai khiến **new_node.next là chính nó**, mất liên kết tới phần phía sau.
9. **append** tiếp theo hoặc **insert_after** sau nút cuối có thể phát hiện và làm sai cấu trúc; một phép kiểm tra bất biến cũng phát hiện ngay.
10. **size tăng 1**, head/tail nhất quán với số nút, từ head đi được đúng size nút không chu trình, nút cuối là tail và **tail.next is None**.
11. Mảng động thường phải dịch chuyển phần tử sau vị trí chèn, mất O(n); linked list đã biết nút cần cập nhật liên kết O(1).
12. Liên kết **next** từ B đến X rồi C vẫn có thể đúng, nhưng **prev** từ C lại trỏ B thay vì X, phá bất biến hai chiều.

</details>

## Ghi nhớ

**Chèn đầu, chèn sau nút đã biết và thêm cuối** trong danh sách liên kết đơn có **head/tail** đều có thể thực hiện bằng **O(1)** thao tác liên kết. Điều kiện quan trọng là **đã biết đúng nút đích** đối với insert_after, và **có tail** đối với append; nếu phải tìm nút, tổng chi phí có thể trở thành **O(n)**.

Trình tự thay đổi **next**, xử lý danh sách rỗng và cập nhật **head/tail/size** quyết định tính đúng của cấu trúc. Luôn giữ bất biến “đi từ head qua đúng size nút rồi tới None, tail là nút cuối”. Khi lựa chọn linked list thay vì mảng động, hãy cân nhắc đồng thời chi phí truy cập, thời gian thao tác, số con trỏ/nút và tính cục bộ bộ nhớ.
