# Sao chép toàn bộ và chia sẻ cấu trúc giữa các phiên bản

## 1. Vì sao một cấu trúc dữ liệu cần nhiều phiên bản?

Một ứng dụng thường cần giữ lại trạng thái cũ trong khi tiếp tục cập nhật trạng thái mới:

- Trình soạn thảo cần Undo/Redo.
- Hệ thống cấu hình cần xem lại cấu hình trước khi thay đổi.
- Một giao dịch cần đọc snapshot nhất quán trong khi giao dịch khác ghi dữ liệu.
- Công cụ phân tích cần thử nhiều phương án bắt đầu từ cùng một trạng thái.
- Bộ máy tìm kiếm hoặc trình biên dịch cần giữ nhiều trạng thái trung gian để so sánh.

Nếu mỗi lần cập nhật ta sửa trực tiếp cấu trúc hiện tại, trạng thái trước đó có thể mất. Một cách đơn giản là sao chép toàn bộ cấu trúc trước mỗi lần sửa. Cách khác là tạo **phiên bản mới bất biến (persistent version)** và chia sẻ những phần không thay đổi với phiên bản cũ.

Hai cách có chi phí rất khác nhau:

- **Full copy:** tạo một bản sao độc lập của toàn bộ cấu trúc, sau đó cập nhật bản sao.
- **Structural sharing:** giữ các nút cũ không đổi và chỉ tạo nút mới cho phần đường đi bị ảnh hưởng; các nhánh không đổi được nhiều phiên bản cùng tham chiếu.

Chia sẻ cấu trúc có thể giảm lượng bộ nhớ cấp phát mỗi lần cập nhật từ O(n) xuống O(h), trong đó h là chiều cao cây. Nếu cây được cân bằng, h = O(log n).

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES**, người học xây dựng nền tảng qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; trọng tâm là bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài thuộc chương **Bất biến và phiên bản** này giải thích cách sao chép toàn bộ và chia sẻ cấu trúc để lưu nhiều trạng thái dữ liệu.

Sau bài học, bạn có thể:

1. Phân biệt mutable structure, immutable value và persistent data structure.
2. Phân tích chi phí tạo phiên bản bằng full copy.
3. Giải thích path copying và structural sharing.
4. Dùng root pointer để biểu diễn nhiều phiên bản và nhánh lịch sử.
5. Cài đặt persistent binary search tree với insert/delete bất biến.
6. Kiểm tra hai phiên bản có chia sẻ đúng các subtree không đổi.
7. Nhận diện aliasing, mutable payload và chi phí giữ nhiều phiên bản.
8. Phân biệt structural sharing với copy-on-write và snapshot của hệ thống lưu trữ.

## 2. Bất biến, phiên bản và persistence

Ba khái niệm có liên quan nhưng không đồng nghĩa.

### 2.1. Mutable structure

Một cấu trúc mutable cho phép sửa trực tiếp nội dung của nó:

~~~python
items = [2, 4, 6]
items[1] = 9
~~~

Sau phép gán, cùng một list đã đổi từ [2, 4, 6] thành [2, 9, 6]. Nếu một phần khác của chương trình giữ tham chiếu tới list đó, nó cũng nhìn thấy giá trị mới.

### 2.2. Immutable value

Một đối tượng immutable không cho phép thay đổi trạng thái sau khi được tạo. Muốn có giá trị khác, ta tạo một đối tượng mới:

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class Point:
    x: int
    y: int


origin = Point(0, 0)
shifted = Point(origin.x + 3, origin.y + 4)
~~~

origin vẫn là (0, 0); shifted là một giá trị mới.

### 2.3. Persistent data structure

Một persistent data structure giữ được các phiên bản trước sau khi tạo phiên bản mới. Thao tác cập nhật trả về phiên bản mới và phiên bản cũ vẫn đọc được:

~~~text
v0 --insert(5)--> v1 --delete(2)--> v2
 |                 |
 +--insert(9)--> vA
~~~

Lịch sử có thể là một chuỗi tuyến tính hoặc một đồ thị có nhánh. Persistence nói về khả năng truy cập lại các trạng thái cũ; nó không nhất thiết có nghĩa dữ liệu đã được ghi bền vững xuống đĩa.

### 2.4. Vì sao immutable giúp chia sẻ an toàn?

Nếu một node đã được công bố là immutable, mọi phiên bản có thể cùng tham chiếu node đó. Không phiên bản nào được sửa node dùng chung. Khi một cập nhật cần thay đổi node, nó tạo bản thay thế và nối node mới vào phiên bản mới.

Điều này loại bỏ một nguồn lỗi phổ biến: một phiên bản vô tình sửa dữ liệu mà phiên bản khác đang dùng.

## 3. Sao chép toàn bộ cấu trúc

Giả sử một cấu trúc có n phần tử. Để tạo phiên bản mới:

1. Duyệt và sao chép toàn bộ cấu trúc.
2. Áp dụng thay đổi lên bản sao.
3. Giữ bản cũ để có thể quay lại.

Nếu mỗi phiên bản được sao chép đầy đủ, chi phí mỗi lần cập nhật thường là:

\[
T_{copy}=O(n),\qquad S_{new}=O(n).
\]

Với k lần cập nhật và giữ tất cả phiên bản, lượng dữ liệu có thể lên tới O(kn), chưa tính overhead của đối tượng và allocator.

### 3.1. Ví dụ với list

~~~python
version_0 = [10, 20, 30, 40]
version_1 = version_0.copy()
version_1[1] = 99

assert version_0 == [10, 20, 30, 40]
assert version_1 == [10, 99, 30, 40]
~~~

List mới có mảng tham chiếu riêng. Thay một vị trí trong version_1 không làm đổi version_0.

### 3.2. Shallow copy và deep copy

list.copy() là shallow copy: nó sao chép mảng chứa tham chiếu, nhưng các object bên trong vẫn được chia sẻ.

~~~python
original = [{"tags": ["red"]}, {"tags": ["blue"]}]
shallow = original.copy()

shallow[0]["tags"].append("large")

assert original[0]["tags"] == ["red", "large"]
~~~

Thay đổi object lồng bên trong tác động đến cả hai list vì chúng cùng trỏ tới dictionary và list con.

copy.deepcopy() cố gắng sao chép cả object graph:

