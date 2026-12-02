# Heap ghép cặp (pairing heap) và cách ghép các cây con

Một binary heap lưu các phần tử trong cây nhị phân hoàn chỉnh và dùng chỉ số mảng để tìm cha/con. **Pairing heap** cũng là một heap ưu tiên, nhưng nó dùng cây nhiều nhánh: một nút có thể có nhiều con, không cần cây hoàn chỉnh và không cần dồn nút vào mảng. Khi kết hợp hai heap, ta chỉ so sánh hai gốc rồi gắn gốc có khóa lớn hơn làm con của gốc có khóa nhỏ hơn (với min-heap). Thao tác cục bộ này được gọi là **link** hoặc **meld hai cây**.

Điểm đặc trưng của pairing heap là cách xử lý các cây con khi xóa phần tử nhỏ nhất. Sau khi bỏ gốc, các cây con được ghép theo hai lượt: ghép từng cặp từ trái sang phải, sau đó ghép các kết quả từ phải sang trái. Cách ghép này tạo ra một heap hợp lệ và là nền tảng cho hiệu năng thực tế của cấu trúc.

Bài thuộc chương **Heap và hàng đợi ưu tiên** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; trọng tâm là **bất biến, thao tác và độ phức tạp thời gian/bộ nhớ**. Bài này giải thích biểu diễn cây nhiều nhánh, thao tác link/meld, quy trình two-pass pairing, các thao tác hàng đợi ưu tiên, độ phức tạp và cách kiểm tra bất biến.

## 1. Pairing heap là gì?

Pairing heap là một **heap-ordered multiway tree**: cây có gốc, trong đó một nút có thể có số con bất kỳ và mọi cạnh cha–con đều tuân theo thứ tự ưu tiên.

Bài dùng **min-pairing heap**:

- Gốc chứa phần tử nhỏ nhất.
- Với mọi nút v và mỗi con c trực tiếp của v, khóa của v nhỏ hơn hoặc bằng khóa của c.
- Quan hệ này kéo theo khóa ở gốc nhỏ hơn hoặc bằng khóa của mọi hậu duệ.
- Không có yêu cầu số con tối đa, số nút mỗi tầng hay cây hoàn chỉnh.

Ví dụ:

~~~text
                 3
              /  |  \
             8   6   5
            / \      |
           12  10    14
~~~

Gốc 3 là phần tử nhỏ nhất. Các con 8, 6, 5 đều không nhỏ hơn 3. Nút 8 có thể có con 12 và 10; nút 5 có con 14. Không cần mọi nút có hai con, và các tầng không cần được lấp từ trái sang phải.

**Max-pairing heap** dùng quy tắc đối xứng: cha lớn hơn hoặc bằng con và gốc là phần tử lớn nhất. Các ví dụ trong bài dùng min-heap để thống nhất.

### 1.1. Pairing heap khác binary heap thế nào?

| Đặc điểm | Binary heap | Pairing heap |
| --- | --- | --- |
| Hình dạng | Cây nhị phân hoàn chỉnh | Cây nhiều nhánh, hình dạng tự điều chỉnh |
| Biểu diễn phổ biến | Mảng | Nút và liên kết con/anh em |
| Số con | Tối đa 2 | Không giới hạn cố định |
| Invariant ưu tiên | Cha <= con (min-heap) | Cha <= mọi con trực tiếp |
| Meld hai heap | Không tự nhiên O(1) với hai mảng độc lập | Một lần link hai gốc, O(1) |
| Xóa min | Thay gốc bằng phần tử cuối rồi sift-down | Ghép các cây con của gốc theo hai lượt |

Binary heap thường là lựa chọn đơn giản, gọn bộ nhớ và hiệu quả cho một priority queue đơn. Pairing heap hữu ích khi ứng dụng cần **meld thường xuyên** hoặc cần cấu trúc cây có thể cắt và ghép các cây con.

## 2. Biểu diễn cây bằng first-child và next-sibling

Một cách biểu diễn pairing heap là mỗi nút lưu:

- **key**: khóa ưu tiên.
- **child**: con đầu tiên (first child).
- **next**: anh em kế tiếp (next sibling).
- **parent**: nút cha.
- **prev**: nút anh em trước; với con đầu tiên, **prev** trỏ tới cha.

**parent** và **prev** hỗ trợ cắt một nút khỏi danh sách con trong O(1). Một số implementation không lưu đủ các con trỏ này và phải tìm nút trước khi cắt; khi đó chi phí decrease-key thực tế có thể khác.

Ví dụ cây:

~~~text
                 3
              /  |  \
             8   6   5
            / \      |
           12  10    14
~~~

Biểu diễn liên kết:

