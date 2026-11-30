# Danh sách đôi và liên kết hai chiều

## 1. Đặt vấn đề: vì sao một hướng liên kết chưa đủ?

Một ứng dụng nghe nhạc duy trì danh sách bài hát. Người dùng cần chuyển sang bài tiếp theo, quay lại bài trước, xóa bài đang phát và đưa một bài được chọn lên đầu hàng đợi. **Danh sách liên kết đơn (singly linked list)** cho phép đi tới nút tiếp theo, nhưng nếu chỉ có tham chiếu tới nút hiện tại, việc tìm nút đứng trước không đơn giản. **Danh sách liên kết đôi (doubly linked list)** giải quyết hạn chế đó bằng cách để mỗi nút giữ liên kết **tới cả nút trước và nút sau**.

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES**, người học xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; đồng thời phân tích **bất biến, thao tác và độ phức tạp thời gian, bộ nhớ** để chọn cấu trúc thích hợp. Bài học thuộc chương **Danh sách liên kết**, tập trung vào cách biểu diễn hai chiều, duy trì bất biến khi chèn/xóa và các giới hạn thực tế của cấu trúc này.

Sau bài này, bạn có thể:

1. Vẽ một danh sách đôi và giải thích vai trò của **head**, **tail**, **prev**, **next**.
2. Phát biểu, kiểm tra và bảo toàn các **bất biến liên kết hai chiều**.
3. Thực hiện chèn, xóa, đi xuôi, đi ngược và di chuyển một nút đã biết.
4. Giải thích chính xác vì sao chèn/xóa nút **đã có tham chiếu** thường O(1), nhưng **tìm nút** có thể O(n).
5. Xây dựng danh sách đôi với hai nút canh gác (*sentinel*) để giảm các nhánh xử lý biên.
6. Đánh giá chi phí bộ nhớ, hiệu năng thực tế và ứng dụng như LRU cache hoặc trình duyệt lịch sử.

## 2. Cấu tạo của một nút trong danh sách đôi

Một nút thường gồm ba thành phần logic:

| Trường | Vai trò |
| --- | --- |
| **value/data** | Dữ liệu mà nút lưu trữ |
| **prev** | Tham chiếu tới nút đứng ngay trước |
| **next** | Tham chiếu tới nút đứng ngay sau |

Ví dụ danh sách chứa ba giá trị A, B, C:

~~~text
       head                            tail
         |                               |
         v                               v
null <- [ A ] <----> [ B ] <----> [ C ] -> null
         prev  next    prev  next    prev  next
~~~

Theo quy ước danh sách đôi tuyến tính, **head.prev** là null, **tail.next** là null. Nếu danh sách rỗng, cả head và tail có thể bằng null. Nếu có đúng một nút, head và tail trỏ tới **cùng nút**.

Với nút B:

- **B.prev** trỏ tới A;
- **B.next** trỏ tới C;
- **A.next** trỏ tới B;
- **C.prev** trỏ tới B.

Sự tồn tại của hai hướng liên kết cho phép đi từ A sang C qua B, hoặc từ C quay về A cũng qua B. Tuy nhiên, **prev không tự động được duy trì**: khi đổi next, chương trình cũng phải sửa prev tương ứng.

### 2.1. So sánh danh sách đơn và danh sách đôi

| Đặc điểm | Singly linked list | Doubly linked list |
| --- | --- | --- |
| Tham chiếu trong mỗi nút | next | prev và next |
| Duyệt từ đầu tới cuối | Có | Có |
| Duyệt từ cuối về đầu | Không trực tiếp, nếu chỉ lưu next | Có, khi có tail |
| Chèn sau nút đã biết | O(1) | O(1) |
| Chèn trước nút đã biết | Thường cần tìm nút trước: O(n) | O(1) |
| Xóa nút đã biết | Thường cần nút trước, nếu không phải trường hợp đặc biệt | O(1) |
| Bộ nhớ mỗi nút | Ít tham chiếu hơn | Thêm một tham chiếu prev |
| Độ phức tạp khi cập nhật liên kết | Ít liên kết hơn | Phải đồng bộ cả hai chiều |

**Điều kiện quan trọng:** Bảng so sánh giả định đã giữ được tham chiếu trực tiếp tới nút tương ứng. Nếu thao tác yêu cầu xóa **giá trị X** nhưng chưa biết nút chứa X ở đâu, cả hai cấu trúc vẫn có thể phải **duyệt O(n)** để tìm.

## 3. Bất biến của danh sách liên kết hai chiều

**Bất biến (invariant)** là điều phải đúng trước và sau mọi thao tác công khai. Nếu bất biến bị phá, có thể duyệt lặp vô hạn, bỏ sót phần tử hoặc truy cập tham chiếu không hợp lệ.

Với danh sách đôi tuyến tính thông thường, hãy kiểm tra:

1. Nếu danh sách **rỗng**: head = null, tail = null, size = 0.
2. Nếu danh sách **không rỗng**: head.prev = null và tail.next = null.
3. Với mọi cặp nút kề nhau **A.next = B**, phải có **B.prev = A**.
4. Tương tự, khi **B.prev = A**, phải có **A.next = B** trong chuỗi nút hợp lệ.
5. Khi duyệt từ head tới tail, số nút thực phải bằng **size**, và mỗi nút thuộc đúng một vị trí trong danh sách.
6. Khi duyệt ngược từ tail tới head, thứ tự thu được phải là thứ tự **đảo ngược** của phép duyệt xuôi.
7. Các nút bị xóa không còn được nối trong danh sách; một nút không được đồng thời thuộc hai danh sách theo cùng hệ prev/next.

### 3.1. Bất biến có thể diễn đạt bằng công thức

Với nút x trong danh sách:

\[
x.next \ne null \Rightarrow x.next.prev = x
\]

và

\[
x.prev \ne null \Rightarrow x.prev.next = x.
\]

Đây là các điều kiện **cục bộ** trên mỗi nút. Chúng cần thiết nhưng chưa đủ để chứng minh mọi thứ đúng: một cấu trúc có thể chứa **chu trình không mong muốn**, chuỗi nút bị ngắt khỏi head hoặc size sai. Vì vậy khi kiểm tra toàn bộ cấu trúc còn phải theo dõi điểm đầu, điểm cuối và số nút đến được.