~~~python
import copy

original = [{"tags": ["red"]}, {"tags": ["blue"]}]
independent = copy.deepcopy(original)
independent[0]["tags"].append("large")

assert original[0]["tags"] == ["red"]
assert independent[0]["tags"] == ["red", "large"]
~~~

Deep copy có thể tốn O(size of reachable object graph), phải xử lý vòng tham chiếu, custom copy hooks và object không thể sao chép. Nó cũng có thể sao chép nhiều dữ liệu không thực sự cần thay đổi.

### 3.3. Khi full copy là lựa chọn hợp lý

Full copy không phải lúc nào cũng xấu:

- Cấu trúc nhỏ, n thấp.
- Phiên bản chỉ tạo thỉnh thoảng.
- Cần bản sao độc lập để đưa sang thành phần khác.
- Cấu trúc mutable khó chuyển thành persistent.
- Chi phí sao chép đơn giản hơn chi phí quản lý phiên bản.

Đo đạc workload thực tế trước khi tăng độ phức tạp của thiết kế.

## 4. Chia sẻ cấu trúc (structural sharing)

Structural sharing là kỹ thuật nhiều phiên bản cùng tham chiếu các node immutable không thay đổi.

Thay vì sao chép toàn bộ, ta chỉ tạo các node mới ở vùng cần cập nhật. Các nhánh còn lại được dùng chung.

~~~text
Phiên bản v0:                  Phiên bản v1 sau khi thay đổi nhánh trái:

          A                                  A'
         / \                                /  \
        B   C                              B'   C
       / \   \                            / \   \
      D   E   F                          D   E'  F

Node A', B', E' là node mới.
Node C, D, F được chia sẻ giữa v0 và v1.
~~~

Đường đi từ root đến vùng thay đổi được sao chép; các subtree không nằm trên đường đó giữ nguyên identity và được tái sử dụng.

### 4.1. Path copying

Với cây tìm kiếm nhị phân, tìm một khóa đi qua một đường từ root tới node đích. Khi cập nhật:

1. Giữ nguyên các node không nằm trên đường đi.
2. Tạo node mới cho node đích hoặc vị trí chèn.
3. Khi đệ quy quay lui, tạo node cha mới trỏ tới child mới và child cũ không đổi.
4. Root mới trở thành điểm vào của phiên bản mới.

Nếu đường đi có h node, một lần cập nhật tạo O(h) node mới. Những subtree ngoài đường đi được chia sẻ.

### 4.2. Root là phiên bản

Một root pointer xác định toàn bộ phiên bản:

~~~text
roots:
  v0 -> root_0
  v1 -> root_1
  v2 -> root_2

root_0, root_1, root_2 có thể trỏ tới các node chung.
~~~

Giữ root cũ là giữ được snapshot cũ. Không cần sao chép toàn bộ cây để tạo snapshot.

## 5. Ví dụ trực quan: cập nhật một nhánh

Giả sử cây tìm kiếm có các khóa:

~~~text
             8
           /   \
          3     12
         / \    / \
        1   6  10  14
~~~

Chèn khóa 4. Đường tìm kiếm là 8 → 3 → 6 → nhánh trái rỗng. Persistent update tạo:

~~~text
v0:                          v1:

             8                 8'
           /   \             /    \
          3     12          3'     12
         / \    / \        / \     / \
        1   6  10  14     1   6'  10 14
                              /
                             4
~~~

Root 8, node 3 và node 6 trên đường cập nhật được thay bằng bản mới. Nhánh phải bắt đầu ở 12 và các node 10, 14 được chia sẻ nguyên vẹn.

Nếu v0 vẫn được giữ, tìm kiếm trong v0 không thể nhìn thấy khóa 4. v1 có khóa 4 mà không làm thay đổi v0.

## 6. Độ phức tạp của full copy và structural sharing

Gọi:

- n: số phần tử trong cấu trúc.
- h: chiều cao cây.
- k: số phiên bản cập nhật được giữ.

| Cách tạo phiên bản | Thời gian mỗi update | Node/dữ liệu mới mỗi update | Giữ k phiên bản |
| --- | --- | --- | --- |
| Full copy | O(n) | O(n) | O(kn) |
| Path copying trên BST | O(h) | O(h) | O(n + kh) |
| Path copying trên cây cân bằng | O(log n) | O(log n) | O(n + k log n) |

Các công thức là cận số node/dữ liệu được tạo trong mô hình tương ứng, không bao gồm chi phí payload hoặc metadata phụ.

### 6.1. Vì sao h quan trọng?

Path copying chỉ sao chép đường đi. Nếu BST bị lệch thành một danh sách:

~~~text
1
 \
  2
   \
    3
     \
      4
       \
        5
~~~

h = O(n), nên update vẫn có thể tạo O(n) node mới. Muốn bảo đảm O(log n), cần cây cân bằng hoặc cấu trúc có chiều cao bị chặn.

### 6.2. Tổng bộ nhớ không luôn là O(n + k log n)

Nếu mỗi phiên bản được tạo từ phiên bản trước và mỗi update chỉ tạo O(h) node, tổng số node đã tạo tối đa tăng theo tổng số node mới. Nhưng khi xóa root cũ, một số node có thể trở thành không còn được tham chiếu và được thu hồi.

Trong runtime có garbage collection hoặc reference counting, bộ nhớ thực tế phụ thuộc vào số phiên bản còn sống và graph các node mà chúng giữ lại. Không phải mọi node từng tạo đều phải tồn tại mãi.

## 7. Persistent binary search tree

Ta dùng một binary search tree (BST) để minh họa path copying. Mỗi node là immutable:

- key không đổi sau khi tạo.
- left và right luôn trỏ tới node immutable hoặc None.
- Không có thao tác sửa trực tiếp child của node.

Quy tắc BST:

\[
keys(left)<key<keys(right).
\]

Một lần insert hoặc delete trả về root mới. Root cũ và toàn bộ cây cũ vẫn hợp lệ.

### 7.1. Node bất biến

~~~python
from __future__ import annotations
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Node:
    key: int
    left: Node | None = None
    right: Node | None = None
~~~

frozen=True chặn phép gán lại field của Node. slots=True giảm một phần overhead object và ngăn tạo thuộc tính tùy ý.

