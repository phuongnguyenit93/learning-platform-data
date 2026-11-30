# Giá trị rỗng, nút canh gác và quy ước biểu diễn rỗng

Một cấu trúc dữ liệu không chỉ cần biểu diễn các phần tử **đang có** mà còn phải biểu diễn chính xác tình huống **chưa có phần tử nào**. Mảng rỗng có thể có độ dài bằng 0, danh sách liên kết rỗng có thể dùng **head = null**, queue có thể giữ một **nút canh gác** (*sentinel/dummy node*), còn bảng băm có thể phân biệt ô **chưa từng dùng** với ô **đã xóa**. Nếu nhầm các trạng thái này, chương trình có thể truy cập sai bộ nhớ, làm mất nút, kết thúc tìm kiếm quá sớm hoặc báo “không tồn tại” dù dữ liệu vẫn còn.

Bài học thuộc chương **Bộ nhớ và biểu diễn** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Mục tiêu là hiểu cách chọn **quy ước biểu diễn rỗng**, duy trì **bất biến** và đánh giá **chi phí thời gian, bộ nhớ** khi cài đặt mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị. Các ví dụ dùng Python để minh họa ý tưởng; tên trường và kiểu dữ liệu cụ thể có thể khác ở C/C++, Java hoặc những ngôn ngữ khác.

## 1. “Rỗng” có nhiều nghĩa, cần nói rõ đang rỗng ở cấp nào

| Khái niệm | Ý nghĩa | Ví dụ | Có đồng nghĩa với các khái niệm còn lại không? |
| --- | --- | --- | --- |
| **Cấu trúc rỗng** | Số phần tử logic bằng 0 | Mảng **[]**, stack có **size = 0** | Không. Vùng chứa vẫn có thể đã được cấp phát. |
| **Tham chiếu rỗng** | Không trỏ đến một đối tượng/nút | **head = None** trong danh sách liên kết đơn | Không. Một đối tượng container có thể tồn tại dù head rỗng. |
| **Giá trị dữ liệu rỗng/null** | Bản thân dữ liệu hợp lệ mang giá trị null, nếu API cho phép | Map lưu khóa “K1” với giá trị **None** | Không. Có mục với giá trị null khác với không có mục. |
| **Không có mục/khóa** | Yêu cầu tra cứu không tìm được mục | Không có khóa “K2” trong map | Không. Kết quả trống cần mã hóa sao cho không nhập nhằng với dữ liệu hợp lệ. |
| **Nút/giá trị canh gác** (*sentinel*) | Đối tượng hoặc dấu hiệu đặc biệt biểu diễn ranh giới, không phải phần tử dữ liệu | Nút **dummy head** của linked list | Không. Sentinel thường **tồn tại cả khi cấu trúc không rỗng**. |
| **Ô đã xóa** (*tombstone*) | Vị trí từng có mục nhưng đã bị xóa; phải giữ thông tin cho thuật toán tìm kiếm | Slot **DELETED** trong hash table dùng địa chỉ mở | Khác ô chưa từng được dùng (**EMPTY**). |

Chẳng hạn, một **mảng động rỗng** vẫn có thể giữ vùng nhớ chứa được 8 phần tử để phục vụ các lần thêm sau: **size = 0, capacity = 8**. Câu “mảng rỗng thì không cấp phát bộ nhớ” vì vậy không luôn đúng.

Tương tự, một **nút canh gác** có thể vẫn hiện diện khi danh sách logic không có phần tử. **Rỗng về dữ liệu** không nhất thiết đồng nghĩa **không tồn tại nút vật lý**.

## 2. Hợp đồng của trạng thái rỗng

Trước khi chọn biểu diễn cụ thể, cần định nghĩa cách API xử lý các tình huống biên:

1. **Kiểm tra rỗng:** điều kiện nào tương đương “không có phần tử”? Ví dụ **size == 0**, **head is None** hoặc **sentinel.next is sentinel**.
2. **Thao tác không hợp lệ trên cấu trúc rỗng:** **pop**, **dequeue**, **peek**, **min** có ném lỗi, trả về kết quả tùy chọn (*optional/result*) hay dùng cơ chế khác?
3. **Giá trị hợp lệ:** cấu trúc có cho phép lưu **null/None**, số 0, chuỗi rỗng hoặc những giá trị trông giống “dấu hiệu rỗng” không?
4. **Chuyển trạng thái:** sau khi thêm phần tử đầu tiên và xóa phần tử cuối cùng, các trường **head**, **tail**, **size** hoặc liên kết đến sentinel phải trở về bất biến nào?
5. **Vòng đời bộ nhớ:** xóa một phần tử có giải phóng tham chiếu để bộ thu gom rác xử lý, hay cần giải phóng vùng nhớ thủ công? Có bộ nhớ đệm được giữ lại không?

