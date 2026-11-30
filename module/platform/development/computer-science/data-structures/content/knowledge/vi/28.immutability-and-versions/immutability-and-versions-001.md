# Bất biến của cấu trúc sau khi tạo và bất biến của các phần tử bên trong

Một cấu trúc dữ liệu được gọi là **bất biến (immutable)** khi trạng thái của nó không thể bị thay đổi sau khi tạo. Thay vì sửa trực tiếp một danh sách, cây hoặc ánh xạ hiện có, thao tác cập nhật tạo ra một phiên bản mới chứa kết quả; phiên bản cũ vẫn giữ nguyên. Cách tổ chức này giúp nhiều phần của chương trình cùng đọc dữ liệu mà không phải lo một nơi khác âm thầm sửa nó.

Cần phân biệt hai điều thường bị gọi chung là “bất biến”. **Bất biến cấu trúc** nói rằng tập phần tử, thứ tự hoặc các liên kết của container không thay đổi. **Bất biến phần tử** nói rằng chính các đối tượng được container tham chiếu cũng không thể thay đổi. Một tuple có thể bất biến về cấu trúc nhưng vẫn chứa một list có thể sửa. Vì vậy, container bất biến chưa chắc tạo thành một giá trị bất biến sâu (deeply immutable).

Bài thuộc chương **Bất biến và phiên bản** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; đồng thời học bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này tập trung vào **bất biến của cấu trúc sau khi tạo và bất biến của các phần tử bên trong**, cùng aliasing, cập nhật tạo phiên bản mới và chia sẻ cấu trúc giữa các phiên bản.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích bất biến dữ liệu và phân biệt nó với bất biến thuật toán.
2. Phân biệt bất biến cấu trúc (container) với bất biến của các phần tử bên trong.
3. Nhận diện shallow immutability và deep immutability.
4. Giải thích vì sao một container bất biến vẫn có thể quan sát dữ liệu thay đổi.
5. Phân tích aliasing và tác động của việc nhiều biến cùng tham chiếu một đối tượng.
6. Phân biệt cập nhật tại chỗ với cập nhật tạo phiên bản mới.
7. Mô tả persistent data structure và structural sharing.
8. Cài đặt danh sách liên kết bất biến đơn giản bằng Python.
9. Giải thích path copying khi cập nhật một nhánh của cây bất biến.
10. Đánh giá thời gian, bộ nhớ và các đánh đổi của cấu trúc bất biến.
11. Xác định khi nào cần deep freeze, snapshot hoặc copy-on-write.
12. Chọn cấu trúc bất biến hay khả biến phù hợp với bài toán.

## 2. Bất biến dữ liệu là gì?

Một đối tượng bất biến có trạng thái được cố định sau khi tạo. Nếu muốn giá trị khác, chương trình tạo đối tượng khác:

```text
Phiên bản V0: [10, 20, 30]
          |
       cập nhật vị trí 1 thành 99
          |
          v
Phiên bản V1: [10, 99, 30]

V0 vẫn là [10, 20, 30]
```

Với dữ liệu khả biến (mutable), thao tác có thể thay đổi chính đối tượng đang được nhiều nơi tham chiếu. Với dữ liệu bất biến, một phép cập nhật được mô hình hóa như phép biến đổi từ giá trị cũ sang giá trị mới.

Điều này không có nghĩa chương trình không thể thay đổi trạng thái. Chương trình vẫn có thể gán một biến sang phiên bản mới:

```python
values = (10, 20, 30)
next_values = values[:1] + (99,) + values[2:]

print(values)       # (10, 20, 30)
print(next_values)  # (10, 99, 30)
```

Biến values không bị sửa; next_values trỏ tới giá trị mới.

## 3. Bất biến dữ liệu khác bất biến thuật toán

Trong cấu trúc dữ liệu, từ “invariant” còn có nghĩa là điều kiện luôn phải đúng trong suốt quá trình thao tác, ví dụ:

- Trong min-heap, khóa ở node cha không lớn hơn khóa của các con.
- Trong BST, mọi khóa ở cây con trái nhỏ hơn khóa node theo quy ước thứ tự.
- Trong queue, phần tử được lấy ra theo thứ tự FIFO.

Đó là **bất biến thuật toán/cấu trúc**: các điều kiện mà thao tác phải duy trì. Một heap khả biến vẫn có heap invariant; nó được phép đổi phần tử nhưng sau mỗi thao tác phải khôi phục thứ tự heap.