### 7.2. Tìm kiếm và minimum

~~~python
def contains(node: Node | None, key: int) -> bool:
    current = node
    while current is not None:
        if key == current.key:
            return True
        if key < current.key:
            current = current.left
        else:
            current = current.right
    return False


def minimum_node(node: Node) -> Node:
    current = node
    while current.left is not None:
        current = current.left
    return current
~~~

Tìm kiếm không tạo node và không thay đổi cây.

### 7.3. Insert bằng path copying

~~~python
def insert_node(node: Node | None, key: int) -> Node:
    if node is None:
        return Node(key)

    if key == node.key:
        return node

    if key < node.key:
        new_left = insert_node(node.left, key)
        if new_left is node.left:
            return node
        return Node(node.key, new_left, node.right)

    new_right = insert_node(node.right, key)
    if new_right is node.right:
        return node
    return Node(node.key, node.left, new_right)
~~~

Ở mỗi bước, chỉ tạo node cha mới nếu child thực sự thay đổi. Child còn lại được truyền nguyên tham chiếu cũ.

Nếu khóa đã tồn tại, hàm trả về đúng node cũ. Không có lý do tạo phiên bản cây mới khi nội dung không đổi.

### 7.4. Delete bằng path copying

~~~python
def delete_node(node: Node | None, key: int) -> Node | None:
    if node is None:
        return None

    if key < node.key:
        new_left = delete_node(node.left, key)
        if new_left is node.left:
            return node
        return Node(node.key, new_left, node.right)

    if key > node.key:
        new_right = delete_node(node.right, key)
        if new_right is node.right:
            return node
        return Node(node.key, node.left, new_right)

    # Đã tìm thấy node cần xóa.
    if node.left is None:
        return node.right
    if node.right is None:
        return node.left

    # Có hai con: thay key bằng successor trong cây con phải.
    successor = minimum_node(node.right)
    new_right = delete_node(node.right, successor.key)
    return Node(successor.key, node.left, new_right)
~~~

Khi node có một hoặc không có child, hàm có thể trả thẳng subtree còn lại. Subtree đó được chia sẻ nguyên vẹn, không cần tạo node mới.

Khi node có hai child, ta tìm successor là node nhỏ nhất trong cây con phải. Root mới dùng key của successor, giữ nguyên cây con trái và tạo phiên bản mới của cây con phải sau khi xóa successor.

### 7.5. Phiên bản có root riêng

~~~python
@dataclass(frozen=True, slots=True)
class Version:
    root: Node | None = None

    @classmethod
    def from_values(cls, values):
        version = cls()
        for value in values:
            version = version.insert(value)
        return version

    def contains(self, key):
        return contains(self.root, key)

    def insert(self, key):
        return Version(insert_node(self.root, key))

    def delete(self, key):
        return Version(delete_node(self.root, key))

    def inorder(self):
        result = []

        def visit(node):
            if node is None:
                return
            visit(node.left)
            result.append(node.key)
            visit(node.right)

        visit(self.root)
        return tuple(result)
~~~

Version là một handle bất biến tới root. Hai Version có thể chứa cùng root hoặc các root khác nhau có nhiều node chung.

Các đoạn mã dùng cú pháp type union bằng dấu | và dataclass slots, nên cần Python 3.10 trở lên. BST trong ví dụ cố ý không tự cân bằng để làm rõ path copying; nó có worst-case height O(n). Với dữ liệu lớn hoặc thứ tự chèn bất lợi, hãy dùng persistent AVL/Red-black tree hoặc một cấu trúc persistent có bảo đảm chiều cao. Các hàm đệ quy cũng có thể chạm giới hạn recursion của Python nếu cây quá sâu.

## 8. Tạo hai phiên bản từ cùng một gốc

~~~python
v0 = Version.from_values([8, 3, 12, 1, 6, 10, 14])
v1 = v0.insert(4)
v2 = v0.insert(13)

assert v0.inorder() == (1, 3, 6, 8, 10, 12, 14)
assert v1.inorder() == (1, 3, 4, 6, 8, 10, 12, 14)
assert v2.inorder() == (1, 3, 6, 8, 10, 12, 13, 14)
~~~

v1 và v2 cùng bắt đầu từ v0 nhưng tạo hai nhánh lịch sử khác nhau. v1 có khóa 4; v2 có khóa 13. Cả hai đều không làm thay đổi v0.

### 8.1. Kiểm tra structural sharing bằng identity

~~~python
# Chèn 4 chỉ thay đổi đường đi bên trái.
assert v1.root.right is v0.root.right

# Chèn 13 chỉ thay đổi đường đi bên phải.
assert v2.root.left is v0.root.left

# Một subtree không nằm trên đường cập nhật vẫn được chia sẻ.
assert v1.root.right.left is v0.root.right.left
~~~

Toán tử is kiểm tra hai biến có trỏ tới cùng object hay không. Đây là bằng chứng trực tiếp rằng các subtree không đổi được dùng chung, thay vì chỉ có giá trị bằng nhau.

### 8.2. Delete vẫn giữ phiên bản cũ

~~~python
v3 = v1.delete(3)

assert v1.contains(3) is True
assert v3.contains(3) is False
assert v0.contains(4) is False
assert v1.contains(4) is True
~~~

Delete tạo root mới. Các phiên bản v0, v1 và v2 vẫn đọc được như trước.

### 8.3. Thao tác không làm thay đổi dữ liệu

~~~python
same_after_duplicate = v0.insert(8)
same_after_missing_delete = v0.delete(999)

assert same_after_duplicate.root is v0.root
assert same_after_missing_delete.root is v0.root
~~~

Khi insert một khóa đã có hoặc delete một khóa vắng mặt, hàm giữ nguyên root. Đây là tối ưu quan trọng giúp không tạo node vô ích.

## 9. Root history là một đồ thị phiên bản

Một lịch sử chỉ có một nhánh có thể được biểu diễn như linked list các root:

~~~text
v0 -> v1 -> v2 -> v3
~~~

Nhưng khi người dùng Undo rồi thử một hướng khác, lịch sử có nhánh:

~~~text
             v1 -- v2
            /
v0 --------+
            \
             vA -- vB
~~~

Mỗi cạnh có thể đại diện cho một thao tác tạo phiên bản. Mỗi node lịch sử giữ root tương ứng.