**Quy tắc thiết kế:** một biểu diễn rỗng nên có nghĩa **duy nhất, kiểm tra được** và **không xung đột với dữ liệu hợp lệ**. Ví dụ dùng số **0** để báo “không có sản phẩm” sẽ sai nếu số 0 là một mã hợp lệ; dùng **None** để báo “không tìm thấy” sẽ nhập nhằng nếu dictionary cho phép lưu giá trị None.

## 3. Ba cách biểu diễn ranh giới thường gặp

### 3.1. Tham chiếu rỗng (null reference)

Danh sách liên kết đơn có thể dùng:

~~~text
Danh sách rỗng:                head ──► null

Danh sách có ba phần tử:       head ──► [A|next] ──► [B|next] ──► [C|null]
~~~

Ưu điểm: biểu diễn gọn, **không tốn một nút canh gác**. Nhược điểm: nhiều thao tác cần xử lý riêng trường hợp **head == null** hoặc xóa đúng nút đầu/cuối.

Một danh sách liên kết có thể giữ thêm **tail**. Khi rỗng, quy ước thông dụng là **head = tail = null**; sau khi xóa phần tử cuối, không được để **tail** trỏ đến nút đã tách khỏi danh sách.

### 3.2. Kích thước và phạm vi hợp lệ (size/length)

Với mảng hoặc bộ đệm, **size** thường là số mục logic đang tồn tại, còn **capacity** là số chỗ có thể dùng mà chưa cần cấp phát lại.

~~~text
capacity = 5, size = 3
┌────┬────┬────┬──────────┬──────────┐
│ A  │ B  │ C  │ chưa dùng│ chưa dùng│
└────┴────┴────┴──────────┴──────────┘
  0    1    2       3          4

Chỉ các vị trí [0, size) là phần tử logic.
~~~

Nếu mảng cho phép lưu **None** như một phần tử hợp lệ, thì **buffer[0] is None** không đủ để kết luận mảng rỗng: phải xem **size**. Với dữ liệu có độ dài thay đổi, trường **size** thường giúp phân tách “phần tử hợp lệ” khỏi “dung lượng dự phòng”.

### 3.3. Nút canh gác (sentinel/dummy node)

Ta tạo **một nút đặc biệt không được tính là phần tử dữ liệu**, dùng làm mốc đầu/cuối hoặc vị trí giới hạn vòng lặp. Ví dụ:

~~~text
Danh sách đơn có dummy head:

head/dummy ──► [S|next] ──► [A|next] ──► [B|null]
                  │
                  └── S không phải phần tử; size = 2.

Danh sách rỗng:
head/dummy ──► [S|null]             size = 0.
~~~

Nút **S** luôn tồn tại, giúp thao tác chèn/xóa tại đầu có một **nút đứng trước** để cập nhật liên kết. Đổi lại cần thêm một nút bộ nhớ và phải bảo đảm không đưa nút canh gác vào kết quả duyệt.

Trong tài liệu, các từ **sentinel**, **dummy node** và **nút canh gác** đôi khi được dùng gần nghĩa; tuy nhiên cách cài đặt cụ thể có thể phân biệt *dummy head* (nút giả ở đầu) và *sentinel vòng* (nút nối lại chính nó ở trạng thái rỗng). Cần kiểm tra **bất biến thực tế**, không chỉ dựa vào tên gọi.

## 4. Vì sao nút canh gác giảm số nhánh xử lý đặc biệt?

Xét việc **xóa phần tử có khóa k** trong danh sách liên kết đơn. Không có nút giả, nếu phần tử cần xóa nằm ngay ở đầu, chương trình phải sửa **head**; còn nếu nằm giữa, chương trình sửa **previous.next**.

~~~text
Không có dummy:
    xóa A:  head = head.next             (trường hợp đầu)
    xóa B:  A.next = B.next              (trường hợp giữa)

Có dummy:
    S ──► A ──► B ──► C
    xóa A:  S.next = A.next
    xóa B:  A.next = B.next
~~~

Với dummy head, việc xóa phần tử dữ liệu đầu tiên trở thành **cùng một kiểu cập nhật liên kết** như khi xóa phần tử sau bất kỳ nút nào. Điều này thường đơn giản hóa vòng lặp và giảm nguy cơ bỏ quên trường hợp danh sách rỗng.