### 3.2. Hình dung một liên kết bị hỏng

~~~text
Đúng:
[ A ] --next--> [ B ] --next--> [ C ]
[ A ] <--prev-- [ B ] <--prev-- [ C ]

Sai:
A.next = B, B.next = C, nhưng C.prev = A.

Duyệt xuôi A -> B -> C vẫn có thể trông đúng;
duyệt ngược C -> A đã bỏ qua B.
~~~

Lỗi này dễ bị che khuất nếu chỉ viết kiểm thử cho chiều **next**. Hãy luôn thử cả hai hướng và các trường hợp biên.

## 4. Truy cập và duyệt hai chiều

Với tham chiếu tới head, duyệt xuôi bắt đầu tại head rồi theo next đến null. Với tail, duyệt ngược bắt đầu ở tail rồi theo prev đến null.

~~~text
Duyệt xuôi:   A -> B -> C -> D
Duyệt ngược:  D -> C -> B -> A
~~~

Giả sử có n nút:

- Duyệt **toàn bộ** từ đầu hoặc từ cuối đều cần O(n) thời gian.
- Chuyển từ **nút đã biết** sang nút kế hoặc nút trước là O(1).
- Truy cập **nút thứ i** không phải O(1) như mảng: phải đi theo liên kết. Nếu có head và tail, có thể chọn đầu gần hơn, nhưng độ phức tạp xấu nhất vẫn là **O(n)**.
- Tìm nút theo **giá trị** trong danh sách không có chỉ mục phụ vẫn là O(n) trong trường hợp xấu nhất.

Ví dụ, nếu n = 1000 và muốn nút chỉ số 990, có thể bắt đầu từ tail rồi lùi 9 bước khi giữ tail. Cách này có thể giảm số bước thực tế nhưng không đổi bậc tiệm cận: khi cần nút giữa danh sách vẫn phải đi O(n) bước.

**Phân biệt:** Một danh sách đôi không phải cấu trúc hỗ trợ **truy cập ngẫu nhiên** nhanh, dù có hai hướng liên kết.

## 5. Chèn nút: phải sửa bốn kết nối liên quan

Giả sử muốn chèn nút X **giữa A và B**, với điều kiện ban đầu **A.next = B** và **B.prev = A**.

~~~text
Trước:  [ A ] <----------> [ B ]

Sau:    [ A ] <--> [ X ] <--> [ B ]
~~~

Đặc tả thao tác:

- **Tiền điều kiện:** A và B là hai nút kề nhau của cùng danh sách; X là nút mới chưa thuộc danh sách.
- **Hậu điều kiện:** X đứng ngay sau A và trước B; thứ tự các nút cũ không đổi; size tăng 1.
- **Bất biến:** A.next = X; X.prev = A; X.next = B; B.prev = X.

Một trình tự sửa liên kết trực quan là:

~~~text
1. X.prev = A
2. X.next = B
3. A.next = X
4. B.prev = X
5. size = size + 1
~~~

Chỉ cần một số phép gán tham chiếu cố định, nên **chèn giữa hai nút đã biết là O(1)**, không phụ thuộc n. Tuy nhiên, để có được A/B nếu bài toán chỉ cung cấp một chỉ số hoặc giá trị, có thể đã tốn O(n) để tìm vị trí.

### 5.1. Chèn sau một nút đã biết

Cho con trỏ x trỏ tới nút đang tồn tại và cần chèn y ngay sau x:

~~~text
right  = x.next
y.prev = x
y.next = right
x.next = y
if right != null:
    right.prev = y
else:
    tail = y
size = size + 1
~~~

Trường hợp **x là tail** cần cập nhật tail. Nếu dùng danh sách tuyến tính không có sentinel, phải xử lý right = null riêng.

### 5.2. Chèn trước một nút đã biết

Cho con trỏ x trỏ tới nút đang tồn tại và cần chèn y ngay trước x:

~~~text
left   = x.prev
y.next = x
y.prev = left
x.prev = y
if left != null:
    left.next = y
else:
    head = y
size = size + 1
~~~

Nhờ **prev**, không cần duyệt từ head để tìm nút đứng trước x. Đây là lợi ích chính của danh sách đôi.

### 5.3. Chèn đầu và chèn cuối

Nếu đã có head và tail, chèn đầu và chèn cuối đều có thể O(1):

- **Chèn đầu:** nối nút mới với head hiện tại, rồi đổi head.
- **Chèn cuối:** nối nút mới với tail hiện tại, rồi đổi tail.

Nhưng danh sách rỗng cần được xử lý: nút mới phải đồng thời trở thành **head và tail**. Đây là nơi dễ quên cập nhật một trong hai đầu, khiến danh sách có size = 1 nhưng không thể duyệt ngược.

## 6. Xóa nút đã biết: O(1) nhờ prev và next

Giả sử muốn xóa nút X đứng giữa A và B:

~~~text
Trước:  [ A ] <--> [ X ] <--> [ B ]

Sau:    [ A ] <------------> [ B ]
             [ X ] (đã tách)
~~~

Đặc tả:

- **Tiền điều kiện:** X là nút dữ liệu hiện đang thuộc danh sách.
- **Hậu điều kiện:** X không còn xuất hiện khi duyệt; A và B trở thành hai nút kề nhau; size giảm 1.
- **Bất biến:** A.next = B và B.prev = A; đầu và cuối được cập nhật khi cần.

Với các nút trung gian:

~~~text
left  = X.prev
right = X.next
left.next = right
right.prev = left
X.prev = null
X.next = null
size = size - 1
~~~

Xóa nút giữa bằng bốn thay đổi liên kết chính và giảm size là O(1). Nhưng khi X là head hoặc tail trong danh sách **không có sentinel**, một phía có thể là null và phải được xử lý tương ứng. Khi xóa nút duy nhất, cả **head lẫn tail** đều trở thành null.

### 6.1. Vì sao xóa theo giá trị không luôn O(1)?

Hai yêu cầu sau **khác nhau**:

1. “Xóa **nút X mà tôi đang giữ tham chiếu**”: có thể O(1).
2. “Xóa **nút đầu tiên chứa giá trị v**”: phải tìm v, có thể O(n), sau đó mới tách nút O(1).