~~~text
3.child  -> 8
8.next   -> 6
6.next   -> 5

8.child  -> 12
12.next  -> 10

5.child  -> 14
~~~

Các con cùng cha tạo thành một danh sách anh em. **child** trỏ tới đầu danh sách; **next** đi sang anh em kế tiếp.

### 2.1. Quy ước con trỏ prev

Trong cách biểu diễn dùng ở ví dụ Python:

- Nếu x là con đầu tiên của p, **x.prev is p**.
- Nếu x có anh em đứng trước s, **x.prev is s**.
- Nếu x là gốc heap, **x.parent**, **x.prev** và **x.next** đều là None.

Quy ước này cho phép cắt x khỏi danh sách con mà không phải quét từ đầu danh sách để tìm anh em trước.

### 2.2. Bất biến liên kết

Với mỗi nút không phải gốc:

- **node.parent** phải trỏ tới cha thật.
- Nếu **node.prev is node.parent**, node phải là con đầu tiên và **node.parent.child is node**.
- Nếu **node.prev** là anh em trước, **node.prev.next is node**.
- Nếu có **node.next**, **node.next.prev is node.prev**.
- Không có chu trình trong danh sách anh em hoặc liên kết con.

Các con trỏ này là metadata cấu trúc. Nếu chỉ cập nhật **child** và **next** mà quên **parent/prev**, heap-order có thể vẫn đúng khi đi xuống nhưng thao tác cắt nút sẽ làm hỏng cây.

## 3. Phép link: ghép hai pairing heap

Với hai min-pairing heap có gốc a và b:

1. So sánh **a.key** và **b.key**.
2. Gốc có khóa nhỏ hơn trở thành gốc mới.
3. Gốc còn lại được gắn làm **con đầu tiên** của gốc mới.
4. Các con cũ của gốc thắng được đẩy sang phải một vị trí trong danh sách anh em.

Nếu a.key <= b.key:

~~~text
Trước:                   Sau link:

       a                       a
      / \                    / | \
     A   ...                b  A  ...
                           / \
                          B   ...

       b
      / \
     B   ...
~~~

Cây con B của b vẫn thuộc b; toàn bộ cây b trở thành một cây con của a. Không cần chuyển từng nút trong B.

Pseudocode:

~~~text
link(a, b):
    nếu a rỗng: return b
    nếu b rỗng: return a

    nếu b.key < a.key:
        đổi a và b

    b.parent = a
    b.prev = a
    b.next = a.child

    nếu a.child tồn tại:
        a.child.prev = b

    a.child = b
    return a
~~~

Sau link, gốc a có khóa không lớn hơn b và các con cũ của a. Vì b vốn là một heap, mọi hậu duệ của b không nhỏ hơn b; do đó chúng cũng không nhỏ hơn a. Heap-order được bảo toàn.

### 3.1. Chi phí link

Một link chỉ so sánh hai gốc và cập nhật một số con trỏ. Số thao tác không phụ thuộc số nút trong A, B hoặc các cây con:

\[
T_{\text{link}}=O(1).
\]

Bộ nhớ phụ O(1). Đây là thao tác nền tảng của pairing heap.

## 4. Meld: ghép hai heap thành một

**meld(H1, H2)** ghép hai heap độc lập thành một heap chứa hợp các phần tử của chúng. Với pairing heap, meld chính là link hai gốc:

~~~text
H1:          4                 H2:          7
            / \                            / \
           9  12                          8  11

Sau meld:

              4
            / | \
           7  9  12
          / \
         8  11
~~~

Gốc 4 thắng vì 4 < 7; cây có gốc 7 được gắn làm con đầu tiên của 4. Heap-order vẫn đúng.

### 4.1. Meld thường có semantics destructive

Trong nhiều API, meld **tiêu thụ** H2: sau khi ghép, H2 trở thành heap rỗng để tránh hai wrapper cùng sở hữu một cây và cùng sửa các con trỏ.

Hợp đồng cần ghi rõ:

- H1 sau meld chứa mọi phần tử của H1 và H2.
- H2 được đặt về rỗng.
- Không tiếp tục sử dụng H2 như một heap độc lập.
- Hai heap đầu vào phải rời nhau, không chia sẻ node.

Nếu implementation dùng persistent structure hoặc ownership khác, semantics có thể khác; ví dụ trong bài dùng meld destructive.

## 5. Insert và find-min

### 5.1. Insert

Chèn một khóa mới tạo một nút đơn. Một nút đơn tự nó là pairing heap hợp lệ. Ta chỉ cần meld nó với heap hiện tại:

~~~text
insert(H, x):
    node = Node(x)
    H.root = link(H.root, node)
    return node