Một đoạn Python mô tả thao tác này:

~~~python
class Node:
    def __init__(self, value=None, next_node=None):
        self.value = value
        self.next = next_node


class SinglyLinkedList:
    def __init__(self):
        self._sentinel = Node()  # Nút giả, không tính vào dữ liệu.
        self._size = 0

    def prepend(self, value):
        self._sentinel.next = Node(value, self._sentinel.next)
        self._size += 1

    def remove_first(self, value):
        previous = self._sentinel
        while previous.next is not None:
            if previous.next.value == value:
                previous.next = previous.next.next
                self._size -= 1
                return True
            previous = previous.next
        return False

    def to_list(self):
        result = []
        current = self._sentinel.next
        while current is not None:
            result.append(current.value)
            current = current.next
        return result


items = SinglyLinkedList()
items.prepend(None)  # None là dữ liệu hợp lệ ở đây.
items.prepend("A")
assert items.to_list() == ["A", None]
assert items.remove_first("A")
assert items.to_list() == [None]
assert items.remove_first(None)
assert items.to_list() == []
~~~

Trong ví dụ trên, **None** có thể là giá trị dữ liệu. Thuật toán kết thúc dựa vào **tham chiếu next = None**, còn nút giả được nhận diện bằng **vị trí/vai trò**, nên không nhầm nút giả với phần tử có giá trị None.

**Độ phức tạp:** thêm đầu O(1); tìm rồi xóa phần tử theo giá trị O(n) trường hợp xấu vì phải duyệt; thao tác nối lại liên kết sau khi tìm được nút trước là O(1). Nút canh gác làm đơn giản các trường hợp biên, **không tự biến việc tìm kiếm thành O(1)**.

## 5. Queue dùng nút giả: xử lý đúng phần tử đầu tiên và cuối cùng

Một **queue FIFO** có thể dùng danh sách liên kết đơn với một nút giả cố định ở đầu, cùng con trỏ **tail** trỏ tới nút cuối cùng nếu có. Khi queue rỗng, **dummy.next is None**, **tail is dummy** và **size = 0**.

~~~text
Rỗng:    dummy ──next──► null
          ▲
          └── tail

Có A, B: dummy ─► [A] ─► [B] ─► null
                              ▲
                              tail
~~~

Ví dụ cài đặt hoàn chỉnh:

~~~python
class Node:
    def __init__(self, value=None):
        self.value = value
        self.next = None


class LinkedQueue:
    def __init__(self):
        self._dummy = Node()
        self._tail = self._dummy
        self._size = 0

    def enqueue(self, value):
        new_node = Node(value)
        self._tail.next = new_node
        self._tail = new_node
        self._size += 1

    def dequeue(self):
        first = self._dummy.next
        if first is None:
            raise IndexError("dequeue trên queue rỗng")

        self._dummy.next = first.next
        if self._tail is first:
            # Vừa xóa phần tử cuối: đuôi quay về nút giả.
            self._tail = self._dummy
        self._size -= 1
        return first.value

    def __len__(self):
        return self._size


queue = LinkedQueue()
queue.enqueue(None)  # Hợp lệ: None là payload.
queue.enqueue("B")
assert queue.dequeue() is None
assert queue.dequeue() == "B"
assert len(queue) == 0
queue.enqueue("C")   # Vẫn hoạt động sau khi queue trở lại rỗng.
assert queue.dequeue() == "C"
~~~

**Các bất biến phải giữ sau mỗi thao tác:**

- **size = 0** khi và chỉ khi **dummy.next is None**; khi đó **tail is dummy**.
- Nếu **size > 0**, **dummy.next** trỏ đến phần tử đầu, **tail** trỏ đến phần tử dữ liệu cuối và **tail.next is None**.
- **size** đếm số nút dữ liệu, không đếm dummy; các nút dữ liệu tạo thành chuỗi hữu hạn đến null.

Nếu quên đặt **tail = dummy** sau khi xóa phần tử cuối, lượt enqueue sau có thể nối phần tử mới vào **một nút đã nằm ngoài queue**, khiến phần tử trở nên không thể truy cập từ **dummy.next**. Đây là lỗi bất biến liên kết, không phải lỗi về giá trị dữ liệu.

Với tail được duy trì đúng, **enqueue và dequeue đều O(1)**; bộ nhớ là O(n) cho n phần tử cộng **một nút giả O(1)**. Cài đặt bằng deque/mảng vòng cũng có thể đạt O(1) hoặc O(1) phân bổ với đặc tính bộ nhớ khác.