### 9.1. Undo và Redo

- Undo: chuyển con trỏ current về root của phiên bản trước.
- Redo: chuyển current tới một phiên bản con đã ghi nhận.
- Branch: tạo phiên bản mới từ bất kỳ root cũ nào.
- Checkout: chuyển current tới root được chọn.

Nếu các root là immutable, Undo không cần chạy ngược thao tác để phục hồi dữ liệu; chỉ cần đổi root hiện hành.

### 9.2. Lưu lịch sử thao tác hay lưu root?

Hai cách có mục tiêu khác nhau:

- **Command/event history:** lưu các thao tác và phát lại để dựng trạng thái.
- **Persistent roots:** lưu các root của snapshot; truy cập phiên bản trực tiếp.

Hệ thống có thể kết hợp cả hai: log thao tác để audit, snapshot để phục hồi nhanh.

## 10. Structural sharing trong các cấu trúc khác

Path copying không chỉ dùng cho BST. Mấu chốt là cấu trúc phải có các phần con độc lập có thể được tham chiếu lại mà không bị sửa.

### 10.1. Persistent linked list

Một danh sách liên kết đơn immutable có thể chia sẻ đuôi:

~~~text
v0:  3 -> 5 -> 8 -> None

v1:  1 -> 3 -> 5 -> 8 -> None
          ^^^^^^^^^^^^^^^
          tail được chia sẻ
~~~

Thêm đầu danh sách chỉ tạo một node mới:

\[
prepend(x,L)=Node(x,L).
\]

Chi phí O(1) thời gian và O(1) node mới. Nhưng cập nhật phần tử ở vị trí i thường phải tạo lại i node đầu danh sách.

### 10.2. Persistent vector

Mảng thông thường lưu các phần tử trong vùng liên tục. Thay một phần tử thường cần sao chép O(n) phần tử hoặc tham chiếu để giữ phiên bản cũ.

Persistent vector thường dùng trie nhiều nhánh:

- Mỗi node nội bộ trỏ tới một nhóm node con.
- Chỉ sao chép các node trên đường từ root tới vị trí cần thay.
- Các nhánh còn lại được chia sẻ.

Với branching factor cố định B, chiều cao xấp xỉ \(\log_B n\). Một cập nhật thay phần tử có thể tạo O(log_B n) node mới thay vì sao chép cả vector.

### 10.3. Persistent map và set

Persistent map/set có thể dùng:

- Hash Array Mapped Trie (HAMT), chia khóa băm thành các đoạn bit.
- Cây tìm kiếm cân bằng bất biến.
- B-tree hoặc trie bất biến.

Các cấu trúc này thường sao chép đường đi và chia sẻ các nhánh không đổi. HAMT phù hợp map/set tra cứu theo hash; cây có thứ tự phù hợp predecessor/successor và range query.

### 10.4. Rope và cây chuỗi

Một chuỗi lớn có thể được chia thành các đoạn ở lá của cây rope. Khi nối hoặc thay một đoạn, chỉ cần tạo node mới dọc đường đi và chia sẻ các đoạn không đổi.

Rope phù hợp thao tác chỉnh sửa chuỗi lớn, nơi sao chép toàn bộ chuỗi sau mỗi ký tự sẽ quá tốn kém.

## 11. Ví dụ persistent linked list

~~~python
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Cons:
    value: int
    tail: Cons | None = None


def prepend(value, head):
    return Cons(value, head)


def to_tuple(head):
    values = []
    current = head
    while current is not None:
        values.append(current.value)
        current = current.tail
    return tuple(values)


v0 = Cons(3, Cons(5, Cons(8)))
v1 = prepend(1, v0)
v2 = prepend(0, v0)

assert to_tuple(v0) == (3, 5, 8)
assert to_tuple(v1) == (1, 3, 5, 8)
assert to_tuple(v2) == (0, 3, 5, 8)

assert v1.tail is v0
assert v2.tail is v0
~~~

v1 và v2 tạo hai đầu danh sách khác nhau nhưng cùng trỏ tới tail v0. Đây là structural sharing ở dạng đơn giản nhất.

## 12. Copy-on-write khác structural sharing như thế nào?

Hai kỹ thuật đều trì hoãn việc sao chép dữ liệu, nhưng cơ chế khác nhau.

| Đặc điểm | Structural sharing | Copy-on-write (COW) |
| --- | --- | --- |
| Mô hình thường gặp | Node immutable và phiên bản persistent | Bản sao có thể sửa, chia sẻ cho tới lần ghi |
| Khi đọc | Nhiều phiên bản cùng đọc node | Các bản sao cùng đọc vùng dữ liệu |
| Khi ghi | Tạo node mới dọc đường cập nhật | Sao chép page/buffer/đối tượng bị ghi rồi sửa bản riêng |
| Đơn vị chia sẻ | Node, subtree, trie branch | Page, block, buffer hoặc object |
| Bất biến | Dữ liệu đã công bố không bị sửa | Bản sao giữ ngữ nghĩa mutable; copy phát sinh khi ghi |

### 12.1. COW ở hệ điều hành

Khi tạo process bằng cơ chế fork trên một số hệ điều hành, các page bộ nhớ ban đầu có thể được chia sẻ. Khi một process ghi vào page được chia sẻ, hệ điều hành tạo bản sao page đó rồi cho phép ghi lên bản riêng.

Đây là copy-on-write ở mức page. Ứng dụng vẫn nhìn thấy không gian bộ nhớ riêng của process.

### 12.2. COW trong thư viện

Một thư viện có thể cung cấp object có giao diện mutable nhưng trì hoãn sao chép buffer cho tới khi một bản sao được sửa. Người dùng cần hiểu rõ thời điểm copy và chi phí phát sinh.

### 12.3. Khi nào chọn kỹ thuật nào?

- Chọn structural sharing khi thiết kế được cấu trúc immutable và cần giữ nhiều snapshot/version.
- Chọn COW khi cần giao diện mutable hoặc muốn chia sẻ buffer lớn cho tới khi có ghi.
- Chọn full copy khi dữ liệu nhỏ hoặc cần cách ly hoàn toàn đơn giản.

## 13. Snapshot và MVCC trong cơ sở dữ liệu