Ngược lại, **immutability** là thuộc tính về khả năng thay đổi trạng thái sau khi tạo. Một cây bất biến không sửa node cũ khi insert; nó tạo một cây phiên bản mới đồng thời giữ nguyên các node của phiên bản trước.

Hai khái niệm liên quan nhưng không đồng nghĩa:

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Invariant của cấu trúc | Điều kiện nào luôn phải đúng? | Heap parent ≤ child |
| Immutability | Đối tượng cũ có thể bị sửa sau khi tạo không? | Tuple không cho gán lại phần tử |
| Persistence | Phiên bản cũ có còn dùng được sau cập nhật không? | Hai root cùng tham chiếu các nhánh cây chưa đổi |

## 4. Hai lớp bất biến cần phân biệt

Một cấu trúc thường có ít nhất hai lớp:

**Lớp container (cấu trúc bên ngoài)**

- Phần tử nào đang nằm trong container?
- Thứ tự phần tử có thay đổi không?
- Liên kết giữa các node có thay đổi không?
- Có thể thêm, xóa hoặc thay thế phần tử không?

**Lớp phần tử (đối tượng bên trong)**

- Giá trị của từng phần tử có thể bị sửa không?
- Các thuộc tính của đối tượng có thể đổi không?
- Đối tượng có tham chiếu tới dữ liệu khả biến khác không?
- Một nơi khác có thể thay đổi đối tượng được container giữ không?

Ví dụ, tuple không cho thay phần tử ở vị trí 0, nhưng nếu phần tử đó là một list thì nội dung list vẫn có thể đổi.

## 5. Bốn tổ hợp giữa container và phần tử

| Container | Phần tử | Ví dụ | Có bất biến sâu? |
|---|---|---|---|
| Khả biến | Khả biến | list chứa các object có thể sửa | Không |
| Bất biến | Khả biến | tuple chứa list hoặc object mutable | Không |
| Khả biến | Bất biến | list các số nguyên hoặc chuỗi | Không; container vẫn đổi được |
| Bất biến | Bất biến | tuple các số nguyên/chuỗi bất biến | Có, nếu toàn bộ cây tham chiếu đều bất biến |

“Bất biến sâu” cần xét toàn bộ đối tượng có thể truy cập từ container, không chỉ lớp ngoài cùng. Nếu một phần tử giữ tham chiếu tới một object mutable khác, object đó cũng thuộc phạm vi cần xem xét.

## 6. Shallow immutability: container bất biến nhưng phần tử còn đổi

Trong Python, tuple là container bất biến về cấu trúc:

```python
items = ([1, 2], [3, 4])

# Không thể thay một phần tử của tuple:
# items[0] = [9, 9]  # TypeError

# Nhưng có thể sửa list mà tuple đang tham chiếu:
items[0].append(5)

print(items)
# ([1, 2, 5], [3, 4])
```

Tuple vẫn giữ nguyên hai tham chiếu theo đúng thứ tự, nhưng đối tượng list đầu tiên đã đổi nội dung. Đây là **shallow immutability**: lớp container không cho sửa cấu trúc trực tiếp, còn đối tượng bên trong vẫn khả biến.

Tương tự, một `@dataclass(frozen=True)` ngăn gán lại field, nhưng không tự đóng băng các object mà field tham chiếu.

## 7. Ví dụ frozen dataclass không phải deep freeze

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class UserProfile:
    user_id: int
    tags: list[str]


profile = UserProfile(7, ["student"])

# Không được gán lại field:
# profile.user_id = 8  # FrozenInstanceError

# Nhưng list tags vẫn mutable:
profile.tags.append("mentor")
print(profile.tags)
# ["student", "mentor"]
```

frozen=True bảo vệ việc gán field qua instance theo cơ chế của dataclass; nó không biến list thành tuple và cũng không bảo vệ object được tham chiếu từ field. Khi thiết kế API, tên gọi frozen không đủ để kết luận dữ liệu đã bất biến sâu.

## 8. Aliasing: nhiều biến cùng tham chiếu một đối tượng

Aliasing xảy ra khi nhiều biến hoặc nhiều container giữ tham chiếu tới cùng một object:

```python
source = [1, 2]
alias = source

alias.append(3)

print(source)  # [1, 2, 3]
```

Không có bản sao nào được tạo ở phép gán alias = source. Hai tên cùng trỏ tới một list. Vì vậy, thay đổi qua một tên được quan sát qua tên còn lại.

Aliasing trở nên khó phát hiện khi tham chiếu nằm sâu trong một cấu trúc:

```python
shared_tags = ["new"]
left = (shared_tags,)
right = (shared_tags,)