~~~

Với min-heap, nếu x nhỏ hơn gốc hiện tại thì x trở thành gốc mới; nếu không, x thành con đầu tiên của gốc cũ.

Một lần insert dùng một link, nên có chi phí thực tế O(1) pointer operations.

### 5.2. Find-min

Do bất biến heap-order, gốc là phần tử nhỏ nhất:

~~~text
find_min(H):
    nếu H rỗng: báo lỗi hoặc trả EMPTY
    return H.root.key
~~~

Chỉ cần đọc gốc, nên O(1) worst-case.

### 5.3. Ví dụ

Heap đang có gốc 5. Chèn 2:

~~~text
Trước:              Sau insert(2):

       5                    2
      / \                  /
     8   7                5
~~~

Nút 2 thắng khi link với gốc 5; cây cũ gốc 5 trở thành con của 2. Cấu trúc vẫn thỏa min-heap.

## 6. Delete-min: xóa gốc và ghép các cây con

Gốc là phần tử nhỏ nhất, nên delete-min trả gốc rồi phải ghép các cây con của nó thành một heap mới.

Giả sử gốc có các cây con theo thứ tự:

~~~text
                  2
             /    |    |    \
            A     B    C     D
~~~

Sau khi xóa 2, ta có bốn pairing heap độc lập A, B, C, D. Không thể bỏ tùy tiện ba cây con hoặc chỉ chọn một cây; phải meld tất cả để bảo toàn tập phần tử.

Pairing heap chuẩn dùng **two-pass pairing**.

## 7. Hai lượt ghép (two-pass pairing)

Giả sử gốc có các cây con gốc a, b, c, d, e.

### 7.1. Lượt một: ghép từng cặp từ trái sang phải

Ghép (a,b), rồi (c,d); nếu số cây con lẻ, cây cuối cùng e được giữ nguyên:

~~~text
Danh sách ban đầu:
a   b   c   d   e

Lượt một:
link(a,b) = p1
link(c,d) = p2
e giữ nguyên

Kết quả:
p1   p2   e
~~~

Mỗi cặp tạo ra một pairing heap hợp lệ.

### 7.2. Lượt hai: ghép các kết quả từ phải sang trái

Bắt đầu từ bên phải:

1. Ghép p2 với e.
2. Ghép p1 với kết quả vừa tạo.

~~~text
Lượt hai:
p3 = link(p2, e)
root_moi = link(p1, p3)
~~~

Sơ đồ khái niệm:

~~~text
       p1             p2          e
        \              \          |
       ...             ...       ...

Bước 1:                link(p2, e) = p3

Bước 2:                link(p1, p3) = root mới
~~~

Nếu chỉ có một cây con, nó trở thành heap mới. Nếu không có cây con, heap trở thành rỗng.

### 7.3. Vì sao ghép hai lượt?

Ghép tuần tự tất cả cây con theo một hướng có thể tạo hình dạng rất lệch và làm các thao tác delete-min sau đó đắt hơn. Two-pass pairing tạo các cặp trước, rồi kết hợp các kết quả từ phải sang trái. Đây là quy tắc chuẩn phổ biến của pairing heap; nó giữ heap-order và có phân tích amortized tốt cho delete-min.

Điểm quan trọng: two-pass không biến cây thành complete tree và không đảm bảo mọi nhánh có chiều cao bằng nhau. Pairing heap vẫn là cây nhiều nhánh tự điều chỉnh.

## 8. Pseudocode delete-min

~~~text
delete_min(H):
    nếu H.root rỗng:
        báo lỗi hoặc trả EMPTY

    min_node = H.root
    children = tách danh sách con của min_node

    # Lượt một: ghép các cặp kề nhau từ trái sang phải.
    paired = []
    trong khi children còn ít nhất hai cây:
        a = lấy cây đầu
        b = lấy cây kế tiếp
        paired.append(link(a, b))

    nếu còn một cây lẻ:
        paired.append(cây đó)

    # Lượt hai: ghép từ phải sang trái.
    nếu paired rỗng:
        H.root = None
    ngược lại:
        result = paired[-1]
        cho mỗi cây x trong paired[:-1] theo thứ tự ngược:
            result = link(x, result)
        H.root = result

    trả min_node.key
~~~

Tách danh sách con phải đảm bảo mỗi cây con trở thành một root độc lập trước khi link: xóa **parent**, **prev**, **next** cũ phù hợp và giữ nguyên cây con bên dưới nó.

### 8.1. Chi phí thực tế theo bậc của gốc

Gọi d là số con trực tiếp của gốc bị xóa:

- Lượt một thực hiện khoảng floor(d/2) link.
- Lượt hai thực hiện tối đa ceil(d/2)-1 link.
- Tổng số link là O(d).
- Duyệt/tách danh sách d cây con cũng O(d).

Vì d có thể lên tới O(n), delete-min có worst-case thực tế O(n) cho một thao tác đơn. Phân tích amortized của pairing heap chuẩn cho chi phí delete-min O(log n) trên một chuỗi thao tác; không nên nhầm cận amortized với cận worst-case của từng lần xóa.

## 9. Cài đặt Python với first-child/next-sibling

Ví dụ dưới đây triển khai min-pairing heap với:

- **child**: con đầu tiên.
- **next**: anh em kế tiếp.
- **parent**: cha.
- **prev**: anh em trước, hoặc cha nếu là con đầu tiên.

Meld là destructive: heap nguồn được làm rỗng sau khi ghép. **insert** trả node handle để có thể minh họa decrease-key.

~~~python
class PairNode:
    __slots__ = ("key", "child", "next", "prev", "parent")

    def __init__(self, key):
        self.key = key
        self.child = None
        self.next = None
        self.prev = None
        self.parent = None


class PairingHeap:
    def __init__(self):
        self.root = None
        self.size = 0

    @staticmethod
    def _link(a, b):
        if a is None:
            return b
        if b is None:
            return a

        # a sẽ là gốc có khóa nhỏ hơn.
        if b.key < a.key:
            a, b = b, a

        # Gắn b làm con đầu tiên của a.
        b.parent = a
        b.prev = a
        b.next = a.child

        if a.child is not None:
            a.child.prev = b

        a.child = b
        return a

    def meld(self, other):
        if other is self:
            return self

        self.root = self._link(self.root, other.root)
        self.size += other.size

        # Meld destructive: other không còn sở hữu cây.
        other.root = None
        other.size = 0
        return self

    def insert(self, key):
        node = PairNode(key)
        self.root = self._link(self.root, node)
        self.size += 1
        return node

    def find_min(self):
        if self.root is None:
            raise IndexError("find_min trên heap rỗng")
        return self.root.key

    def delete_min(self):
        if self.root is None:
            raise IndexError("delete_min trên heap rỗng")

        old_root = self.root
        result_key = old_root.key

        # Tách toàn bộ các cây con thành các root độc lập.
        children = []
        child = old_root.child

        while child is not None:
            next_child = child.next

            child.parent = None
            child.prev = None
            child.next = None

            children.append(child)
            child = next_child

        old_root.child = None
        old_root.parent = None
        old_root.prev = None
        old_root.next = None

        # Lượt một: ghép từng cặp từ trái sang phải.
        paired = []
        i = 0

        while i + 1 < len(children):
            paired.append(self._link(children[i], children[i + 1]))
            i += 2

        if i < len(children):
            paired.append(children[i])

        # Lượt hai: ghép các kết quả từ phải sang trái.
        if not paired:
            self.root = None
        else:
            new_root = paired[-1]
            for tree in reversed(paired[:-1]):
                new_root = self._link(tree, new_root)
            self.root = new_root

        self.size -= 1
        return result_key

    def decrease_key(self, node, new_key):
        if node is not self.root:
            parent = node.parent
            previous = node.prev
            if parent is None or previous is None:
                raise ValueError("node handle không thuộc heap hợp lệ")

        if new_key > node.key:
            raise ValueError("decrease_key không được tăng khóa")

        if new_key == node.key:
            return

        node.key = new_key

        if node is self.root:
            return

        following = node.next

        # Gỡ node khỏi danh sách con của parent.
        if previous is parent:
            parent.child = following
        else:
            previous.next = following

        if following is not None:
            following.prev = previous

        # Node trở thành root độc lập, giữ nguyên các con của nó.
        node.parent = None
        node.prev = None
        node.next = None

        self.root = self._link(self.root, node)
~~~

### 9.1. Giới hạn của API handle

**decrease_key** giả định node handle còn sống và thuộc heap hiện tại. Nếu caller truyền handle đã bị xóa hoặc thuộc heap khác, implementation cần cơ chế ownership/generation để từ chối an toàn. Ví dụ trên minh họa thao tác cắt và meld; nó không duy trì registry để xác thực mọi handle.

Nếu dùng heap không có **prev** hoặc parent pointer, tìm vị trí node trong danh sách anh em có thể cần duyệt. Khi đó không được giữ nguyên tuyên bố thao tác cắt O(1).

### 9.2. Vì sao _link không duyệt cây?

**_link** chỉ nhận hai gốc đã tách khỏi danh sách anh em. Nó không đi qua các hậu duệ của chúng. Toàn bộ cây con của bên thua được gắn nguyên khối làm con của bên thắng. Vì vậy một link chỉ cần số phép so sánh và gán con trỏ cố định.