Do đó toàn thao tác xóa theo giá trị là **O(n) xấu nhất**, nếu không có cấu trúc chỉ mục khác như hash map từ khóa tới nút.

### 6.2. Xử lý nút sau khi tách

Khi xóa xong, nên cắt các liên kết prev/next của X nếu cách quản lý bộ nhớ và hợp đồng API phù hợp. Điều này giúp:

- Tránh để nút cũ tiếp tục trỏ tới các nút khác và gây hiểu nhầm rằng nó vẫn trong danh sách.
- Làm rõ **trạng thái nút đã tách**, hỗ trợ kiểm tra khi vô tình xóa lần hai.
- Với ngôn ngữ quản lý bộ nhớ tự động, tránh giữ các tham chiếu không cần thiết.

Trong C/C++, việc giải phóng vùng nhớ, quyền sở hữu và tính hợp lệ của con trỏ phải được thiết kế riêng; việc đổi prev/next **không tự động giải phóng** nút.

## 7. Các trường hợp biên phải được kiểm tra

| Tình huống | Điều phải đúng sau thao tác |
| --- | --- |
| Chèn vào danh sách rỗng | Head và tail cùng trỏ tới nút mới; prev/next rỗng |
| Chèn trước head | Head đổi sang nút mới; head cũ có prev trỏ nút mới |
| Chèn sau tail | Tail đổi sang nút mới; tail cũ có next trỏ nút mới |
| Xóa nút giữa | Hai láng giềng trỏ trực tiếp tới nhau theo cả hai chiều |
| Xóa head khi còn nút khác | Head mới có prev = null |
| Xóa tail khi còn nút khác | Tail mới có next = null |
| Xóa nút duy nhất | Head = tail = null; size = 0 |
| Xóa trên danh sách rỗng | Trả lỗi/giá trị báo không có phần tử theo giao diện, không truy cập null |
| Xóa nút đã tách | Phải từ chối hoặc xử lý có chủ đích; không giảm size lần nữa |
| Đưa nút sang danh sách khác | Phải tháo khỏi danh sách cũ trước, tránh một nút thuộc hai chuỗi |

Một số lỗi chỉ xuất hiện với danh sách có **đúng một phần tử** hoặc khi chèn/xóa ở **biên**. Vì vậy không đủ nếu chỉ kiểm tra chèn/xóa ở giữa một danh sách dài.

## 8. Sentinel: giảm xử lý đặc biệt cho đầu và cuối

Một cách triển khai phổ biến là sử dụng **hai nút canh gác (sentinel)**: nút **HEAD** đứng trước mọi nút dữ liệu và nút **TAIL** đứng sau mọi nút dữ liệu. Hai sentinel **không được tính vào size** và không xuất hiện trong kết quả duyệt.

~~~text
Danh sách rỗng:
[HEAD] <----------------> [TAIL]
  next -------------------> |
  | <------------------- prev

Có các giá trị A, B, C:
[HEAD] <--> [A] <--> [B] <--> [C] <--> [TAIL]
~~~

Với hai sentinel, **mỗi nút dữ liệu đều có hai láng giềng** theo nghĩa liên kết: có thể là sentinel ở một hoặc hai phía. Do đó:

- **Thêm đầu** là chèn giữa HEAD và HEAD.next.
- **Thêm cuối** là chèn giữa TAIL.prev và TAIL.
- **Xóa một nút dữ liệu bất kỳ** luôn nối hai láng giềng của nó.
- Danh sách rỗng vẫn có liên kết HEAD.next = TAIL và TAIL.prev = HEAD.

Điều này giảm số nhánh **if head is null** hoặc **if node is tail** trong logic chèn/xóa. Đổi lại, cần thêm hai nút canh gác và phải bảo đảm **không trả sentinel như dữ liệu**.

### 8.1. Bất biến của cách cài đặt hai sentinel

| Bất biến | Ý nghĩa |
| --- | --- |
| HEAD.prev = null, TAIL.next = null | Hai biên ngoài không nối tới dữ liệu khác |
| HEAD.next.prev = HEAD | Liên kết ngay sau HEAD đúng chiều ngược |
| TAIL.prev.next = TAIL | Liên kết ngay trước TAIL đúng chiều xuôi |
| Với mọi nút dữ liệu x, x.prev.next = x và x.next.prev = x | Hai chiều khớp nhau |
| size bằng số nút đi từ HEAD.next đến trước TAIL | Số lượng phản ánh trạng thái thực |
| Khi size = 0, HEAD.next = TAIL và TAIL.prev = HEAD | Không cần dùng null để biểu diễn danh sách rỗng ở bên trong |

Một biến thể khác là **một sentinel vòng tròn**, trong đó sentinel.next và sentinel.prev đều trỏ lại sentinel khi rỗng. Cách đó cũng loại bỏ nhiều nhánh biên, nhưng phải nhớ điều kiện dừng **đến lại sentinel**, không phải đến null. Bài này dùng **hai sentinel tuyến tính** để các bước liên kết dễ quan sát.

## 9. Cài đặt Python: danh sách đôi với hai sentinel

Ví dụ sau cài đặt các phép **thêm đầu, thêm cuối, chèn trước/sau nút, xóa nút, lấy đầu/cuối, di chuyển nút lên đầu**, cùng duyệt hai chiều. Để ngăn một nút bị đưa vào nhiều danh sách hoặc bị xóa hai lần, mỗi nút có thuộc tính **owner** trỏ tới danh sách hiện tại khi nó đang được liên kết.

~~~python
class Node:
    __slots__ = ("value", "prev", "next", "owner")

    def __init__(self, value=None):
        self.value = value
        self.prev = None
        self.next = None
        self.owner = None