## 6. Sentinel vòng trong danh sách liên kết đôi

Với danh sách liên kết đôi, ta có thể dùng **một sentinel duy nhất** và cho các tham chiếu **next, prev** tạo thành một vòng. Khi rỗng, sentinel tự trỏ về chính nó:

~~~text
Danh sách liên kết đôi rỗng:

           ┌───────────────┐
           │               │
           ▼               │
        [ SENTINEL ] ──────┘
        next = self
        prev = self

Danh sách có A, B:

        ┌───────────────────────────┐
        ▼                           │
    [ SENTINEL ] ⇄ [ A ] ⇄ [ B ] ───┘
~~~

Với cách biểu diễn này:

- **Rỗng:** **sentinel.next is sentinel** và **sentinel.prev is sentinel**.
- **Phần tử đầu:** **sentinel.next**.
- **Phần tử cuối:** **sentinel.prev**.
- **Duyệt:** bắt đầu từ **sentinel.next**, dừng khi nút hiện tại **is sentinel**.
- **Chèn/xóa nút đã biết:** cập nhật các liên kết ở hai phía, vẫn hoạt động khi thêm mục đầu tiên hoặc xóa mục cuối cùng.

Ví dụ mã giả khi chèn nút **X** ngay trước nút **position**, trong đó **position** có thể là sentinel:

~~~text
before = position.prev
X.prev = before
X.next = position
before.next = X
position.prev = X
~~~

Khi danh sách rỗng, **before = position = sentinel**, nhưng bốn bước vẫn tạo được vòng hợp lệ có một phần tử. Bất biến cơ bản cần duy trì là:

\[
\forall x\ \text{trong vòng},\quad x.next.prev=x,\qquad x.prev.next=x.
\]

Thao tác thay liên kết tại vị trí đã biết là O(1). Đổi lại, mỗi nút dữ liệu giữ thêm tham chiếu **prev**, sentinel chiếm một nút riêng và vòng lặp phải có **điều kiện dừng bằng định danh sentinel**. Duyệt sai điều kiện có thể tạo vòng lặp vô hạn.

Không nên viết **node.value == SENTINEL_VALUE** để kiểm tra điểm dừng nếu người dùng có thể lưu cùng giá trị ấy. Khi có sentinel dạng nút, dùng **định danh đối tượng/tham chiếu** để phân biệt, ví dụ **node is sentinel** trong Python.

## 7. Null, sentinel và cây

Trong cây nhị phân thông thường, mỗi nút có thể lưu **left** và **right**; con chưa tồn tại được biểu diễn bằng **None**:

~~~text
       8
      / \
     3   12
    / \  / \
 null 5 null null
~~~

**Cây rỗng** có thể được biểu diễn bằng **root = None**. Tuy nhiên, “nút có khóa bằng None” và “nhánh không có nút” là hai tình huống khác nhau nếu API chấp nhận None làm khóa: việc thiếu con được quyết định bởi **tham chiếu con**, không phải trường **key** của một nút đang tồn tại.

Trong một số **cây đỏ-đen (red-black tree)**, các nhánh không có nút dữ liệu dùng **NIL sentinel**. NIL là nút kỹ thuật thường được xem là **màu đen** khi kiểm tra bất biến màu; nó không mang khóa dữ liệu hợp lệ và không được tính là đỉnh dữ liệu thực.

~~~text
           [8: BLACK]
           /        \
      [3: RED]      [12: RED]
       /    \         /    \
      NIL  NIL       NIL   NIL

NIL: nút canh gác cho nhánh lá rỗng.
~~~

Một triển khai có thể dùng **cùng một đối tượng NIL** cho nhiều lá rỗng, nhưng các chi tiết về **parent** của NIL và quá trình xóa phụ thuộc thiết kế thuật toán. Không nên mặc định mọi cây đỏ-đen đều có cấu trúc con trỏ NIL giống nhau.

**Lợi ích:** những bước duyệt hoặc cân bằng có thể kiểm tra màu NIL theo một quy ước thống nhất. **Đổi lại:** phải duy trì quy tắc NIL không phải nút dữ liệu và không dereference trường khóa như thể nó là nút bình thường.