## 10. Ví dụ mô phỏng delete-min

Giả sử gốc 2 có năm cây con với các gốc 8, 5, 7, 4, 9:

~~~text
                  2
           /   /   |   \   \
          8   5    7    4   9
~~~

**Lượt một — ghép cặp trái sang phải:**

- link(8,5) → gốc 5.
- link(7,4) → gốc 4.
- 9 còn lẻ, giữ nguyên.

Danh sách heap kết quả: 5, 4, 9.

**Lượt hai — ghép phải sang trái:**

- link(4,9) → gốc 4.
- link(5,4) → gốc 4.

Heap mới có gốc 4. Mỗi link giữ cây thua làm con đầu tiên của cây thắng; các con cũ vẫn được giữ trong danh sách anh em.

Ví dụ này chỉ theo dõi gốc của mỗi cây con để dễ đọc. Cây con phía dưới các gốc 8, 5, 7, 4, 9 vẫn được giữ nguyên khi link.

## 11. Decrease-key và thao tác cắt nút

Pairing heap thường hỗ trợ **decrease_key** khi có node handle. Với min-heap, nếu khóa của một nút giảm, quan hệ với cha có thể bị vi phạm:

~~~text
Trước:
          3
         /
        8
       /
      12

Giảm khóa 12 xuống 1:
          3
         /
        8
       /
       1       <- vi phạm vì 8 > 1
~~~

Cách sửa:

1. Đổi khóa của node thành giá trị mới.
2. Nếu node không phải gốc, cắt nó khỏi danh sách con của cha.
3. Giữ nguyên các con của node; node trở thành một heap riêng.
4. Meld node đó với heap hiện tại.

~~~text
Sau cut và meld:
          1
         /
        3
       /
      8
~~~

Hình minh họa chỉ thể hiện một cấu trúc có thể có; thứ tự các cây con cụ thể phụ thuộc implementation.

### 11.1. Vì sao cắt rồi meld giữ heap-order?

Sau khi giảm khóa, cây con gốc tại node vẫn là heap nội bộ vì khóa của node chỉ giảm; quan hệ giữa node và các con của nó vẫn đúng nếu trước đó đúng. Tuy nhiên, quan hệ với cha cũ có thể sai, nên ta cắt node khỏi cha. Sau đó link heap con này với heap chính; link so sánh hai gốc và gắn gốc lớn hơn dưới gốc nhỏ hơn. Heap-order toàn cục được khôi phục.

### 11.2. Không đồng nhất pointer work với amortized complexity

Với parent/prev pointer, cắt một node khỏi danh sách anh em và link nó với root cần O(1) phép cập nhật liên kết thực tế. Nhưng **độ phức tạp amortized của decrease-key trong pairing heap cổ điển có phân tích tinh tế và phụ thuộc biến thể**. Không nên suy từ việc cắt/meld dùng O(1) pointer operations rằng decrease-key được bảo đảm O(1) amortized như Fibonacci heap.

Nếu bài toán phụ thuộc nặng vào decrease-key với bảo đảm lý thuyết chặt, cần so sánh đúng biến thể pairing heap với Fibonacci heap hoặc các cấu trúc chuyên dụng khác.

## 12. Độ phức tạp: worst-case và amortized

Cần tách hai cách nhìn:

- **Worst-case cho một thao tác:** chi phí lớn nhất của riêng lần gọi đó.
- **Amortized:** chi phí trung bình được bảo đảm trên một chuỗi thao tác, dùng để phân bổ những lần đắt hiếm gặp cho các lần rẻ hơn.

Với pairing heap hai lượt phổ biến:

| Thao tác | Chi phí pointer work điển hình | Ghi chú |
| --- | --- | --- |
| Find-min | O(1) worst-case | Đọc gốc |
| Link / meld | O(1) worst-case | So sánh hai gốc, gắn một cây |
| Insert | O(1) worst-case cho link | Tạo node rồi meld với root |
| Delete-min | O(d) worst-case, d là số con của gốc | Ghép tất cả cây con; O(log n) amortized trong phân tích chuẩn |
| Decrease-key | O(1) pointer work nếu có handle và prev/parent | Amortized bound tinh tế, phụ thuộc biến thể; không mặc định O(1) |
| Build từ n khóa bằng insert | O(n) pointer work | Mỗi insert là một link |

Các cận amortized của pairing heap đã được nghiên cứu qua nhiều biến thể. Bảng trên trình bày các bảo đảm phổ biến cho thao tác cơ bản và nhấn mạnh rằng decrease-key không nên được gán một cận O(1) amortized nếu chưa nêu rõ biến thể và định lý đang dùng.