class DoublyLinkedList:
    def __init__(self):
        self._head = Node()          # Sentinel đầu
        self._tail = Node()          # Sentinel cuối
        self._head.next = self._tail
        self._tail.prev = self._head
        self._head.owner = self
        self._tail.owner = self
        self._size = 0

    def __len__(self):
        return self._size

    def _require_data_node(self, node):
        if (not isinstance(node, Node)
                or node.owner is not self
                or node is self._head
                or node is self._tail):
            raise ValueError("nút không thuộc danh sách này")

    def _link_between(self, node, left, right):
        # Nút mới phải ở trạng thái tách rời.
        if node.owner is not None:
            raise ValueError("nút đã thuộc một danh sách")
        assert left.next is right and right.prev is left

        node.prev = left
        node.next = right
        node.owner = self
        left.next = node
        right.prev = node
        self._size += 1

    def _unlink(self, node):
        self._require_data_node(node)
        left, right = node.prev, node.next
        left.next = right
        right.prev = left

        node.prev = None
        node.next = None
        node.owner = None
        self._size -= 1

    def prepend(self, value):
        node = Node(value)
        self._link_between(node, self._head, self._head.next)
        return node

    def append(self, value):
        node = Node(value)
        self._link_between(node, self._tail.prev, self._tail)
        return node

    def insert_before(self, ref, value):
        self._require_data_node(ref)
        node = Node(value)
        self._link_between(node, ref.prev, ref)
        return node

    def insert_after(self, ref, value):
        self._require_data_node(ref)
        node = Node(value)
        self._link_between(node, ref, ref.next)
        return node

    def remove(self, node):
        self._require_data_node(node)
        value = node.value
        self._unlink(node)
        return value

    def pop_front(self):
        if self._size == 0:
            raise IndexError("danh sách rỗng")
        return self.remove(self._head.next)

    def pop_back(self):
        if self._size == 0:
            raise IndexError("danh sách rỗng")
        return self.remove(self._tail.prev)

    def move_to_front(self, node):
        self._require_data_node(node)
        if node.prev is self._head:
            return
        # Tách nút cũ rồi tái liên kết chính nút ấy.
        self._unlink(node)
        self._link_between(node, self._head, self._head.next)

    def find_first(self, value):
        current = self._head.next
        while current is not self._tail:
            if current.value == value:
                return current
            current = current.next
        return None

    def __iter__(self):
        current = self._head.next
        while current is not self._tail:
            yield current.value
            current = current.next

    def __reversed__(self):
        current = self._tail.prev
        while current is not self._head:
            yield current.value
            current = current.prev
~~~

### 9.1. Vì sao các helper trên giúp bảo toàn bất biến?

- **_link_between** tập trung toàn bộ việc nối nút mới vào giữa hai nút đang kề nhau; tránh viết lại bốn phép gán ở nhiều nhánh.
- **_unlink** tập trung toàn bộ việc tháo nút; sau khi tháo, owner và hai liên kết của nút trở về None.
- **_require_data_node** kiểm tra đúng danh sách và loại trừ sentinel; không cho xóa hoặc chèn trực tiếp dựa vào nút của danh sách khác.
- **prepend, append, insert_before, insert_after** đều dùng cùng một phép liên kết cơ bản.
- **move_to_front** chuyển chính đối tượng nút đang có, thay vì tạo nút mới; những nơi đang giữ tham chiếu tới nút đó vẫn giữ được định danh nút.

Để mã ngắn và dễ học, ví dụ dùng **assert** kiểm tra giả định nội bộ và chưa xây giao diện cho nhiều luồng đồng thời. Trong phần mềm thư viện công khai, có thể cần kiểm tra lỗi rõ ràng hơn, quy định cách xử lý ngoại lệ và không cho mã ngoài trực tiếp sửa các thuộc tính prev/next/owner. Việc đặt dấu gạch dưới ở tên trường Python chỉ là quy ước về mức riêng tư, **không phải cơ chế bảo vệ tuyệt đối**.

### 9.2. Thử các thao tác và duyệt hai chiều

~~~python
items = DoublyLinkedList()
assert list(items) == []
assert len(items) == 0

a = items.append("A")          # [A]
b = items.append("B")          # [A, B]
c = items.prepend("C")         # [C, A, B]
x = items.insert_after(a, "X") # [C, A, X, B]
y = items.insert_before(b, "Y")# [C, A, X, Y, B]

assert list(items) == ["C", "A", "X", "Y", "B"]
assert list(reversed(items)) == ["B", "Y", "X", "A", "C"]
assert len(items) == 5

assert items.remove(x) == "X"  # [C, A, Y, B]
items.move_to_front(b)        # [B, C, A, Y]
assert list(items) == ["B", "C", "A", "Y"]
assert items.pop_back() == "Y"
assert items.pop_front() == "B"
assert list(items) == ["C", "A"]
assert list(reversed(items)) == ["A", "C"]
assert items.find_first("A") is a

# x đã bị tách, nên không được xóa thêm lần nữa:
try:
    items.remove(x)
except ValueError:
    pass
else:
    raise AssertionError("phải từ chối nút đã xóa")
~~~

**Kỳ vọng quan trọng:** Tham chiếu **a** vẫn đại diện cho đúng nút A sau những thao tác không xóa A. Kết quả của reversed luôn là đảo ngược của list(items); size phản ánh đúng số nút dữ liệu, không tính sentinel.

### 9.3. Hàm kiểm tra bất biến để dùng khi phát triển

Trong bài tập, có thể bổ sung phương thức sau vào lớp **DoublyLinkedList** để phát hiện nhiều lỗi liên kết và sai size:

~~~python
def validate(self):
    assert self._head.prev is None
    assert self._tail.next is None

    # Duyệt xuôi và kiểm tra liên kết ngược.
    current = self._head
    count_forward = 0
    while current is not self._tail:
        nxt = current.next
        assert nxt is not None
        assert nxt.prev is current
        current = nxt
        if current is not self._tail:
            assert current.owner is self
            count_forward += 1
            assert count_forward <= self._size

    # Duyệt ngược và kiểm tra liên kết xuôi.
    current = self._tail
    count_backward = 0
    while current is not self._head:
        previous = current.prev
        assert previous is not None
        assert previous.next is current
        current = previous
        if current is not self._head:
            assert current.owner is self
            count_backward += 1
            assert count_backward <= self._size

    assert count_forward == count_backward == self._size
~~~