Ở **cây tìm kiếm nhị phân (BST)**, trường hợp rỗng hay nhánh thiếu cần được kiểm tra khi tìm/chèn/xóa. Với cây cân bằng, việc chọn **None** hay **NIL** là một phần của thiết kế cài đặt; độ phức tạp O(log n) cho tìm/chèn/xóa (khi giữ cân bằng) đến từ **bất biến chiều cao**, không đến từ riêng việc dùng sentinel.

## 8. Mảng, stack, queue vòng và heap: rỗng dựa vào size

Các cấu trúc dựa trên mảng thường có cách nhận diện rỗng đáng tin cậy nhất là **số phần tử logic**.

| Cấu trúc | Quy ước rỗng thông dụng | Điều phải kiểm tra trước khi đọc/lấy phần tử |
| --- | --- | --- |
| Mảng động | **size = 0**, có thể **capacity > 0** | **0 ≤ index < size**. |
| Stack trên mảng | **size = 0**; vị trí đỉnh nếu có là **size - 1** | **size > 0** trước **peek/pop**. |
| Queue mảng vòng | **size = 0**, kèm **head** và quy tắc cập nhật **tail** | **size > 0** trước **dequeue/peek**; đầy khi **size = capacity** nếu chọn quy ước này. |
| Binary heap | **size = 0**, không có nút gốc dữ liệu | **size > 0** trước khi xem/lấy cực trị. |

Ví dụ stack dùng mảng có **capacity = 4**:

~~~text
Ban đầu:        size=0     [ ? | ? | ? | ? ]
Sau push(None): size=1     [None| ? | ? | ? ]
Sau push("A"):  size=2     [None| A | ? | ? ]
Đỉnh lúc này là vị trí size - 1 = 1.
~~~

Dấu **?** ở đây chỉ vùng chưa dùng hoặc nội dung không cần quan tâm. Trong ngôn ngữ cho phép, cả **None** lẫn số 0 đều có thể là phần tử hợp lệ; không thể dùng **buffer[top] is None** để phát hiện stack rỗng.

### Queue vòng và sự nhập nhằng giữa rỗng với đầy

Nếu chỉ lưu hai chỉ số **head** (vị trí lấy) và **tail** (vị trí thêm kế tiếp), trong một cách cài đặt mảng vòng **head == tail** có thể xảy ra cả khi **rỗng** lẫn khi **đầy**. Có ba quy ước phổ biến:

1. **Theo dõi size:** rỗng khi **size == 0**, đầy khi **size == capacity**.
2. **Dành trống một ô:** rỗng khi **head == tail**; đầy khi **(tail + 1) % capacity == head**. Với mảng có **capacity = C**, chỉ chứa tối đa **C - 1** phần tử.
3. **Dùng cờ trạng thái bổ sung:** phân biệt đầy/rỗng khi hai chỉ số bằng nhau.

Không trộn các quy ước trên trong cùng một cài đặt. Chẳng hạn nếu đã dành trống một ô mà vẫn báo sức chứa là **C** phần tử thì API sẽ không nhất quán với bộ nhớ thực tế.

### Heap và “nút gốc rỗng”

Binary heap thường lưu các phần tử trong mảng. Khi heap rỗng, **size = 0**; khái niệm “root” không trỏ đến một phần tử dữ liệu. Phần tử tại chỉ mục 0 chỉ là gốc **khi size > 0**. Việc cấp sẵn một mảng dung lượng 100 không có nghĩa heap đang có 100 nút.

Heap có thể lưu các giá trị bằng nhau; giá trị ưu tiên “vô cực” hoặc “âm vô cực” đôi khi được dùng trong **chứng minh thuật toán hoặc một cài đặt đặc biệt**, nhưng không nên dùng làm dấu hiệu rỗng nếu miền dữ liệu có thể chứa giá trị ấy.

## 9. Bảng băm: ô trống và ô đã xóa không giống nhau

Với **bảng băm nối chuỗi** (*separate chaining*), mỗi bucket có thể là danh sách rỗng. Một bucket **rỗng** nghĩa là hiện không chứa mục nào; bucket vẫn có thể được biểu diễn bằng null, một list rỗng hoặc một danh sách có dummy head.

Với **bảng băm địa chỉ mở** (*open addressing*), đặc biệt là phương pháp dò tuyến tính, ta thường cần **ít nhất ba trạng thái** cho mỗi slot:

| Trạng thái | Ý nghĩa | Có làm kết thúc tìm kiếm thất bại ngay được không? |
| --- | --- | --- |
| **EMPTY** | Slot chưa từng được lấp trong chuỗi dò hiện hành, theo quy tắc của thuật toán | **Có thể**, khi gặp EMPTY trong quá trình dò tìm với bất biến phù hợp. |
| **OCCUPIED** | Slot chứa mục còn hiệu lực | Chỉ kết thúc thành công nếu khóa phù hợp. |
| **DELETED** (*tombstone*) | Slot đã bị xóa; có thể từng nằm giữa đường dò đến một mục khác | **Không**; phải tiếp tục dò. |