shared_tags.append("reviewed")

print(left)   # (["new", "reviewed"],)
print(right)  # (["new", "reviewed"],)
```

Hai tuple có cấu trúc bất biến nhưng cùng quan sát một list mutable. Đóng băng container không loại bỏ aliasing của phần tử.

## 9. Cập nhật tại chỗ và cập nhật tạo phiên bản mới

Có hai cách mô hình hóa thao tác cập nhật:

| Cách | Hành vi | Phiên bản cũ |
|---|---|---|
| In-place mutation | Sửa object đang tồn tại | Bị thay đổi |
| Immutable update | Tạo object biểu diễn trạng thái mới | Giữ nguyên |

Ví dụ với list:

```python
mutable_values = [4, 8, 12]
mutable_values[1] = 80
# Chính list ban đầu đã đổi.

immutable_values = (4, 8, 12)
updated_values = (
    immutable_values[:1] + (80,) + immutable_values[2:]
)
# immutable_values vẫn là (4, 8, 12).
```

Immutable update không bắt buộc phải sao chép mọi thứ. Cấu trúc dữ liệu persistent có thể chia sẻ các phần không đổi giữa phiên bản cũ và mới.

## 10. Deep immutability

Một giá trị bất biến sâu cần thỏa:

1. Container không thể thêm, xóa, đổi thứ tự hoặc thay liên kết sau khi tạo.
2. Mọi phần tử được tham chiếu cũng bất biến.
3. Các đối tượng lồng sâu bên trong các phần tử tiếp tục bất biến.
4. Không có đường tham chiếu nào cho phép code bên ngoài sửa trạng thái nội bộ.

Ví dụ đơn giản về dữ liệu bất biến sâu trong Python:

```python
record = (
    42,
    "active",
    ("math", "algorithms"),
    frozenset({"reader", "editor"}),
)
```

Các thành phần ở đây là số nguyên, chuỗi, tuple và frozenset; chúng đều bất biến. Nếu tuple chứa một custom object mutable, kết luận deep immutable sẽ không còn đúng.

Deep immutability là thuộc tính của toàn bộ đồ thị đối tượng có thể truy cập, không phải một cờ cấu hình duy nhất.

## 11. Chuyển dữ liệu khả biến thành biểu diễn bất biến

Một ứng dụng có thể cần nhận list/dict từ bên ngoài rồi tạo snapshot bất biến. Với dữ liệu chỉ gồm kiểu nguyên thủy và container chuẩn, có thể chuyển đệ quy:

```python
def deep_freeze(value):
    if value is None or isinstance(value, (bool, int, float, str, bytes)):
        return value

    if isinstance(value, bytearray):
        return bytes(value)

    if isinstance(value, (list, tuple)):
        return tuple(deep_freeze(item) for item in value)

    if isinstance(value, (set, frozenset)):
        return frozenset(deep_freeze(item) for item in value)

    if isinstance(value, dict):
        return frozenset(
            (deep_freeze(key), deep_freeze(item))
            for key, item in value.items()
        )

    raise TypeError(
        f"Unsupported mutable or custom type: {type(value).__name__}"
    )


source = {
    "name": "Ada",
    "scores": [90, 95],
    "labels": {"math", "science"},
}
snapshot = deep_freeze(source)

source["scores"].append(100)
source["labels"].add("computing")

print(snapshot)
```

Hàm này tạo biểu diễn mới bằng tuple/frozenset và không giữ tham chiếu tới list, set hoặc dict gốc. Nó cố ý từ chối custom object chưa có quy tắc freeze. Trong triển khai tổng quát, cần định nghĩa cách freeze từng kiểu, xử lý vòng tham chiếu, thứ tự dict nếu thứ tự có ý nghĩa và kiểu dữ liệu cần giữ.

frozenset không bảo toàn thứ tự. Nếu thứ tự cặp key-value có ý nghĩa, nên dùng tuple các cặp theo thứ tự xác định thay vì frozenset.

## 12. Copy không tự động tạo ra bất biến

Một bản sao có thể độc lập ở lớp ngoài nhưng vẫn chia sẻ object con:

```python
import copy

original = {"scores": [10, 20]}
shallow = original.copy()
deep = copy.deepcopy(original)

original["scores"].append(30)