Đây là **mã phương thức** để chèn vào định nghĩa lớp, không phải hàm độc lập chạy với đối tượng tự do. Nó duyệt toàn danh sách nên mất **O(n)** thời gian, thích hợp cho kiểm tra trong lúc phát triển hoặc chạy kiểm thử, **không cần gọi sau từng thao tác trong đường chạy nhạy hiệu năng**.

Hàm kiểm tra dựa trên một số giả định về các nút đầu/cuối và đường đi liên kết. Với mã có thể bị sửa trái phép từ ngoài hoặc dữ liệu bộ nhớ hỏng, có thể cần cơ chế phát hiện chu trình/tính hợp lệ mạnh hơn. Không nên xem assert là thay thế cho kiểm tra đầu vào của API.

## 10. Bảng độ phức tạp: tính cả bước tìm vị trí

Với n nút và hai sentinel, giả sử tạo/hủy một nút và gán tham chiếu là O(1):

| Thao tác | Thời gian | Điều kiện |
| --- | --- | --- |
| Xem phần tử đầu/cuối | O(1) | Có head/tail; danh sách không rỗng |
| Chèn đầu hoặc cuối | O(1) | Có con trỏ trực tiếp tới sentinel/đầu/cuối |
| Xóa đầu hoặc cuối | O(1) | Danh sách không rỗng |
| Chèn trước/sau nút đã biết | O(1) | Có tham chiếu hợp lệ tới nút trong danh sách |
| Xóa nút đã biết | O(1) | Có tham chiếu hợp lệ; chưa bị xóa |
| Di chuyển nút đã biết tới đầu/cuối | O(1) | Chỉ cần tháo và nối lại |
| Đi tới nút tiếp theo hoặc trước đó | O(1) | Đã có nút hiện tại |
| Tìm nút theo giá trị | O(n) xấu nhất | Không có chỉ mục phụ |
| Lấy nút thứ i | O(n) xấu nhất | Đi từ đầu hoặc cuối theo liên kết |
| Chèn/xóa theo chỉ số | O(n) xấu nhất | Thường phải tìm vị trí trước |
| Duyệt toàn bộ theo một chiều | O(n) | Mỗi nút được thăm một lần |
| Bộ nhớ chứa n nút | O(n) | Mỗi nút thêm tham chiếu prev, next và metadata |

Những kết luận O(1) chỉ nói về **công việc cấu trúc liên kết khi có vị trí**. Nếu cần tạo một bản sao sâu của giá trị lớn, cập nhật chỉ mục ngoài, hoặc so sánh khóa dài, tổng chi phí thực tế còn bao gồm phần công việc đó.

### 10.1. Tại sao có hai hướng không làm tìm kiếm nhanh thành O(log n)?

Với mảng, truy cập theo chỉ số O(1) vì vị trí ô dữ liệu có thể tính trực tiếp. Với danh sách đôi, dù có prev và next, muốn tới nút bất kỳ vẫn phải **theo từng liên kết**. Không có quy tắc như cây tìm kiếm cân bằng cho phép loại bỏ nửa tập ứng viên sau mỗi lần so sánh. Do đó, một danh sách đôi **không tự có binary search O(log n)** theo cách của mảng hoặc BST.

### 10.2. Bộ nhớ phụ của thao tác và bộ nhớ của cấu trúc

Phép nối/tách nút đã biết thường chỉ giữ vài tham chiếu tạm: **O(1) bộ nhớ phụ**. Duyệt xuôi bằng một biến current cũng chỉ dùng O(1) bộ nhớ phụ. Nếu tạo danh sách kết quả chứa mọi giá trị khi duyệt, **kết quả đầu ra** cần O(n) bộ nhớ. Cấu trúc lưu n nút có O(n) bộ nhớ và **chi phí tham chiếu trên từng nút** cao hơn singly linked list.

## 11. Ứng dụng kinh điển: LRU cache

**LRU (Least Recently Used)** là chính sách khi cache đầy sẽ loại bỏ mục **lâu nhất chưa được dùng**. Ta cần thao tác:

1. Tìm nhanh một mục theo key.
2. Khi đọc/ghi mục đó, chuyển nó lên đầu danh sách **mới dùng gần đây nhất**.
3. Khi cache vượt sức chứa, xóa nút cuối danh sách là mục **lâu nhất**.

Nếu chỉ dùng danh sách đôi, bước tìm mục theo khóa vẫn là O(n). Giải pháp thường phối hợp:

- **Hash map:** ánh xạ key tới **tham chiếu nút** đang ở danh sách; tra cứu kỳ vọng O(1).
- **Doubly linked list:** cho phép xóa/di chuyển nút đã biết trong O(1), thêm đầu và lấy cuối trong O(1).

~~~mermaid
flowchart LR
    K["Tra cứu key"] --> H["Hash map: key → node"]
    H --> D["Nút trong doubly linked list"]
    D --> M["Di chuyển lên đầu: mới dùng nhất"]
    E["Cache đầy"] --> T["Tháo nút cuối: ít dùng gần đây nhất"]
    T --> R["Xóa key tương ứng khỏi hash map"]
~~~

### 11.1. Mã minh họa LRU dùng lớp ở mục 9

~~~python
class LRUCache:
    def __init__(self, capacity):
        if not isinstance(capacity, int) or capacity < 0:
            raise ValueError("capacity phải không âm")
        self.capacity = capacity
        self.order = DoublyLinkedList()  # Đầu: mới dùng nhất
        self.by_key = {}                 # key -> Node

    def get(self, key, default=None):
        node = self.by_key.get(key)
        if node is None:
            return default
        self.order.move_to_front(node)
        return node.value[1]            # (key, value)

    def put(self, key, value):
        if self.capacity == 0:
            return

        if key in self.by_key:
            node = self.by_key[key]
            node.value = (key, value)   # Sửa value, không sửa key
            self.order.move_to_front(node)
            return

        node = self.order.prepend((key, value))
        self.by_key[key] = node
        if len(self.order) > self.capacity:
            old_key, _ = self.order.pop_back()
            del self.by_key[old_key]


cache = LRUCache(2)
cache.put("A", 10)                # [A]
cache.put("B", 20)                # [B, A]
assert cache.get("A") == 10      # [A, B]
cache.put("C", 30)                # [C, A], loại B
assert cache.get("B") is None
assert cache.get("C") == 30
~~~