### 12.1. Vì sao delete-min có thể O(n) một lần?

Một gốc có thể có d = n-1 con nếu tất cả phần tử khác đều được gắn trực tiếp dưới gốc. Khi xóa gốc, thuật toán phải duyệt và ghép danh sách d cây con. Vì vậy riêng lần xóa đó có thể tốn O(n) link/duyệt.

Amortized analysis chứng minh rằng những trạng thái có nhiều cây con như vậy không làm mọi thao tác delete-min đều đắt; chi phí được phân bổ trên toàn chuỗi thao tác. Không được thay cận worst-case của một lần gọi bằng cận amortized.

### 12.2. Pairing heap và Fibonacci heap

Fibonacci heap có bảo đảm amortized O(1) cho insert, meld và decrease-key, cùng O(log n) cho extract-min. Pairing heap đơn giản hơn và thường hoạt động tốt trong thực tế, nhưng không được tự động gán cùng các bảo đảm lý thuyết của Fibonacci heap.

Lựa chọn phụ thuộc workload, độ phức tạp implementation, bộ nhớ, cache và mức độ quan trọng của cận amortized.

## 13. Kiểm tra bất biến pairing heap

Validator nên kiểm tra ít nhất:

1. Root tồn tại nếu size > 0; root rỗng nếu size = 0.
2. Root không có parent, prev hoặc next.
3. Với mỗi cạnh cha–con, parent.key <= child.key (min-heap).
4. **child.parent** trỏ đúng cha.
5. Con đầu tiên có prev trỏ về cha.
6. Các anh em sau có prev trỏ về anh em trước.
7. Nếu x.next tồn tại, **x.next.prev is x**.
8. Không có chu trình hoặc node xuất hiện nhiều lần.
9. Số node được thăm khớp size nếu heap lưu bộ đếm.

Không kiểm tra shape complete như binary heap; pairing heap không có bất biến đó.

### 13.1. Validator Python

~~~python
def validate_pairing_heap(heap):
    root = heap.root

    if root is None:
        return heap.size == 0

    if root.parent is not None:
        return False
    if root.prev is not None or root.next is not None:
        return False

    seen = set()
    stack = [root]

    while stack:
        node = stack.pop()
        identity = id(node)

        if identity in seen:
            return False
        seen.add(identity)

        child = node.child
        previous = node
        sibling_chain = set()

        while child is not None:
            child_id = id(child)

            # Phát hiện vòng trong danh sách anh em.
            if child_id in sibling_chain:
                return False
            sibling_chain.add(child_id)

            if child.parent is not node:
                return False
            if child.prev is not previous:
                return False
            if child.key < node.key:
                return False

            if child_id in seen:
                return False

            stack.append(child)
            previous = child
            child = child.next

        # Kiểm tra liên kết ngược của node với cha/anh em.
        if node is not root:
            if node.parent is None or node.prev is None:
                return False

            if node.prev is node.parent:
                if node.parent.child is not node:
                    return False
            else:
                if node.prev.next is not node:
                    return False
                if node.prev.parent is not node.parent:
                    return False

            if node.next is not None:
                if node.next.prev is not node:
                    return False
                if node.next.parent is not node.parent:
                    return False

    return len(seen) == heap.size
~~~

Validator dùng set identity để phát hiện node bị dùng lại hoặc chu trình. Nó kiểm tra min-heap; max-pairing heap cần đổi điều kiện so sánh thành cha >= con.

## 14. Kiểm thử các thao tác

Các ca kiểm thử cần xác minh cả giá trị trả về và cấu trúc sau mỗi thao tác.

~~~python
heap = PairingHeap()

handles = [
    heap.insert(8),
    heap.insert(3),
    heap.insert(6),
    heap.insert(5),
    heap.insert(2),
]

assert heap.find_min() == 2
assert validate_pairing_heap(heap)

assert heap.delete_min() == 2
assert heap.find_min() == 3
assert validate_pairing_heap(heap)

# Giảm khóa của một node không phải root.
heap.decrease_key(handles[0], 1)
assert heap.find_min() == 1
assert validate_pairing_heap(heap)

# Xóa dần phải trả các khóa không giảm.
removed = []
while heap.size:
    removed.append(heap.delete_min())
    assert validate_pairing_heap(heap)

assert removed == sorted(removed)
~~~

Kiểm thử meld destructive:

~~~python
left = PairingHeap()
right = PairingHeap()

for key in [4, 9, 12]:
    left.insert(key)

for key in [2, 7, 10]:
    right.insert(key)

left.meld(right)