print(shallow["scores"])  # [10, 20, 30]
print(deep["scores"])     # [10, 20]
```

Shallow copy sao chép container ngoài nhưng giữ tham chiếu tới list bên trong. Deep copy cố gắng sao chép đệ quy đồ thị object, nhưng:

- Không phải object nào cũng copy được.
- Một số object có chủ ý giữ chung tài nguyên.
- Deep copy tốn thời gian và bộ nhớ theo kích thước đồ thị object.
- Bản sao vẫn có thể mutable; copy không đồng nghĩa immutable.

Nếu mục tiêu là snapshot bất biến, cần kết hợp sao chép với biểu diễn bất biến phù hợp.

## 13. Persistent data structure và các phiên bản

Một **persistent data structure** giữ lại các phiên bản trước sau khi cập nhật. Mỗi phép cập nhật trả về một root hoặc handle mới. Phiên bản cũ vẫn hợp lệ và có thể tiếp tục được truy vấn hoặc dùng làm điểm xuất phát cho một nhánh cập nhật khác.

```text
                 V0
                /  \
         update A  update B
              /      \
             V1      V2
             |        |
          update C  update D
             |        |
             V3      V4

V1 và V2 cùng được tạo từ V0.
V3 và V4 là hai nhánh lịch sử độc lập.
```

Đây là cách biểu diễn tự nhiên cho undo/redo, lịch sử chỉnh sửa, snapshot cấu hình và các truy vấn cần xem trạng thái tại một thời điểm trước.

Persistent không có nghĩa mọi phiên bản đều được sao chép toàn bộ. Các phiên bản có thể chia sẻ những phần cấu trúc chưa thay đổi.

## 14. Structural sharing

**Structural sharing** là kỹ thuật để phiên bản mới tái sử dụng node hoặc vùng dữ liệu bất biến từ phiên bản cũ.

Ví dụ, một danh sách liên kết bất biến:

```text
V0: A -> B -> C -> D

prepend X:
V1: X -> A -> B -> C -> D
     \_____________________/
       dùng chung suffix A-B-C-D
```

Chỉ cần tạo node X; phần A-B-C-D được chia sẻ. Vì các node cũ bất biến, việc chia sẻ không gây xung đột do một phiên bản sửa node của phiên bản kia.

Nếu cấu trúc chia sẻ node mutable, một phiên bản có thể vô tình làm thay đổi phiên bản khác. Do đó, structural sharing an toàn dựa trên tính bất biến của phần được chia sẻ.

## 15. Path copying khi cập nhật cây

Với cây tìm kiếm bất biến, khi thay đổi một khóa, chỉ các node trên đường từ root tới vị trí cập nhật cần được tạo lại. Các subtree không nằm trên đường đi được dùng chung.

Ví dụ:

```text
Trước:
          8
        /   \
       3     12
      / \    / \
     1   6  10  14

Tạo phiên bản mới khi thay node 6:
          8'             node 8 được tạo lại
        /    \
       3'     12         subtree phải được dùng chung
      / \    /  \
     1   6' 10  14

Các node 12, 10, 14 không đổi nên được chia sẻ.
```

Khi cây cân bằng, cập nhật path-copying tạo O(log U) node cho một thao tác, với U là số khóa. Nếu cây lệch, đường đi có thể dài O(U). Cân bằng cây bất biến cần tạo lại các node bị ảnh hưởng bởi rotation hoặc split/merge, nhưng vẫn giữ nguyên các node ngoài vùng cập nhật.

## 16. Cài đặt danh sách liên kết bất biến

Danh sách liên kết đơn là ví dụ dễ quan sát structural sharing. Mỗi node chứa một giá trị và tham chiếu tới node kế tiếp. Ta dùng dataclass frozen để không thể gán lại hai field sau khi node được tạo.

```python
from dataclasses import dataclass
from typing import Generic, Iterator, Optional, TypeVar


T = TypeVar("T")


@dataclass(frozen=True)
class Cons(Generic[T]):
    value: T
    next: Optional["Cons[T]"] = None


def prepend(value: T, tail: Optional[Cons[T]]) -> Cons[T]:
    return Cons(value, tail)


def head(node: Optional[Cons[T]]) -> T:
    if node is None:
        raise IndexError("empty list")
    return node.value


def tail(node: Optional[Cons[T]]) -> Optional[Cons[T]]:
    if node is None:
        raise IndexError("empty list")
    return node.next


def get(node: Optional[Cons[T]], index: int) -> T:
    if index < 0:
        raise IndexError("negative index")

    current = node
    for _ in range(index):
        if current is None:
            raise IndexError("index out of range")
        current = current.next

    if current is None:
        raise IndexError("index out of range")
    return current.value