Multi-Version Concurrency Control (MVCC) cho phép nhiều giao dịch đọc các phiên bản dữ liệu khác nhau:

- Reader đang chạy có thể tiếp tục thấy snapshot tại thời điểm bắt đầu.
- Writer tạo phiên bản mới hoặc ghi các bản ghi mới theo cơ chế của database.
- Khi commit, giao dịch mới trở nên nhìn thấy theo quy tắc isolation.
- Các phiên bản cũ chỉ được thu hồi khi không còn transaction nào cần đọc.

Một số hệ thống dùng page version, copy-on-write tree hoặc cấu trúc persistent để hỗ trợ snapshot. Chi tiết triển khai khác nhau theo database; không phải mọi MVCC đều dùng cùng một kỹ thuật structural sharing.

### 13.1. Ví dụ snapshot

~~~text
Thời gian ---->

Reader R1:  begin ---- đọc snapshot S0 ---------------- commit
Writer W:          begin -- tạo phiên bản S1 -- commit
Reader R2:                                begin -- đọc S1 -- commit

R1 tiếp tục thấy S0.
R2 bắt đầu sau commit nên thấy S1.
~~~

Persistent structures làm cho việc giữ root snapshot đơn giản: reader giữ root của phiên bản mà nó đã chọn. Writer tạo root mới và publish root đó theo cơ chế đồng bộ phù hợp.

### 13.2. Thu hồi phiên bản cũ

Không thể xóa node cũ ngay khi có root mới, vì reader hoặc nhánh lịch sử khác có thể còn tham chiếu tới nó. Cần cơ chế quản lý vòng đời như:

- Reference counting.
- Garbage collection.
- Epoch-based reclamation.
- Hazard pointers hoặc cơ chế reclamation khác trong hệ thống concurrent.

Chỉ thu hồi node khi chắc chắn không còn reader/version hợp lệ nào sử dụng nó.

## 14. Lợi ích của structural sharing

### 14.1. Giữ snapshot rẻ hơn

Tạo một phiên bản mới chỉ cần cấp phát các node trên đường cập nhật. Root cũ vẫn giữ nguyên.

### 14.2. Undo/Redo tự nhiên

Undo chỉ cần chuyển về root trước. Redo hoặc branch có thể giữ root sau mà không phải chạy lại toàn bộ thao tác.

### 14.3. Đọc đồng thời an toàn hơn

Nếu node thực sự immutable, nhiều reader có thể đọc cùng node mà không cần khóa bảo vệ việc sửa node. Việc publish root mới và quản lý vòng đời vẫn cần đồng bộ đúng.

### 14.4. So sánh phiên bản

Hai phiên bản có thể chia sẻ phần lớn node. Khi cần diff, có thể bỏ qua subtree có cùng identity hoặc hash nội dung, rồi chỉ đi sâu vào vùng khác nhau.

Identity bằng nhau là bằng chứng mạnh rằng đó là cùng node. Identity khác nhau không chứng minh nội dung khác, vì hai node riêng có thể chứa giá trị bằng nhau.

### 14.5. Branching và thử nghiệm

Có thể tạo nhiều nhánh từ một snapshot:

- Thử nhiều cấu hình.
- Tìm kiếm nhiều trạng thái trong thuật toán.
- Tạo nhánh chỉnh sửa trong editor.
- So sánh các phương án mà không cần clone toàn bộ dữ liệu.

## 15. Chi phí và giới hạn

Structural sharing giảm lượng dữ liệu phải sao chép, nhưng không làm chi phí bằng 0.

### 15.1. Node allocation

Mỗi update vẫn tạo node mới trên đường đi. Nếu update rất thường xuyên, lượng allocation và áp lực garbage collector có thể lớn.

### 15.2. Indirection và cache locality

Node-based structures dùng nhiều con trỏ. Việc duyệt có thể gây cache miss và locality kém hơn mảng liên tục. Một cấu trúc dùng ít bộ nhớ hơn vẫn có thể chậm hơn do pointer chasing.

### 15.3. Giữ nhiều root

Giữ root của mọi phiên bản sẽ giữ sống tất cả node còn reachable từ những root đó. Nếu ứng dụng giữ snapshot quá lâu, bộ nhớ có thể tăng đáng kể.

### 15.4. Update rộng

Một thao tác thay đổi hầu hết cấu trúc có thể phải tạo lại phần lớn node. Structural sharing có lợi nhất khi mỗi update thay đổi một vùng nhỏ so với tổng dữ liệu.

### 15.5. Payload lớn

Path copying thường chia sẻ payload ở node không đổi. Nhưng nếu payload mutable hoặc phải copy cùng node, chi phí có thể tăng mạnh. Hãy tách rõ key/value, node và object được tham chiếu.

## 16. Bất biến nông và bất biến sâu

Một node frozen không tự động làm mọi object mà nó tham chiếu trở thành immutable.

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class Record:
    tags: list[str]


record = Record(["red"])
record.tags.append("large")  # Vẫn sửa được list bên trong.
~~~

Field tags không thể được gán sang một list khác, nhưng list hiện tại vẫn mutable. Đây là **shallow immutability**.

Để structural sharing an toàn, dữ liệu được chia sẻ phải immutable một cách đệ quy hoặc được bảo vệ bằng giao thức ownership:

- Dùng tuple thay cho list.
- Dùng frozenset thay cho set.
- Dùng immutable map/set.
- Chuyển payload mutable thành immutable snapshot trước khi gắn vào node.
- Không trả tham chiếu mutable nội bộ cho caller.

Nếu hai phiên bản chia sẻ node nhưng một caller sửa object payload dùng chung, cả hai phiên bản có thể bị ảnh hưởng dù node ngoài là frozen.

## 17. Aliasing và ownership

Aliasing xảy ra khi nhiều biến hoặc nhiều phiên bản cùng tham chiếu một object.

Aliasing tự nó không phải lỗi. Structural sharing chủ động tạo alias giữa các phiên bản. Lỗi xuất hiện khi một alias có thể sửa object mà alias khác đang dựa vào.

### 17.1. Ví dụ aliasing nguy hiểm

~~~python
shared_tags = ["stable"]
record_a = Record(shared_tags)
record_b = Record(shared_tags)