assert left.size == 6
assert right.size == 0
assert left.find_min() == 2
assert validate_pairing_heap(left)
assert validate_pairing_heap(right)
~~~

Các trường hợp biên nên có:

- Heap rỗng.
- Heap một nút.
- Gốc không có con.
- Gốc có một con.
- Gốc có số con lẻ và chẵn.
- Nhiều khóa bằng nhau.
- Decrease-key trên root.
- Decrease-key trên con đầu và anh em ở giữa/cuối.
- Meld với heap rỗng.
- Meld hai heap có gốc bằng nhau.
- Delete-min liên tiếp tới khi rỗng.

### 14.1. Mô hình tham chiếu

Có thể dùng list đã sắp làm mô hình tham chiếu:

~~~python
reference = []

# Sau mỗi insert(key):
reference.append(key)

# Sau mỗi delete_min():
expected = min(reference)
reference.remove(expected)
assert heap.delete_min() == expected

# Sau mỗi thao tác:
assert heap.find_min() == min(reference) if reference else heap.root is None
assert validate_pairing_heap(heap)
~~~

Với decrease-key, cần cập nhật đúng phần tử được định danh bởi handle trong mô hình tham chiếu. Nếu có nhiều khóa bằng nhau, dùng ID riêng cho từng entry để không nhầm hai phần tử.

## 15. Khi nào nên dùng pairing heap?

Pairing heap đáng cân nhắc khi:

- Ứng dụng thường xuyên meld hai priority queue.
- Muốn cấu trúc heap dạng cây có thao tác link đơn giản.
- Cần giữ handle để cập nhật ưu tiên một phần tử.
- Muốn một implementation thực tế đơn giản hơn Fibonacci heap.
- Dữ liệu không cần thứ tự toàn cục; chỉ cần lấy phần tử ưu tiên nhất.

Ví dụ:
- Hợp nhất hàng đợi công việc của nhiều worker.
- Thuật toán đồ thị có nhiều hàng đợi ưu tiên được ghép.
- Bộ lập lịch có các nhóm task được hợp nhất.
- Mô phỏng sự kiện, nơi luôn cần lấy thời điểm sớm nhất.

Nếu chỉ có một priority queue, không meld, không cần decrease-key theo handle, binary heap thường đơn giản và gọn hơn. Nếu cần cận amortized mạnh cho decrease-key, Fibonacci heap hoặc cấu trúc chuyên dụng có thể phù hợp hơn tùy yêu cầu.

## 16. Những lỗi thường gặp

1. **Nhầm pairing heap với binary heap.** Pairing heap không phải cây nhị phân hoàn chỉnh.
2. **Sắp xếp các anh em theo khóa.** Heap-order chỉ ràng buộc cha với từng con, không yêu cầu sibling order.
3. **Link bằng cách nối cây thua ở cuối danh sách con.** Có thể vẫn hợp lệ nhưng không theo quy ước first-child phổ biến; phải giữ nhất quán với representation.
4. **Quên lưu con đầu cũ khi gắn loser.** Mất danh sách con đã có.
5. **Không cập nhật prev của con đầu cũ.** Liên kết ngược bị sai.
6. **Không tách parent/prev/next cũ trước khi ghép các cây con của root.** Một cây con có thể vẫn mang quan hệ anh em cũ và gây chu trình.
7. **Ghép delete-min chỉ một lượt trái sang phải.** Đây không phải quy trình two-pass chuẩn trong bài.
8. **Làm sai chiều lượt hai.** Các kết quả lượt một được ghép từ phải sang trái.
9. **Bỏ cây con lẻ cuối cùng.** Nếu số con của root lẻ, cây cuối vẫn phải tham gia heap mới.
10. **Nhầm O(log n) amortized với O(log n) worst-case mỗi delete-min.** Một lần có thể phải ghép O(n) cây con.
11. **Suy ra decrease-key amortized O(1) từ số phép gán con trỏ.** Amortized analysis của pairing heap tinh tế và phụ thuộc biến thể.
12. **Dùng handle sau khi node đã bị xóa.** Handle không còn hợp lệ; implementation cần quy định ownership/lifetime.
13. **Meld nhưng vẫn cho phép dùng heap nguồn.** Nếu meld destructive, heap nguồn phải được đặt rỗng.
14. **Không kiểm tra chu trình và node dùng chung.** Validator chỉ đi xuống có thể lặp vô hạn.
15. **Áp dụng kiểm tra complete-tree của binary heap.** Pairing heap không có shape invariant đó.

## 17. Bài tập tự luyện và gợi ý

**Bài 1.** Một min-pairing heap có gốc 4 và ba con trực tiếp 7, 5, 9. Cấu trúc có hợp lệ không? Các con có cần được sắp tăng không?