Ở đây **đầu danh sách** đại diện cho mục dùng gần đây nhất; **cuối danh sách** là mục sẽ bị loại khi quá dung lượng. Với giả định các key có hash/equality đúng và thao tác hash map kỳ vọng O(1), **get/put đạt O(1) kỳ vọng** theo số mục cache, bởi tất cả thao tác liên kết đều O(1).

**Bất biến của LRU:** Mỗi key trong by_key phải có đúng một nút dữ liệu trong order; số nút bằng số entry; thứ tự trong danh sách phản ánh thứ tự dùng gần đây; capacity được giữ sau mỗi lần put. Nếu bỏ quên cập nhật hash map khi xóa nút cuối, map có thể giữ **tham chiếu tới nút không còn trong danh sách**. Đây là lỗi kết hợp cấu trúc, không chỉ lỗi linked list.

### 11.2. Những giới hạn của ví dụ

Ví dụ ưu tiên minh họa cấu trúc, chưa xử lý nhiều luồng đồng thời, chính sách TTL, lưu bền hoặc phát sinh lỗi từ hash/so sánh khóa. Mặc định **get** trả None cho key không có, nên nếu value hợp lệ cũng có thể là None, người gọi cần quy ước rõ về cách phân biệt cache miss (ví dụ dùng đối tượng sentinel riêng).

## 12. Cân nhắc với mảng động và các kiểu container có sẵn

| Tải công việc | Mảng động | Danh sách đơn | Danh sách đôi |
| --- | --- | --- | --- |
| Truy cập phần tử theo chỉ số nhiều | Thường phù hợp: O(1) | O(n) | O(n) |
| Duyệt tuần tự với dữ liệu lớn | Tính cục bộ bộ nhớ thường tốt | Có thể nhảy giữa các nút | Có thể nhảy giữa các nút |
| Thêm cuối thường xuyên | O(1) khấu hao | O(1) nếu có tail | O(1) nếu có tail |
| Xóa nút giữa khi đã có nút | Thường O(n) phải dịch phần tử | Cần nút trước | O(1) |
| Chèn trước nút đã biết | Thường phải dịch | Cần tìm nút trước | O(1) |
| Duyệt hai chiều | Có bằng chỉ số | Không trực tiếp với next đơn | Có bằng prev/next |
| Bộ nhớ trên mỗi phần tử | Thường ít overhead hơn | Thêm next | Thêm prev và next |

### 12.1. O(1) không đồng nghĩa luôn chạy nhanh hơn

Mảng động thường có các phần tử lưu gần nhau, thuận lợi cho **cache CPU** và dự đoán truy cập tuần tự. Danh sách đôi lưu các nút rời rạc, phải đọc prev/next và có thể phát sinh chi phí cấp phát riêng từng nút. Vì thế, **dù chèn/xóa nút đã biết là O(1)**, một chương trình dùng danh sách đôi có thể chạy chậm hơn vector trên dữ liệu thật nếu phần lớn thời gian là duyệt hoặc tìm.

Ngược lại, khi ứng dụng đã giữ **tham chiếu tới nút** và phải liên tục đưa nút giữa ra khỏi danh sách rồi chèn lại, danh sách đôi có thể giúp tránh O(n) lượt dịch phần tử của mảng. Cần so sánh dựa trên **tần suất thao tác** và đo lường, không chỉ một ô trong bảng Big-O.

### 12.2. Thư viện chuẩn có thể đã có giải pháp phù hợp

- **C++ std::list:** container danh sách đôi; có iterator hai chiều, thao tác insert/erase tại iterator hợp lệ, và **splice** để chuyển nút mà không sao chép toàn bộ phần tử trong những trường hợp được hỗ trợ. **Không** có truy cập ngẫu nhiên O(1) bằng toán tử chỉ số.
- **Java LinkedList:** hiện thực các giao diện List và Deque; có thêm/xóa ở hai đầu, nhưng lấy phần tử theo chỉ số vẫn phải đi theo liên kết, không O(1).
- **Python collections.deque:** rất phù hợp cho thêm/xóa ở hai đầu; tuy nhiên không nên đồng nhất giao diện hay chi tiết cài đặt của deque với một danh sách đôi có thể chèn/xóa **một nút bất kỳ qua tham chiếu**.

Nhiều bài toán hàng đợi/stack chỉ cần thao tác hai đầu, không cần trực tiếp quản lý nút prev/next; trong trường hợp đó, dùng **deque** hoặc container có sẵn thường đơn giản và dễ bảo trì hơn viết linked list thủ công.

## 13. Quyền sở hữu nút và an toàn bộ nhớ

### 13.1. Nút đã xóa và tham chiếu còn tồn tại

Trong Python, xóa một nút khỏi danh sách không làm biến **a** đang giữ tham chiếu đến đối tượng nút đó tự biến mất. Lớp ở mục 9 đặt **owner = None** và cắt prev/next để đánh dấu nó đã bị tách. Nếu người gọi cố xóa lại, API phải từ chối.

Trong C/C++, nếu đã **giải phóng nút**, mọi con trỏ hoặc iterator trỏ vào vùng đó có thể trở thành **dangling**. Dùng chúng để truy cập là nguy hiểm. Những thuật toán sử dụng con trỏ phải xác định rõ **ai chịu trách nhiệm giải phóng** và **khi nào một tham chiếu hết hiệu lực**.

### 13.2. Quyền sở hữu khác liên kết điều hướng

**prev/next** chỉ mô tả đường đi trong danh sách; chúng **không nhất thiết là quan hệ sở hữu bộ nhớ**. Trong C++, có thể dùng container chuẩn để tránh quản lý nút thủ công, hoặc thiết kế ownership bằng RAII và các con trỏ sở hữu/không sở hữu phù hợp. Nếu tùy tiện để cả prev và next đều là tham chiếu sở hữu mạnh trong mô hình có đếm tham chiếu, có nguy cơ tạo **chu trình sở hữu** khiến bộ nhớ không được thu hồi.

Trong hệ thống cần độ ổn định địa chỉ, cũng phải phân biệt:

- Thêm/xóa **nút khác** thường không làm di chuyển các nút hiện hữu trong danh sách đôi cài bằng nút rời.
- Nhưng xóa **chính nút** sẽ làm tham chiếu tới nút ấy không còn hợp lệ về mặt logic, hoặc vô hiệu sau khi giải phóng.
- Một thư viện có thể đặt ra các quy tắc iterator cụ thể; cần tuân theo API thay vì tự suy mọi iterator đều tồn tại vĩnh viễn.

### 13.3. Tránh sửa danh sách đồng thời không đồng bộ

Các phép nối/tách nút gồm **nhiều phép gán**. Chúng không mặc nhiên là một giao dịch nguyên tử. Nếu hai luồng cùng sửa prev/next mà không đồng bộ, một luồng có thể quan sát trạng thái liên kết **đang cập nhật dở** hoặc ghi đè thay đổi của luồng khác.

Trong môi trường đồng thời, cần khóa hoặc cơ chế đồng bộ đúng thiết kế; ví dụ Python này không tuyên bố thread-safe. Cũng không nên sửa cấu trúc trong khi đang duyệt bằng iterator thường trừ khi giao diện định nghĩa rõ cách làm; có thể bị bỏ sót nút, lặp lại hoặc sử dụng nút đã tách.

## 14. Các lỗi cài đặt phổ biến và cách phát hiện

**Lỗi 1 — Chỉ sửa next, quên prev.** Duyệt xuôi có thể đúng nhưng duyệt ngược sai. **Khắc phục:** gom thao tác nối vào helper, kiểm tra tính hai chiều.

**Lỗi 2 — Quên cập nhật head hoặc tail.** Xóa đầu/cuối có thể để lại con trỏ trỏ tới nút cũ. **Khắc phục:** có kiểm thử riêng cho danh sách rỗng, một nút và nút biên; cân nhắc sentinel.

**Lỗi 3 — Giảm size hai lần hoặc xóa lại nút đã xóa.** **Khắc phục:** đánh dấu nút đã tách, kiểm tra quyền sở hữu trước khi xóa.

**Lỗi 4 — Đưa một nút vào hai danh sách cùng lúc.** Mỗi nút chỉ có một cặp prev/next nên việc chèn lại mà không tháo khỏi danh sách cũ phá cấu trúc cũ. **Khắc phục:** dùng ownership/handle và quy trình chuyển nút rõ ràng.

**Lỗi 5 — Nhầm “xóa nút đã biết O(1)” với “xóa giá trị bất kỳ O(1)”.** **Khắc phục:** tách thời gian tìm vị trí O(n) khỏi thời gian nối liên kết O(1); nếu lookup thường xuyên, cân nhắc thêm hash map.

**Lỗi 6 — Duyệt tới null trong danh sách vòng có sentinel.** Có thể lặp vô hạn. **Khắc phục:** chọn một quy ước và dùng đúng điều kiện dừng; với hai sentinel ở ví dụ, dừng ở **_tail** hoặc **_head** tương ứng.

**Lỗi 7 — Không kiểm tra iterator/tham chiếu sau khi xóa.** **Khắc phục:** đặc tả rõ thời điểm một nút không còn thuộc danh sách và không tiếp tục dùng handle để sửa cấu trúc.

**Lỗi 8 — Đánh giá sai bộ nhớ.** Chỉ đếm dữ liệu value nhưng quên tham chiếu prev/next, metadata đối tượng và overhead cấp phát. **Khắc phục:** phân tích cả bộ nhớ lưu trữ và số lần truy cập bộ nhớ khi duyệt.

## 15. Mini project: lịch sử bài hát có nút đang phát

**Bối cảnh:** Một trình phát nhạc giữ danh sách bài hát theo thứ tự phát, có tham chiếu tới nút đang phát. Người dùng cần:

1. Chuyển tới bài tiếp theo hoặc quay về bài trước.
2. Chèn một bài ngay sau bài đang phát.
3. Xóa một bài đã chọn khi giao diện đang giữ tham chiếu tới nút.
4. Đưa một bài đã biết lên đầu danh sách.
5. Liệt kê thứ tự xuôi và ngược.

### 15.1. Đặc tả

- Mỗi bài hát có ID và dữ liệu hiển thị; một ID có thể xuất hiện nhiều lần trong playlist nếu nghiệp vụ cho phép.
- Một nút lưu **một lần xuất hiện** của bài hát trong danh sách; hai nút khác nhau có thể cùng ID nếu playlist cho phép trùng.
- Current là tham chiếu tới nút dữ liệu đang phát hoặc None khi danh sách rỗng.
- Khi current bị xóa, cần chọn chính sách rõ: chuyển sang nút sau, nếu không có thì nút trước, cuối cùng None.

### 15.2. Lộ trình triển khai

**Bước 1:** Dùng lớp DoublyLinkedList từ mục 9. Thêm phương thức xem **nút kế** và **nút trước** theo tham chiếu hợp lệ, nhưng không trả sentinel cho bên ngoài.

**Bước 2:** Thêm chức năng chèn bài sau current bằng **insert_after**. Nếu playlist rỗng, chèn bằng **append** rồi đặt current vào nút vừa tạo.

**Bước 3:** Viết xóa bài được chọn. Trước khi gọi **remove**, xác định vị trí current mới nếu nút cần xóa chính là current. Tránh đọc prev/next từ nút **sau khi đã bị tách**.

**Bước 4:** Cho phép **move_to_front** mà không thay đổi đối tượng nút. Kiểm tra khi nút đã ở đầu: kết quả không đổi.

**Bước 5:** Kiểm tra số nút, thứ tự xuôi/ngược và bất biến sau chuỗi thao tác có xen kẽ chèn/xóa/di chuyển.

**Phân tích:** Chuyển tới bài tiếp/ trước khi đã có current là O(1). Chèn sau current và xóa nút đã chọn qua tham chiếu cũng O(1). Nếu người dùng nhập **ID** để tìm bài, bước tra cứu trong playlist thường O(n), trừ khi bạn duy trì chỉ mục bổ sung và xử lý chính xác trường hợp ID trùng.

## 16. Bài tập thực hành có gợi ý

### Bài 1 — Hoàn thành liên kết