shared_tags.append("changed")
assert record_a.tags == ["stable", "changed"]
assert record_b.tags == ["stable", "changed"]
~~~

Cả hai record nhìn thấy thay đổi vì chúng cùng tham chiếu một list.

### 17.2. Ownership rules

Để chia sẻ an toàn, có thể dùng một trong các quy tắc:

- Object được chia sẻ là immutable.
- Chỉ một owner được phép sửa; owner khác chỉ có quyền đọc.
- Trước khi sửa, caller phải clone object theo copy-on-write.
- API chỉ trả bản sao hoặc view không cho phép sửa nội bộ.

Trong persistent tree, cách đơn giản nhất là dùng node và payload immutable.

### 17.3. Đừng nhầm equality với identity

- a == b: hai object có giá trị bằng nhau theo quy tắc equality.
- a is b: hai tên cùng tham chiếu một object.

Structural sharing nói về identity. Hai node có thể == nhưng không is; khi đó chúng không được chia sẻ vật lý.

## 18. Quản lý vòng đời phiên bản

Mỗi root được giữ lại làm cho mọi node reachable từ root đó tiếp tục sống. Khi một phiên bản không còn cần thiết, bỏ tham chiếu tới root để runtime có cơ hội thu hồi những node chỉ phiên bản đó sử dụng.

~~~text
v0 root ----\
             \---- shared subtree
v1 root -----/

v2 root -------- unique branch
~~~

Nếu bỏ v2 root và không có root nào khác trỏ tới nhánh unique branch, nhánh đó có thể được thu hồi. Shared subtree vẫn sống vì v0 và v1 còn tham chiếu.

### 18.1. Reference counting

Trong reference counting, một object được thu hồi khi số tham chiếu về 0. Cách này phù hợp với graph không có chu trình; chu trình tham chiếu cần collector hỗ trợ riêng.

### 18.2. Garbage collection

Garbage collector đánh dấu các object reachable từ root sống và thu hồi phần còn lại. Persistent graph có thể có nhiều đường tham chiếu tới cùng một node; collector xử lý reachability thay vì đếm node theo từng phiên bản.

### 18.3. Chính sách giữ lịch sử

Ứng dụng thường cần giới hạn số phiên bản giữ lại:

- Giữ một số lượng snapshot gần nhất.
- Giữ snapshot theo mốc thời gian.
- Giữ phiên bản được gắn nhãn hoặc đang được reader sử dụng.
- Gộp lịch sử cũ thành snapshot hoặc log nén.

Không nên giữ mọi root vô thời hạn nếu dữ liệu liên tục tăng.

## 19. Serialization và lưu trữ bền vững

Persistent data structure trong RAM không tự động trở thành dữ liệu bền vững khi process tắt.

Nếu serialize từng phiên bản độc lập thành một cây JSON đầy đủ, structural sharing có thể bị mất: cùng một subtree được ghi lặp nhiều lần.

Một số cách giữ được tính chia sẻ khi lưu:

- Serialize graph có ID node và tham chiếu node dùng chung.
- Lưu node theo content hash (content-addressed storage).
- Dùng append-only log và root manifest.
- Tạo snapshot định kỳ và lưu delta giữa các phiên bản.

Khi đọc lại, cần khôi phục các tham chiếu chung và xác minh node bất biến. Nếu chỉ cần một phiên bản cuối, serialize thành cấu trúc phẳng có thể đơn giản và phù hợp hơn.

### 19.1. Content-addressed node

Một node có thể được định danh bằng hash của nội dung và hash/ID của child:

\[
id(node)=H(key,id(left),id(right)).
\]

Hai node có cùng nội dung và cùng child ID có thể dùng chung một ID. Đây là nền tảng của một số hệ thống lưu trữ bất biến và Merkle DAG.

Hash ID cần có encoding chuẩn, domain separation và xử lý collision theo yêu cầu độ tin cậy. Hash không thay thế kiểm tra nội dung khi hệ thống cần bảo đảm nghiêm ngặt.

## 20. Kiểm thử persistent structures

Một persistent structure cần kiểm thử hai nhóm thuộc tính:

1. Giá trị của từng phiên bản đúng sau thao tác.
2. Các phiên bản cũ không bị thay đổi và các node không đổi được chia sẻ.

### 20.1. Kiểm tra phiên bản cũ

~~~python
base = Version.from_values([2, 4, 6, 8])
snapshot = base.inorder()

updated = base.insert(5)
updated = updated.delete(2)

assert base.inorder() == snapshot
assert updated.inorder() == (4, 5, 6, 8)
~~~

### 20.2. Kiểm tra structural sharing

~~~python
base = Version.from_values([8, 3, 12, 1, 6, 10, 14])
changed = base.insert(4)

assert changed.root is not base.root
assert changed.root.right is base.root.right
assert changed.root.left is not base.root.left
~~~

### 20.3. Đối chiếu với mô hình mutable chính xác

~~~python
versions = [Version()]
references = [set()]

operations = [
    ("insert", 5),
    ("insert", 2),
    ("insert", 9),
    ("delete", 5),
    ("insert", 7),
]

for operation, key in operations:
    old_version = versions[-1]
    old_reference = references[-1]

    if operation == "insert":
        new_version = old_version.insert(key)
        new_reference = old_reference | {key}
    else:
        new_version = old_version.delete(key)
        new_reference = old_reference - {key}

    versions.append(new_version)
    references.append(new_reference)

for version, reference in zip(versions, references):
    assert set(version.inorder()) == reference
~~~

Mỗi snapshot được đối chiếu với set chuẩn tương ứng. Quan trọng là test không chỉ kiểm tra phiên bản cuối; cần xác minh mọi phiên bản cũ vẫn đúng.

### 20.4. Property-based testing

Với test sinh ngẫu nhiên, tạo nhiều chuỗi insert/delete, lưu root sau mỗi bước và so sánh với bản set tham chiếu. Thêm các trường hợp:

- Chèn khóa đã có.
- Xóa khóa vắng mặt.
- Xóa root có hai child.
- Xóa node có một child hoặc không có child.
- Chèn theo thứ tự tăng/giảm khiến BST lệch.
- Tạo nhiều nhánh từ cùng một phiên bản.
- Bỏ một số root và giữ các root còn lại.

## 21. Chọn full copy hay structural sharing?