Giả sử các khóa **A**, **B**, **C** cùng có vị trí băm ban đầu là 2 và sử dụng dò tuyến tính:

~~~text
Chỉ mục:         0       1       2       3       4       5
Trước xóa:     EMPTY   EMPTY   [A]     [B]     [C]     EMPTY
Sau xóa B:     EMPTY   EMPTY   [A]   DELETED   [C]     EMPTY

Tìm C: kiểm tra 2 (A), 3 (DELETED), 4 (C) -> tìm thấy.
~~~

Nếu đánh dấu slot 3 thành **EMPTY** ngay khi xóa B mà không khôi phục hợp lệ chuỗi dò, thuật toán có thể dừng ở slot 3 và báo **không có C** dù C vẫn ở slot 4. Tombstone bảo vệ **bất biến đường dò**.

**Chèn mới** có thể tái sử dụng một slot DELETED, nhưng phải tiếp tục kiểm tra theo chiến lược phù hợp để tránh tạo **khóa trùng** nếu khóa đã tồn tại ở phía sau. Khi tombstone tích lũy nhiều, việc dò có thể chậm; có thể cần **rehash** hoặc cơ chế xử lý khác để làm sạch.

Một số biến thể xử lý xóa bằng **dịch chuyển cụm** thay vì tombstone; lựa chọn nào cũng phải bảo đảm các đường dò còn hợp lệ. Chi tiết này là **biểu diễn nội bộ**, không phải một giá trị dữ liệu mà API map nên trả về.

### “Không có khóa” khác “khóa có giá trị None”

~~~python
inventory = {"SP-01": None}

assert "SP-01" in inventory       # Khóa tồn tại.
assert "SP-02" not in inventory   # Khóa không tồn tại.

assert inventory.get("SP-01") is None
assert inventory.get("SP-02") is None
# Hai kết quả get giống nhau nhưng ý nghĩa tồn tại khóa khác nhau.

# Khi cần phân biệt hai trạng thái bằng một lần lookup:
MISSING = object()
result = inventory.get("SP-02", MISSING)
assert result is MISSING
~~~

**MISSING = object()** là một *sentinel value* riêng biệt, được so sánh bằng **is** (định danh đối tượng). Nếu dùng **None** làm mặc định “không tìm thấy”, trong ví dụ này hai trạng thái sẽ nhập nhằng. Trong các API khác, kiểu **Option/Maybe/Result**, cờ **found** đi kèm giá trị hoặc lỗi riêng là các cách giải quyết tương đương về mặt ý nghĩa.

## 10. Đồ thị: không có đỉnh, không có cạnh và không có hàng xóm

Trong đồ thị, phải phân biệt ba mức rỗng:

1. **Đồ thị rỗng:** tập đỉnh **V = ∅**, nên tập cạnh **E = ∅**.
2. **Đồ thị có đỉnh nhưng không có cạnh:** **V ≠ ∅, E = ∅**; mọi đỉnh đều cô lập.
3. **Một đỉnh không có láng giềng:** tập kề của đỉnh đó rỗng, trong khi đồ thị vẫn có thể có cạnh ở các đỉnh khác.

~~~text
Đồ thị G1: V = {},        E = {}           (không có đỉnh)
Đồ thị G2: V = {A, B},    E = {}           (hai đỉnh cô lập)
Đồ thị G3: V = {A, B, C}, E = {(A, B)}     (C không có láng giềng)
~~~

Với **danh sách kề**, việc ghi **C: []** nghĩa là “C là đỉnh đã biết, không có láng giềng”. **Không có khóa C** trong dictionary danh sách kề có thể có nghĩa “C không phải đỉnh của đồ thị”, nếu đó là quy ước được chọn. Không nên dùng một phép **get(C, [])** rồi mặc nhiên kết luận cả hai tình huống giống nhau nếu thuật toán cần phân biệt đỉnh không tồn tại và đỉnh cô lập.

~~~python
adjacency = {"A": ["B"], "B": [], "C": []}

assert "C" in adjacency and adjacency["C"] == []
assert "D" not in adjacency

def neighbors(vertex):
    if vertex not in adjacency:
        raise KeyError(f"Đỉnh {vertex} không tồn tại")
    return adjacency[vertex]