def replace_at(
    node: Optional[Cons[T]], index: int, value: T
) -> Cons[T]:
    if index < 0 or node is None:
        raise IndexError("index out of range")

    if index == 0:
        return Cons(value, node.next)

    return Cons(node.value, replace_at(node.next, index - 1, value))


def iter_values(node: Optional[Cons[T]]) -> Iterator[T]:
    current = node
    while current is not None:
        yield current.value
        current = current.next
```

replace_at tạo node mới từ đầu danh sách tới vị trí cần thay. Phần suffix sau vị trí đó được chia sẻ vì node.next là tham chiếu tới chuỗi node bất biến cũ.

## 17. Quan sát hai phiên bản cùng tồn tại

```python
v0 = None
for value in reversed([10, 20, 30, 40]):
    v0 = prepend(value, v0)

v1 = prepend(5, v0)
v2 = replace_at(v0, 1, 99)

print(list(iter_values(v0)))  # [10, 20, 30, 40]
print(list(iter_values(v1)))  # [5, 10, 20, 30, 40]
print(list(iter_values(v2)))  # [10, 99, 30, 40]
```

v1 chia sẻ toàn bộ danh sách v0 làm suffix. v2 tạo lại hai node đầu (10 và 99), sau đó chia sẻ suffix bắt đầu ở 30. Cả ba phiên bản có thể được đọc độc lập.

Lưu ý: dataclass frozen chỉ làm node bất biến nông. Nếu value là list hoặc object mutable, người giữ tham chiếu tới value vẫn có thể sửa nó. Muốn bảo đảm deep immutability, giá trị T cũng phải bất biến hoặc được sao chép/freeze khi đưa vào cấu trúc.

## 18. Cài đặt path copying cho cây tìm kiếm bất biến

Ví dụ sau là BST bất biến biểu diễn một tập số nguyên không trùng. Khi insert, hàm trả về root mới; node không nằm trên đường tìm kiếm được chia sẻ với phiên bản cũ.

```python
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class BSTNode:
    key: int
    left: Optional["BSTNode"] = None
    right: Optional["BSTNode"] = None


def bst_contains(node: Optional[BSTNode], key: int) -> bool:
    current = node
    while current is not None:
        if key == current.key:
            return True
        if key < current.key:
            current = current.left
        else:
            current = current.right
    return False


def bst_insert(node: Optional[BSTNode], key: int) -> BSTNode:
    if node is None:
        return BSTNode(key)

    if key == node.key:
        return node

    if key < node.key:
        new_left = bst_insert(node.left, key)
        if new_left is node.left:
            return node
        return BSTNode(node.key, new_left, node.right)

    new_right = bst_insert(node.right, key)
    if new_right is node.right:
        return node
    return BSTNode(node.key, node.left, new_right)


def inorder(node: Optional[BSTNode]):
    if node is None:
        return
    yield from inorder(node.left)
    yield node.key
    yield from inorder(node.right)