Hãy chọn dựa trên cấu trúc dữ liệu và workload:

| Điều kiện | Full copy | Structural sharing |
| --- | --- | --- |
| Dữ liệu nhỏ | Thường đơn giản và đủ nhanh | Có thể là phức tạp không cần thiết |
| Update thay đổi gần như toàn bộ dữ liệu | Có thể hợp lý | Ít node được chia sẻ |
| Update chỉ thay một nhánh nhỏ | Sao chép dư nhiều dữ liệu | Rất phù hợp |
| Cần nhiều snapshot/branch | Bộ nhớ tăng nhanh | Có thể tiết kiệm đáng kể |
| Cấu trúc mảng liên tục | Dễ triển khai, copy O(n) | Cần persistent vector/trie |
| Cây/trie immutable | Không tận dụng được nhánh chung | Path copying tự nhiên |
| Cần tương thích API mutable | Dễ hơn | Cần wrapper hoặc thiết kế lại |

### 21.1. Câu hỏi trước khi quyết định

1. Mỗi phiên bản có bao nhiêu phần tử?
2. Một update thường thay đổi bao nhiêu phần?
3. Có cần giữ bao nhiêu phiên bản cùng lúc?
4. Cấu trúc có thể biểu diễn bằng node immutable không?
5. Chiều cao cây có được kiểm soát không?
6. Payload có mutable hay có external resource?
7. Runtime thu hồi object theo cơ chế nào?
8. Chi phí pointer chasing có ảnh hưởng latency không?
9. Có cần serialize hoặc chia sẻ phiên bản qua process/network?

Nếu update thay đổi một phần nhỏ, có nhiều reader và cần snapshot cũ, structural sharing thường đáng cân nhắc. Nếu cấu trúc nhỏ hoặc update gần như thay toàn bộ, full copy có thể dễ hiểu và hiệu quả hơn.

## 22. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách tránh |
| --- | --- | --- |
| Sửa node đã được chia sẻ | Làm thay đổi nhiều phiên bản cùng lúc | Dùng node immutable |
| Chỉ dùng frozen dataclass nhưng payload là list/dict | Bất biến nông, aliasing vẫn xảy ra | Dùng payload immutable hoặc copy theo ownership |
| Nhầm shallow copy với deep copy | Object lồng bên trong vẫn dùng chung | Xác định rõ mức độc lập cần có |
| Sao chép toàn bộ cây cho một cập nhật nhỏ | Tốn O(n) thời gian và bộ nhớ | Path copying trên đường cập nhật |
| Tạo node mới ở mọi bước kể cả khi không đổi | Allocation thừa | Trả lại node cũ nếu child không đổi |
| Cho rằng mọi path copying đều O(log n) | BST lệch vẫn có O(n) height | Dùng balanced persistent tree nếu cần bound |
| Quên giữ root phiên bản cũ | Không thể quay lại snapshot | Lưu root trong version history |
| Giữ mọi root vô thời hạn | Node cũ không được thu hồi | Đặt retention policy |
| Nhầm identity với equality | Đánh giá sai mức chia sẻ | Dùng identity khi kiểm tra sharing |
| Serialize mỗi phiên bản thành bản đầy đủ | Mất lợi ích chia sẻ khi lưu | Serialize graph hoặc content-addressed nodes |
| Xem persistence là durability | Mất dữ liệu khi process tắt | Kết hợp storage/log bền vững |
| Coi structural sharing giống COW | Dự đoán sai thời điểm copy | Phân biệt immutable path copying và mutable COW |
| Bỏ qua chi phí pointer chasing | Latency cao dù allocation thấp | Benchmark cache locality và workload |

## 23. Mini project: lịch sử phiên bản cấu hình

**Bối cảnh:** Một dịch vụ lưu cấu hình theo dạng cây key/value. Người vận hành có thể tạo phiên bản mới, thử nhiều thay đổi từ cùng một snapshot, so sánh phiên bản và quay lại cấu hình cũ.

### 23.1. Yêu cầu

- Mỗi phiên bản có root riêng.
- Cấu trúc node immutable.
- Cập nhật một key tạo phiên bản mới bằng path copying.
- Phiên bản cũ vẫn truy vấn được.
- Có thể tạo hai nhánh từ cùng một root.
- Subtree không đổi phải được chia sẻ.
- Có chính sách giữ và bỏ root lịch sử.

### 23.2. Bất biến

- Không sửa node đã được công bố.
- Mỗi root xác định một snapshot nhất quán.
- Node mới chỉ được tạo trên đường cập nhật.
- Subtree không đổi giữ nguyên identity.
- Payload được chia sẻ phải immutable hoặc được quản lý ownership.
- Bỏ root chỉ giải phóng những node không còn reachable từ root nào khác.

### 23.3. Kịch bản thử

~~~python
initial = Version.from_values([8, 3, 12, 1, 6, 10, 14])

# Nhánh A thử thêm khóa 4.
branch_a = initial.insert(4)

# Nhánh B thử thêm khóa 13 từ cùng snapshot ban đầu.
branch_b = initial.insert(13)

assert initial.inorder() == (1, 3, 6, 8, 10, 12, 14)
assert branch_a.contains(4)
assert not branch_a.contains(13)
assert branch_b.contains(13)
assert not branch_b.contains(4)

# Hai nhánh cùng chia sẻ cây con không bị thay đổi.
assert branch_a.root.right is initial.root.right
assert branch_b.root.left is initial.root.left
~~~

### 23.4. Tiêu chí hoàn thành

Project đạt yêu cầu khi mọi phiên bản cho kết quả đúng, cập nhật không sửa root cũ, có bằng chứng identity về subtree được chia sẻ, và báo cáo phân tích số node mới theo chiều cao cây.

## 24. Bài tập tự luyện và gợi ý

### Bài 1 — Immutable

Một list được truyền cho hai biến. Một biến sửa phần tử. Biến còn lại có nhìn thấy thay đổi không?

**Gợi ý:** Có, vì cả hai tên trỏ tới cùng list mutable.

### Bài 2 — Persistence

Persistent data structure cần bảo đảm điều gì sau khi tạo phiên bản mới?

**Gợi ý:** Các phiên bản cũ vẫn truy cập được và giữ giá trị trước đó.

### Bài 3 — Full copy