*Gợi ý:* Hợp lệ nếu mỗi cây con cũng là heap; các con chỉ cần >= 4, không cần sibling order.

**Bài 2.** Link hai heap có gốc lần lượt là 8 và 3. Gốc nào thắng và cây còn lại được gắn ở đâu?

*Gợi ý:* 3 thắng; cây gốc 8 trở thành con đầu tiên của gốc 3.

**Bài 3.** Gốc bị xóa có 5 cây con. Lượt một tạo ra bao nhiêu heap kết quả trước lượt hai?

*Gợi ý:* Ghép hai cặp và giữ cây lẻ cuối; tổng cộng 3 heap.

**Bài 4.** Vì sao lượt hai ghép từ phải sang trái thay vì tiếp tục ghép trái sang phải?

*Gợi ý:* Đây là quy tắc two-pass pairing chuẩn, giúp tránh cách gấp trái tuần tự có thể tạo hình dạng xấu; thứ tự ghép là một phần của thuật toán.

**Bài 5.** Một root có 100 con trực tiếp. Delete-min cần thực hiện bao nhiêu link theo bậc tăng trưởng?

*Gợi ý:* O(d), với d=100; lượt một khoảng 50 link, lượt hai tối đa 49 link.

**Bài 6.** Vì sao delete-min có thể O(n) worst-case nhưng O(log n) amortized trong phân tích chuẩn?

*Gợi ý:* Một root có thể có O(n) con, nhưng chi phí các thao tác được phân bổ trên chuỗi thao tác; amortized không phải cận worst-case của từng lần.

**Bài 7.** Một node không phải root giảm khóa xuống nhỏ hơn cha. Vì sao chỉ đổi key là sai?

*Gợi ý:* Vi phạm parent-child heap-order; cần cắt node khỏi danh sách con rồi meld lại với root.

**Bài 8.** Nếu node có parent nhưng không có prev pointer, cắt node khỏi danh sách anh em có luôn O(1) không?

*Gợi ý:* Không. Có thể phải duyệt từ đầu danh sách con để tìm anh em trước.

**Bài 9.** Hai heap rỗng được meld. Kết quả và trạng thái heap nguồn thế nào theo semantics destructive trong bài?

*Gợi ý:* Heap đích vẫn rỗng; heap nguồn cũng rỗng và size bằng 0.

**Bài 10.** Vì sao không nên hứa decrease-key O(1) amortized cho pairing heap chỉ vì cut và link dùng O(1) pointer operations?

*Gợi ý:* Chi phí amortized phụ thuộc toàn bộ chuỗi thao tác và biến thể heap; cận lý thuyết của decrease-key phức tạp hơn số phép gán con trỏ cục bộ.

## 18. Ghi nhớ trọng tâm

- **Pairing heap** là heap-ordered multiway tree; min-heap có gốc nhỏ nhất và mỗi cha <= từng con.
- Cây không cần complete shape, không có giới hạn cố định về số con và không sắp thứ tự các anh em.
- Biểu diễn first-child/next-sibling dùng **child**, **next**, và thường có **parent/prev** để cắt node hiệu quả.
- **Link** so sánh hai gốc, giữ gốc nhỏ hơn và gắn gốc lớn hơn làm con đầu tiên; chi phí O(1).
- **Meld** là link hai gốc; insert là meld heap hiện tại với heap một nút; find-min đọc root trong O(1).
- **Delete-min** bỏ root rồi ghép các cây con theo two-pass pairing: cặp trái sang phải, kết quả phải sang trái.
- Delete-min có thể O(n) worst-case cho một lần với gốc nhiều con, nhưng O(log n) amortized trong phân tích chuẩn phổ biến.
- Decrease-key có thể cắt và meld O(1) pointer work nếu có handle và liên kết ngược; cận amortized lý thuyết tinh tế, không mặc định O(1).
- Meld destructive cần làm rỗng heap nguồn và không cho hai heap tiếp tục cùng sở hữu một cây.
- Validator phải kiểm tra heap-order, parent/prev/next, root, size, chu trình và node dùng chung; không kiểm tra complete shape.
- Pairing heap phù hợp khi meld hoặc thao tác trên node handle quan trọng; binary heap thường gọn hơn cho priority queue đơn giản.

Khi cần xóa phần tử nhỏ nhất, hãy nhớ rằng gốc không chỉ bị bỏ đi: **mọi cây con của gốc phải được ghép lại thành một heap duy nhất**. Hai lượt pairing quy định thứ tự ghép rõ ràng, còn phép link bảo toàn heap-order bằng cách luôn đặt gốc lớn hơn xuống dưới gốc nhỏ hơn.