~~~

Với **ma trận kề**, ô 0 hoặc False thường biểu diễn **không có cạnh** ở đồ thị không trọng số, nhưng với **đồ thị trọng số**, trọng số **0 có thể là một cạnh hợp lệ**. Khi ấy phải dùng bit/cờ hiện diện, một giá trị đặc biệt **không thuộc miền trọng số hợp lệ**, hoặc kiểu **Optional** để phân biệt “không có cạnh” với “cạnh trọng số 0”.

Với BFS/DFS, **queue/stack rỗng** có thể báo thuật toán đã xử lý xong những đỉnh đang chờ. Điều đó **không đồng nghĩa đồ thị rỗng**; thuật toán có thể đã duyệt xong một thành phần liên thông của một đồ thị còn nhiều đỉnh chưa được thăm.

## 11. Chọn quy ước biểu diễn rỗng: những tiêu chí thực tế

| Tiêu chí | Tham chiếu null | Dựa vào size/cờ | Nút canh gác |
| --- | --- | --- | --- |
| **Bộ nhớ cố định** | Không cần nút giả | Có thể cần biến đếm/cờ | Thường thêm một nút hoặc một đối tượng đặc biệt |
| **Đơn giản hóa thao tác biên** | Thường cần nhánh riêng khi đầu/cuối rỗng | Tốt cho mảng, buffer, heap | Tốt cho cập nhật liên kết tại đầu/cuối |
| **Hỗ trợ dữ liệu null hợp lệ** | Có thể, nếu kiểm tra **tham chiếu của nút** chứ không kiểm tra giá trị | Có, dùng phạm vi **[0, size)** | Có, nếu sentinel phân biệt bằng **định danh/vị trí** |
| **Rủi ro thường gặp** | Dereference null, quên cập nhật head/tail | Sai lệch size, nhầm đầy/rỗng, truy cập slot chưa hợp lệ | Đếm nhầm sentinel, lặp vô hạn, phá liên kết vòng |
| **Ảnh hưởng đến Big-O** | Phụ thuộc thao tác và cấu trúc | Phụ thuộc thao tác và cấu trúc | Thường giảm nhánh kiểm tra, không đổi bậc tăng trưởng |

Đánh giá bộ nhớ nên tính cả **metadata**: con trỏ **head/tail**, độ dài **size**, dung lượng **capacity**, nút sentinel, cờ trạng thái bucket và các tham chiếu con. Chẳng hạn trong một linked list ngắn chỉ có một phần tử, thêm một sentinel có thể tạo tỷ lệ overhead đáng kể; với hàng triệu phần tử, overhead của **một** sentinel thường nhỏ so với tham chiếu trên từng nút.

Cũng cần hiểu **vòng đời đối tượng**. Sau khi xóa một nút, nếu vẫn giữ tham chiếu đến nó từ tail, biến tạm, chỉ mục phụ hoặc callback, nút có thể chưa được bộ thu gom rác giải phóng. Trong ngôn ngữ quản lý bộ nhớ thủ công, truy cập tham chiếu đến nút đã giải phóng có thể gây lỗi nghiêm trọng. Vì vậy cập nhật **bất biến liên kết** phải đi cùng chiến lược quản lý bộ nhớ phù hợp.

## 12. Các lỗi điển hình và cách phòng tránh

| Lỗi | Nguyên nhân | Biện pháp |
| --- | --- | --- |
| **pop** stack rỗng vẫn đọc **buffer[-1]** | Dùng chỉ số âm hoặc chỉ số cũ thay vì kiểm tra size | Kiểm tra **size > 0**; xác định rõ hành vi khi rỗng. |
| Xóa phần tử cuối của queue nhưng **tail** vẫn là nút cũ | Bỏ quên chuyển trạng thái về rỗng | Bảo đảm **size = 0 ⇒ tail = dummy/head thích hợp**. |
| Duyệt danh sách sentinel vòng không bao giờ dừng | Kiểm tra null thay vì kiểm tra về lại sentinel | Dừng bằng **current is sentinel**. |
| Đếm nút giả là dữ liệu | Duyệt từ chính sentinel và thêm cả giá trị giả | Duyệt từ **sentinel.next**, kết thúc tại sentinel/null theo đúng loại danh sách. |
| Tra cứu trả None bị hiểu là “không có khóa” | Miền giá trị cho phép None | Dùng **containsKey**, cờ found, kiểu Optional hai tầng hoặc sentinel riêng. |
| Xóa slot bảng băm địa chỉ mở rồi đổi thành EMPTY | Làm đứt chuỗi dò của các khóa phía sau | Dùng **DELETED** hoặc thuật toán xóa có khôi phục bất biến dò. |
| Cạnh trọng số 0 bị coi là không có cạnh | Lấy 0 làm dấu hiệu rỗng trong ma trận trọng số | Tách **has_edge** khỏi trọng số hoặc dùng kiểu Optional. |
| Queue vòng báo rỗng khi đã đầy | Dùng **head == tail** mà không giữ thêm size/cờ | Chọn nhất quán một quy ước đầy/rỗng. |
| Đọc nút NIL như nút mang khóa | Nhầm sentinel kỹ thuật với nút dữ liệu | Không duyệt NIL như phần tử, kiểm tra tham chiếu/định danh. |