Sao chép một mảng n phần tử để tạo phiên bản mới tốn thời gian bao nhiêu?

**Gợi ý:** O(n).

### Bài 4 — Shallow copy

Vì sao shallow copy của list chứa dictionary chưa độc lập hoàn toàn?

**Gợi ý:** Hai list vẫn tham chiếu cùng dictionary bên trong.

### Bài 5 — Deep copy

Deep copy có luôn rẻ hơn structural sharing không?

**Gợi ý:** Không; nó có thể sao chép toàn bộ object graph.

### Bài 6 — Path copying

Khi update một node trong BST, cần sao chép phần nào?

**Gợi ý:** Các node trên đường từ root tới vùng thay đổi.

### Bài 7 — Subtree sharing

Một subtree không nằm trên đường cập nhật có thể được xử lý thế nào?

**Gợi ý:** Chia sẻ nguyên node giữa hai root.

### Bài 8 — Chi phí theo h

Path copying trên cây chiều cao h tạo bao nhiêu node mới theo cận trên?

**Gợi ý:** O(h).

### Bài 9 — Cây cân bằng

Nếu cây cân bằng, h thường là bao nhiêu?

**Gợi ý:** O(log n).

### Bài 10 — BST lệch

Nếu BST bị lệch thành danh sách, update path-copying có thể tốn bao nhiêu?

**Gợi ý:** O(n).

### Bài 11 — Root version

Vì sao một root pointer đủ để xác định phiên bản của cây immutable?

**Gợi ý:** Root dẫn tới toàn bộ các node tạo nên snapshot.

### Bài 12 — Branching

Có thể tạo hai phiên bản khác nhau từ cùng một root cũ không?

**Gợi ý:** Có; mỗi update trả về root mới và không sửa root nguồn.

### Bài 13 — Identity

Toán tử nào kiểm tra hai biến cùng tham chiếu một node trong Python?

**Gợi ý:** is.

### Bài 14 — Frozen dataclass

frozen=True có làm list nằm trong field trở nên immutable không?

**Gợi ý:** Không; nó chỉ chặn gán lại field.

### Bài 15 — Linked list

Thêm đầu persistent linked list tạo bao nhiêu node mới?

**Gợi ý:** Một node, O(1).

### Bài 16 — Persistent vector

Vì sao persistent vector thường dùng trie nhiều nhánh thay vì mảng liên tục?

**Gợi ý:** Chỉ sao chép đường tới phần tử cần thay.

### Bài 17 — COW

Copy-on-write thường sao chép dữ liệu vào thời điểm nào?

**Gợi ý:** Khi một bản sao chuẩn bị ghi lên vùng đang được chia sẻ.

### Bài 18 — MVCC

Vì sao reader cũ vẫn có thể thấy snapshot cũ sau khi writer commit?

**Gợi ý:** Reader giữ phiên bản/root mà nó bắt đầu đọc.

### Bài 19 — Reclamation

Khi nào một subtree dùng chung có thể được thu hồi?

**Gợi ý:** Khi không còn root sống nào tham chiếu tới nó.

### Bài 20 — Chọn phương án

Một cấu trúc nhỏ có 20 phần tử và chỉ tạo một snapshot. Full copy hay structural sharing có thể đơn giản hơn?

**Gợi ý:** Full copy có thể đủ đơn giản và hiệu quả; cần đo workload.

## 25. Checklist và tổng kết

Trước khi chọn hoặc triển khai nhiều phiên bản, hãy kiểm:

1. **Semantics:** dữ liệu cũ có cần giữ nguyên sau update?
2. **Immutability:** node và payload được chia sẻ có thực sự immutable?
3. **Copy level:** cần shallow copy hay deep copy?
4. **Update shape:** một update thay đổi bao nhiêu phần của cấu trúc?
5. **Path:** đường cập nhật dài bao nhiêu node?
6. **Balance:** chiều cao cây có được kiểm soát?
7. **Root:** mỗi phiên bản có root/handle riêng?
8. **Sharing:** subtree không đổi có giữ identity?
9. **No-op:** thao tác không đổi dữ liệu có giữ root cũ?
10. **Aliasing:** có object mutable nào bị chia sẻ ngoài ý muốn?
11. **History:** có chính sách giữ Undo/Redo và các nhánh?
12. **Reclamation:** node không còn reachable được thu hồi thế nào?
13. **Concurrency:** publish root và quản lý reader có an toàn?
14. **Serialization:** có giữ graph sharing khi lưu nếu cần?
15. **Performance:** đã đo allocation, memory, cache locality và latency?

### Những điểm cần nhớ

- Full copy tạo bản sao toàn bộ, thường tốn O(n) mỗi lần tạo phiên bản.
- Structural sharing dùng chung các node immutable không đổi giữa nhiều phiên bản.
- Path copying tạo node mới trên đường từ root tới vùng cập nhật, chi phí O(h).
- Cây cân bằng có h = O(log n); BST không cân bằng có worst-case h = O(n).
- Root pointer đại diện cho một phiên bản; nhiều root có thể tạo lịch sử phân nhánh.
- Persistent linked list có thể chia sẻ tail; persistent vector/map dùng trie hoặc cây.
- Copy-on-write trì hoãn copy cho tới khi ghi, khác với path copying trên node immutable.
- Frozen object không bảo đảm payload lồng bên trong immutable.
- Giữ root cũ giữ node reachable; cần chính sách thu hồi phiên bản.
- Persistence trong RAM không đồng nghĩa durability trên đĩa.

**Kết luận:** Sao chép toàn bộ là cách dễ hiểu để tạo snapshot độc lập nhưng thường tốn O(n) thời gian và bộ nhớ cho mỗi phiên bản. Structural sharing tận dụng tính bất biến: chỉ tạo node mới dọc đường cập nhật và chia sẻ các subtree không đổi. Với cây có chiều cao h, một update path-copying tạo O(h) node mới; nếu cây cân bằng, chi phí là O(log n). Root pointer cho phép giữ nhiều snapshot và tạo nhánh lịch sử mà không sửa dữ liệu cũ. Muốn lợi ích này an toàn, mọi node và payload được chia sẻ phải immutable hoặc tuân theo quy tắc ownership rõ ràng, đồng thời hệ thống cần quản lý vòng đời các root còn sống.