```

BST này không tự cân bằng. Với cây cân bằng, bst_contains và bst_insert tốn O(log U); trong trường hợp xấu cây lệch, chúng tốn O(U). bst_insert tạo node mới trên đường đi và chia sẻ subtree còn lại. Một cây AVL hoặc red-black bất biến cần thêm logic tạo lại node khi xoay để duy trì cân bằng.

## 19. Phiên bản không đồng nghĩa với bản sao toàn phần

Giả sử cấu trúc có U phần tử. Nếu mỗi lần cập nhật sao chép toàn bộ, ta có:

- Thời gian tạo phiên bản O(U).
- Bộ nhớ bổ sung O(U) cho mỗi phiên bản còn sống.

Với persistent structure dùng structural sharing, chi phí thường phụ thuộc phần cấu trúc thay đổi:

| Cấu trúc | Cập nhật tạo phiên bản | Phần thường được chia sẻ |
|---|---:|---|
| Danh sách liên kết bất biến | prepend O(1), replace O(U) | Suffix không đổi |
| BST bất biến | O(h) node mới | Các subtree ngoài đường cập nhật |
| Cây cân bằng persistent | Thường O(log U) node mới | Phần lớn cây không bị ảnh hưởng |
| Vector trie persistent | Thường O(log_B U) node mới | Các nhánh vector không đổi |

h là chiều cao cây; B là branching factor của vector trie. Chi phí chính xác phụ thuộc biến thể và thao tác.

## 20. Các loại persistence

Có thể phân loại theo cách các phiên bản được phép cập nhật:

- **Ephemeral:** chỉ trạng thái hiện tại được giữ; cập nhật thay thế trạng thái cũ.
- **Partially persistent:** có thể truy vấn mọi phiên bản đã tạo, nhưng chỉ được tạo phiên bản mới từ phiên bản mới nhất.
- **Fully persistent:** có thể truy vấn và tạo phiên bản mới từ bất kỳ phiên bản cũ nào, tạo thành lịch sử phân nhánh.
- **Confluently persistent:** ngoài việc phân nhánh, có thể hợp nhất hai phiên bản thành một phiên bản mới (nếu cấu trúc hỗ trợ phép merge có định nghĩa).

Partially persistent cho phép giữ lịch sử để đọc nhưng không cho rẽ nhánh cập nhật từ phiên bản cũ. Một danh sách liên kết bất biến với prepend hỗ trợ tạo nhiều nhánh từ bất kỳ head cũ nào, là ví dụ đơn giản của fully persistent structure. Không phải cấu trúc persistent nào cũng hỗ trợ merge hai phiên bản; tính confluently persistent là yêu cầu mạnh hơn.

## 21. Copy-on-write và immutable update

**Copy-on-write (COW)** trì hoãn việc sao chép cho tới khi có bên định sửa dữ liệu. Nhiều phiên bản có thể ban đầu chia sẻ cùng vùng nhớ; trước khi ghi, hệ thống tạo bản sao để cách ly thay đổi.

Khác biệt chính:

| Immutable/persistent | Copy-on-write |
|---|---|
| API không cho sửa trạng thái đã công bố | Có thể chia sẻ vùng nhớ và chỉ sao chép khi ghi |
| Phiên bản mới là kết quả rõ ràng của update | Việc sao chép có thể do runtime/hệ điều hành thực hiện |
| Structural sharing dựa trên node bất biến | Chia sẻ được bảo vệ bằng cơ chế COW |
| Dễ suy luận khi mọi tham chiếu đều bất biến | Phải tính chi phí và điểm kích hoạt copy |

COW là kỹ thuật quản lý bộ nhớ; nó không tự động bảo đảm object graph bất biến sâu. Nếu một vùng dữ liệu được chia sẻ qua con trỏ mutable ngoài cơ chế COW, vẫn có thể xảy ra thay đổi ngoài dự kiến.

## 22. Lợi ích của bất biến

**Dễ suy luận:** khi một phiên bản đã tạo, kết quả đọc không bị thay đổi bởi một hàm khác sửa dữ liệu nền.

**An toàn khi chia sẻ:** nhiều thread hoặc task có thể đọc cùng một cấu trúc bất biến mà không cần khóa chỉ để ngăn sửa dữ liệu đó. Việc tạo phiên bản mới vẫn cần được công bố an toàn theo memory model của ngôn ngữ/runtime.

**Snapshot và lịch sử:** undo/redo, audit log và truy vấn theo thời điểm có thể giữ root của các phiên bản.

**Cache và hash key:** giá trị bất biến sâu có thể được hash ổn định, phù hợp làm key trong map hoặc cache. Container chỉ bất biến nông nhưng chứa phần tử mutable thường không thể dùng làm hash key an toàn.

**Tái lập kết quả:** cùng một phiên bản đầu vào và cùng thao tác thuần có thể tạo cùng kết quả, giúp kiểm thử và replay dễ hơn.

## 23. Chi phí và giới hạn

Bất biến không miễn phí:

- Tạo phiên bản mới có thể cấp phát node và gây áp lực lên garbage collector.
- Cấu trúc persistent có thể cần nhiều con trỏ và metadata hơn cấu trúc mutable tại chỗ.
- Một số thao tác tuần tự, như truy cập phần tử thứ i trong linked list, vẫn O(i).
- Nếu giữ quá nhiều phiên bản, các node dùng chung vẫn còn sống và bộ nhớ không được thu hồi.
- Deep freeze hoặc deep copy có thể tốn O(S) với S là số object trong đồ thị tham chiếu.
- Cập nhật nhiều phần tử một lúc có thể đắt hơn batch mutation trên cấu trúc khả biến.

Chọn bất biến khi lợi ích về snapshot, chia sẻ, lịch sử hoặc tính dự đoán được bù được chi phí tạo phiên bản.

## 24. Hashability và khóa trong bảng băm

Một key trong hash table cần có hash ổn định trong suốt thời gian được lưu. Nếu một object mutable thay đổi field tham gia tính hash sau khi được chèn, nó có thể nằm trong bucket không còn tương ứng với hash hiện tại.

Ví dụ khái niệm:

```text
hash(key) = 17
key được đặt vào bucket 17