Có A.next = B, B.prev = A và muốn đưa X vào giữa A và B. Hãy ghi đủ các phép gán làm cho liên kết hai chiều hợp lệ. Nếu chỉ đặt A.next = X mà quên B.prev = X, duyệt ngược sẽ có vấn đề gì?

*Gợi ý:* X.prev = A; X.next = B; A.next = X; B.prev = X. Khi thiếu phép gán cuối, B vẫn trỏ ngược về A và bỏ qua X.

### Bài 2 — Danh sách có đúng một nút

Một danh sách tuyến tính không dùng sentinel chỉ chứa nút K. Hãy nêu giá trị head, tail, K.prev, K.next trước khi xóa K, và head, tail, size sau khi xóa.

*Gợi ý:* Ban đầu head = tail = K; prev/next của K đều null. Sau xóa, head = tail = null và size = 0.

### Bài 3 — Thao tác nào thực sự O(1)?

Với danh sách đôi n nút, so sánh độ phức tạp của: xóa nút khi đã có tham chiếu; xóa nút có giá trị v khi chỉ có v; tìm nút thứ i; chèn sau tail; duyệt ngược toàn bộ.

*Gợi ý:* O(1), O(n), O(n), O(1), O(n) tương ứng nếu không có chỉ mục phụ.

### Bài 4 — Sửa lỗi trong giả mã

Một sinh viên viết thao tác xóa X như sau:

~~~text
X.prev.next = X.next
X.next = null
size = size - 1
~~~

Hãy chỉ ra những lỗi tiềm ẩn và sửa cho đúng cả trường hợp X nằm ở giữa, X là tail và X là head.

*Gợi ý:* Đang thiếu cập nhật liên kết prev của nút sau, thiếu xử lý biên, chưa giải quyết con trỏ của nút bị tách. Với hai sentinel, có thể dùng một helper tháo nút thống nhất.

### Bài 5 — Kiểm thử bất biến

Thêm một phương thức validate vào cài đặt Python. Tạo các chuỗi thao tác: chèn vào rỗng; chèn đầu/cuối; xóa đầu/cuối; xóa phần tử giữa; di chuyển nút đã biết; cố xóa nút của danh sách khác. Kiểm tra số phần tử và thứ tự đảo ngược.

*Gợi ý:* Không chỉ kiểm tra list(items); so sánh **list(reversed(items))** với kết quả đảo chiều, và so size với số phần tử thực.

### Bài 6 — Thiết kế LRU

Một cache có capacity = 3. Lần lượt thực hiện: put(A), put(B), put(C), get(A), put(D). Hãy ghi thứ tự các khóa từ mới dùng nhất tới ít dùng gần đây nhất sau mỗi bước và xác định khóa bị loại.

*Gợi ý:* Sau ba put là [C, B, A]; get(A) thành [A, C, B]; put(D) thành [D, A, C] và loại B.

### Bài 7 — So sánh với mảng động

Ứng dụng cần lưu 200.000 phần tử, liên tục đọc theo chỉ số và đôi khi thêm cuối. Ứng dụng thứ hai đã giữ tham chiếu tới các nút phải di chuyển liên tục giữa đầu/cuối. Hãy chọn cấu trúc chính cho từng ứng dụng và giải thích về độ phức tạp, bộ nhớ và tính cục bộ cache.

*Gợi ý:* Bài toán truy cập ngẫu nhiên thường phù hợp mảng động; bài toán di chuyển nút đã biết thường phù hợp danh sách đôi, có thể kết hợp hash map để lấy nút nhanh.

### Bài 8 — Quyền sở hữu và iterator

Giả sử chương trình C++ giữ iterator tới nút X trong std::list. Sau khi xóa X, có thể tiếp tục dereference iterator đó không? Vì sao một iterator tới nút Y không bị xóa có thể vẫn hợp lệ khi chỉ chèn thêm nút khác?

*Gợi ý:* Iterator của phần tử đã bị xóa không còn hợp lệ; cấu trúc dựa trên các nút rời giúp tránh di chuyển toàn bộ những nút khác. Vẫn phải đối chiếu chính xác hợp đồng iterator của container.

## 17. Checklist và tổng kết

Trước khi dùng hoặc tự cài đặt danh sách đôi, hãy kiểm tra:

1. **Quy ước biểu diễn:** dùng head/tail có null hay sentinel? Có dùng danh sách vòng không?
2. **Bất biến:** liên kết prev/next có đối xứng; head/tail đúng; size phản ánh số nút?
3. **Trường hợp biên:** đã xử lý rỗng, một nút, chèn/xóa đầu, cuối và giữa?
4. **Đặc tả thao tác:** có sẵn nút cần sửa hay chỉ có giá trị/chỉ số để tìm?
5. **Chi phí:** đã cộng thời gian tìm O(n) khi cần, thay vì chỉ nhìn bước nối O(1)?
6. **Vòng đời nút:** có thể xóa lần hai, dùng nhầm nút của danh sách khác hoặc giữ tham chiếu tới nút đã giải phóng không?
7. **Ứng dụng:** có cần truy cập ngẫu nhiên, thứ tự phát sinh, hay di chuyển nút thường xuyên?
8. **Bộ nhớ:** overhead hai tham chiếu và cấp phát từng nút có phù hợp giới hạn hệ thống?
9. **Thử nghiệm:** đã duyệt được cả xuôi/ngược và kiểm tra bất biến sau chuỗi thao tác?
10. **Khả năng thay thế:** có thể dùng vector, deque hoặc container thư viện chuẩn thay vì tự quản lý con trỏ không?

**Kết luận:** Danh sách liên kết đôi dùng **prev và next** để đi hai chiều và hỗ trợ **chèn, xóa, di chuyển nút đã biết trong O(1)**. Đổi lại, cấu trúc dùng thêm bộ nhớ trên mỗi nút, có nhiều bất biến liên kết phải duy trì và **không có truy cập theo chỉ số O(1)**. Thiết kế với **sentinel**, helper nối/tách và kiểm tra cả hai chiều giúp giảm lỗi; khi kết hợp hash map, nó trở thành nền tảng hiệu quả của các cấu trúc như **LRU cache**. Quyết định sử dụng cần dựa vào thao tác thật, chi phí tìm vị trí và đặc tính bộ nhớ của ứng dụng.