## 13. Kiểm tra bất biến bằng các chuỗi thao tác ngắn

Không cần chạy chương trình trên hàng triệu mục mới thấy lỗi biểu diễn rỗng. Những **chuỗi thao tác rất ngắn** thường bộc lộ lỗi nhanh hơn:

~~~text
Trường hợp A (linked list/queue):
  khởi tạo rỗng -> thêm A -> xóa A -> thêm B -> lấy B
  Kiểm tra: head/tail/sentinel/size phải nhất quán ở mỗi bước.

Trường hợp B (stack/mảng):
  khởi tạo rỗng -> thêm None -> lấy None -> lấy lần nữa
  Kiểm tra: dữ liệu None hợp lệ, lượt lấy cuối xử lý underflow đúng.

Trường hợp C (hash table địa chỉ mở):
  chèn các khóa gây collision -> xóa khóa ở giữa đường dò
  -> tìm khóa ở cuối đường dò -> chèn khóa mới
  Kiểm tra: tìm không dừng nhầm tại tombstone, không tạo khóa trùng.

Trường hợp D (doubly linked list với sentinel vòng):
  rỗng -> chèn một nút -> xóa nút đó -> duyệt
  Kiểm tra: sentinel.next và sentinel.prev đều quay về sentinel.

Trường hợp E (đồ thị):
  không đỉnh -> thêm đỉnh A cô lập -> thêm cạnh A-B
  -> xóa cạnh -> xóa đỉnh
  Kiểm tra: phân biệt đỉnh không tồn tại, đỉnh cô lập và cạnh vắng mặt.
~~~

Khi viết kiểm thử, hãy xác minh cả **kết quả quan sát được** (thứ tự phần tử, giá trị trả về, lỗi khi rỗng) lẫn **bất biến nội bộ** (size, head/tail, liên kết hai chiều, trạng thái slot). Một kết quả “đúng” ở bước hiện tại chưa đủ nếu cấu trúc bị hỏng và chỉ lỗi ở lần thao tác tiếp theo.

### Câu hỏi tự kiểm tra

1. Một mảng có **size = 0, capacity = 16** có rỗng không? Có nhất thiết chưa sử dụng bộ nhớ không?
2. Vì sao việc lưu **None** như dữ liệu hợp lệ khiến cách kiểm tra “nút có value None nghĩa là rỗng” trở nên sai?
3. Trong queue có dummy head, phải làm gì với **tail** sau khi xóa phần tử dữ liệu cuối cùng?
4. Danh sách liên kết đôi dùng sentinel vòng có thể dùng **next = null** làm điều kiện dừng duyệt không?
5. Vì sao bảng băm địa chỉ mở phải phân biệt **DELETED** với **EMPTY**?
6. Đồ thị có ba đỉnh và không cạnh có phải đồ thị không có đỉnh không?
7. Nếu một cạnh có trọng số 0, ma trận dùng 0 để chỉ “không có cạnh” sẽ gây lỗi gì?
8. Nút canh gác có làm giảm độ phức tạp tìm kiếm theo giá trị từ O(n) xuống O(1) không?

**Ghi nhớ:** “Rỗng” là **một trạng thái logic**, còn null, size = 0, sentinel và tombstone là những **quy ước biểu diễn cụ thể** phục vụ các mục đích khác nhau. Thiết kế tốt phải xác định rõ **miền giá trị hợp lệ**, **bất biến khi chuyển từ rỗng sang có dữ liệu và ngược lại**, cùng **chi phí bộ nhớ và thao tác**. Một quy ước nhất quán giúp cấu trúc vừa đúng ở trường hợp biên vừa dễ phân tích, kiểm thử và mở rộng.