Sau đó field dùng để hash thay đổi:
hash(key) = 42

Tra cứu theo bucket 42 có thể không tìm thấy object đang nằm ở bucket 17.
```

Vì vậy, khóa thường nên là giá trị bất biến sâu hoặc có hash dựa trên các field bất biến. Python tuple chỉ hash được nếu mọi phần tử bên trong đều hashable; tuple chứa list không thể làm key của dict.

Không phải mọi object bất biến đều tự động hashable. Hashability và immutability có liên quan nhưng là hai hợp đồng riêng của ngôn ngữ.

## 25. Bất biến trong các ngôn ngữ lập trình

Các ngôn ngữ có cơ chế khác nhau:

| Ngôn ngữ | Cơ chế thường gặp | Giới hạn cần nhớ |
|---|---|---|
| Python | tuple, frozenset, frozen dataclass | tuple/frozen dataclass có thể chứa object mutable |
| JavaScript | Object.freeze() | Mặc định chỉ freeze nông; object con vẫn có thể đổi |
| Java | final field, record, collection không sửa được | final cố định tham chiếu; object được tham chiếu chưa chắc immutable |
| C++ | const, shared_ptr<const T> | constness phụ thuộc đường truy cập và kiểu thành viên; cần thiết kế deep const đúng |
| Rust | binding immutable và borrow &T | Interior mutability như Cell/RefCell vẫn cho phép thay đổi qua API chuyên biệt |

Không nên suy ra deep immutability chỉ từ một keyword như final, const, frozen hoặc freeze. Cần kiểm tra toàn bộ tham chiếu và hợp đồng API.

## 26. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách đúng |
|---|---|---|
| Cho rằng tuple làm mọi phần tử bất biến | Object con vẫn thay đổi | Kiểm tra toàn bộ object graph |
| Cho rằng frozen dataclass là deep immutable | List/dict trong field vẫn mutable | Dùng kiểu bất biến hoặc freeze/copy đầu vào |
| Nhầm assignment với copy | Nhiều biến cùng alias một object | Phân biệt tham chiếu, shallow copy và deep copy |
| Chia sẻ node mutable giữa các phiên bản | Sửa một phiên bản làm đổi phiên bản khác | Chỉ structural-share node bất biến |
| Deep copy rồi gọi là immutable | Bản sao vẫn có thể bị sửa | Chuyển sang biểu diễn bất biến |
| Dùng object mutable làm hash key | Hash/bucket có thể mất nhất quán | Dùng key bất biến theo các field hash |
| Giữ mọi phiên bản mãi mãi | Bộ nhớ tăng dù node được chia sẻ | Xác định vòng đời snapshot và thu hồi phiên bản |
| Nghĩ persistent luôn O(log U) | Linked list hoặc cây lệch có thể chậm hơn | Phân tích theo chiều cao và loại cấu trúc |
| Nghĩ COW và persistent giống nhau | Bỏ sót cơ chế sao chép khi ghi | Phân biệt API bất biến với quản lý trang/buffer |
| Bỏ qua vòng tham chiếu khi deep freeze | Đệ quy vô hạn hoặc lỗi | Có memoization/ID tracking hoặc từ chối graph cyclic |
| Gọi container là bất biến nhưng để lộ mutable reference | Bên ngoài sửa được trạng thái nội bộ | Defensive copy hoặc trả immutable view/value |

## 27. Bài tập vận dụng

**Bài 1 — Phân loại.** Tuple chứa một list là bất biến cấu trúc hay bất biến sâu?

**Gợi ý:** Tuple bất biến cấu trúc; list bên trong vẫn mutable nên không deep immutable.

**Bài 2 — Aliasing.** Sau phép gán b = a với a là list, append qua b có xuất hiện khi đọc a không?

**Gợi ý:** Có, vì cả hai tên cùng tham chiếu một list.

**Bài 3 — Frozen dataclass.** Vì sao field kiểu list vẫn thay đổi được trong dataclass frozen=True?

**Gợi ý:** Frozen chặn gán field, không đóng băng object được field tham chiếu.

**Bài 4 — Deep freeze.** Một tuple chỉ chứa số nguyên, chuỗi và frozenset có thể bất biến sâu không?

**Gợi ý:** Có, nếu các phần tử và toàn bộ giá trị lồng bên trong đều bất biến.

**Bài 5 — Copy.** Shallow copy khác deep copy ở đâu?

**Gợi ý:** Shallow copy tạo container ngoài mới nhưng chia sẻ object con; deep copy sao chép đệ quy theo quy tắc của thư viện.

**Bài 6 — Persistence.** Vì sao persistent structure giữ được phiên bản cũ sau update?

**Gợi ý:** Update tạo node/đường đi mới, không sửa node cũ.

**Bài 7 — Structural sharing.** Khi prepend vào immutable linked list, phần nào có thể dùng chung?

**Gợi ý:** Toàn bộ danh sách cũ trở thành suffix của phiên bản mới.

**Bài 8 — Path copying.** Cập nhật một lá trong BST cân bằng tạo mới bao nhiêu node theo bậc lớn?

**Gợi ý:** O(log U) node trên đường root tới lá.

**Bài 9 — Hash key.** Vì sao key mutable nguy hiểm trong hash table?

**Gợi ý:** Thay đổi field tham gia hash có thể làm hash mới không còn khớp bucket cũ.

**Bài 10 — COW.** COW thường sao chép khi nào?

**Gợi ý:** Khi một bên định ghi vào vùng đang được chia sẻ.

**Bài 11 — Versioning.** Fully persistent khác persistent thông thường ở điểm nào?

**Gợi ý:** Có thể tạo phiên bản mới từ bất kỳ phiên bản cũ nào, tạo nhánh lịch sử.

**Bài 12 — Thiết kế.** Một hệ thống cần undo nhiều bước và cho phép người dùng mở hai nhánh chỉnh sửa từ cùng snapshot. Nên cân nhắc thuộc tính nào?

**Gợi ý:** Persistent structure, tốt hơn nữa là fully persistent với structural sharing.

## 28. Checklist thiết kế dữ liệu bất biến

Trước khi công bố một cấu trúc như immutable, hãy kiểm tra:

1. **Container:** có thể thêm, xóa hoặc thay phần tử sau khi tạo không?
2. **Elements:** các phần tử bên trong có mutable không?
3. **Nested references:** phần tử có trỏ tới object mutable sâu hơn không?
4. **Aliasing:** có tham chiếu ngoài nào tới trạng thái nội bộ không?
5. **Construction:** đầu vào có được sao chép hoặc freeze khi cần?
6. **Accessors:** getter có trả trực tiếp mutable reference không?
7. **Updates:** thao tác tạo phiên bản mới hay sửa tại chỗ?
8. **Sharing:** node được chia sẻ giữa phiên bản có thực sự immutable?
9. **Version lifetime:** khi nào có thể giải phóng snapshot cũ?
10. **Hashing:** các field tham gia equality/hash có ổn định không?
11. **Concurrency:** việc công bố root/version mới có an toàn theo runtime?
12. **Cycles:** deep freeze/copy có xử lý đồ thị tham chiếu có vòng?
13. **Complexity:** cập nhật tạo bao nhiêu node mới?
14. **Memory:** structural sharing tiết kiệm bao nhiêu so với full copy?
15. **Interop:** ngôn ngữ/thư viện có cơ chế freeze nông hay sâu?
16. **Workload:** snapshot, undo, cache hoặc chia sẻ đọc có đáng để trả chi phí?

## 29. Tổng kết

**Bất biến cấu trúc và bất biến của phần tử bên trong là hai yêu cầu khác nhau.** Một tuple hoặc frozen dataclass có thể ngăn thay đổi container nhưng vẫn tham chiếu tới list, dict hoặc object mutable. Muốn dữ liệu bất biến sâu, phải bảo vệ toàn bộ đồ thị đối tượng, kiểm soát aliasing và không để lộ tham chiếu có thể sửa trạng thái nội bộ.

Với persistent data structure, cập nhật tạo phiên bản mới trong khi phiên bản cũ tiếp tục tồn tại. Structural sharing và path copying giúp tái sử dụng node không đổi, giảm chi phí so với sao chép toàn bộ. Danh sách liên kết bất biến có thể prepend trong O(1); cây cân bằng persistent thường tạo O(log U) node cho một cập nhật. Đổi lại, cấu trúc bất biến có thể tốn thêm cấp phát, con trỏ và bộ nhớ nếu giữ nhiều phiên bản.

Hãy phân biệt immutability với invariant của thuật toán, shallow copy với deep copy, và persistent update với copy-on-write. **Một cấu trúc chỉ an toàn để chia sẻ như giá trị bất biến khi cả container lẫn dữ liệu mà nó tham chiếu đều được bảo vệ khỏi thay đổi ngoài dự kiến.**
