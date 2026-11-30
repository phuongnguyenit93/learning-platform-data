# Cây splay và thao tác đưa nút vừa truy cập lên gốc

> **Chương:** Cây tìm kiếm cân bằng
> **Học phần:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

Cây splay (*splay tree*) là cây tìm kiếm nhị phân tự điều chỉnh. Mỗi khi một nút được truy cập, cây thực hiện một chuỗi phép xoay để đưa nút đó lên gốc. Vì vậy, phần tử vừa dùng sẽ nằm ở vị trí thuận tiện cho lần truy cập tiếp theo. Những phần tử được truy cập thường xuyên có xu hướng ở gần gốc hơn, giúp tận dụng tính cục bộ của workload.

Khác với AVL tree hoặc red-black tree, cây splay không lưu chiều cao hay hệ số cân bằng để duy trì một giới hạn chiều cao nghiêm ngặt sau từng thao tác. Một lần tìm kiếm riêng lẻ vẫn có thể tốn `O(n)`. Bảo đảm của cây splay là **amortized**: nếu kích thước cây không vượt quá n, chi phí khấu hao mỗi thao tác là `O(log n)`. Với m thao tác và cây ban đầu đã được tính vào quá trình phân tích, tổng chi phí là `O(m log n)`; nếu bắt đầu từ một cây tùy ý có n nút thì có thể cộng thêm phần tiềm năng ban đầu, tối đa `O(n log n)`.

Bài học này giải thích bất biến cây tìm kiếm nhị phân, ba kiểu splaying `zig`, `zig-zig`, `zig-zag`, cách tìm kiếm/thêm/xóa, phân tích khấu hao và một cài đặt Python có con trỏ cha. Trọng tâm là hiểu tại sao việc đưa nút vừa truy cập lên gốc có thể cải thiện chuỗi thao tác mà không cần giữ cây cân bằng hoàn hảo ở mọi thời điểm.

Mô tả học phần: Xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị. Học bất biến, thao tác và độ phức tạp về thời gian, bộ nhớ để lựa chọn cấu trúc phù hợp với từng bài toán. Cây splay là một trường hợp cụ thể để thấy cách bất biến BST được giữ qua rotation và cách chi phí thao tác thay đổi theo lịch sử truy cập.

## 1. Cây splay là gì?

Cây splay là một BST (*binary search tree*) trong đó thao tác truy cập một nút thường kết thúc bằng việc splay nút đó lên root. Splaying là chuỗi phép xoay cục bộ quanh nút, cha và ông của nút.

Với các khóa phân biệt, BST duy trì bất biến:

- Mọi khóa trong cây con trái của nút `x` nhỏ hơn `x.key`.
- Mọi khóa trong cây con phải của nút `x` lớn hơn `x.key`.
- Hai cây con trái và phải cũng thỏa bất biến BST.

Cây splay giữ nguyên bất biến này sau mỗi phép xoay. Cấu trúc có thể trở nên lệch sau một chuỗi cập nhật hoặc truy cập, nhưng lần truy cập tiếp theo sẽ điều chỉnh đường đi liên quan.

### 1.1. Ý tưởng tự điều chỉnh

Giả sử một cây có nhiều khóa. Nếu chương trình liên tục truy cập một khóa `k`, việc để `k` ở sâu sẽ khiến mỗi lần tìm kiếm phải đi qua nhiều cạnh. Splay đưa `k` lên root sau lần truy cập. Lần tìm kiếm tiếp theo tới `k` chỉ cần so sánh tại root.

Nếu workload chuyển sang một nhóm khóa khác, các phép splay tiếp theo sẽ tái tổ chức cây theo nhóm mới. Cấu trúc thích nghi với lịch sử truy cập mà không cần biết trước tần suất của từng khóa.

### 1.2. Cây splay có phải cây luôn cân bằng?

Không. Một cây splay có thể là một đường thẳng gồm n nút. Khi đó một thao tác cụ thể có thể đi qua n nút và mất `O(n)` thời gian.

Điểm mạnh nằm ở tổng chi phí của chuỗi thao tác. Các phép xoay tốn thời gian ở một thao tác có thể làm những thao tác sau rẻ hơn. Phân tích amortized tính cả chi phí và lợi ích tiềm năng đó.

## 2. Phép xoay cơ bản

Splaying được xây dựng từ hai phép xoay BST: xoay phải và xoay trái. Mỗi phép xoay thay đổi quan hệ cha-con của ba vùng nhưng vẫn giữ nguyên thứ tự inorder.

### 2.1. Xoay phải

Nếu `x` có con trái `y`, xoay phải quanh `x` đưa `y` lên vị trí của `x`; `x` trở thành con phải của `y`. Cây con phải trước đó của `y` chuyển thành cây con trái của `x`.

```text
        x                    y
       / \                  / \
      y   C      -->       A   x
     / \                      / \
    A   B                    B   C
```

Thứ tự inorder trước và sau đều là `A, y, B, x, C`. Vì vậy, bất biến BST được giữ.

### 2.2. Xoay trái

Xoay trái là phép đối xứng: nếu `x` có con phải `y`, đưa `y` lên vị trí của `x`; `x` trở thành con trái của `y`, còn cây con trái cũ của `y` chuyển thành cây con phải của `x`.

```text
      x                         y
     / \                       / \
    A   y        -->          x   C
       / \                   / \
      B   C                 A   B
```

Trong cài đặt có parent pointer, mỗi phép xoay phải cập nhật đồng bộ:

1. Liên kết giữa nút được xoay và cây con chuyển vị trí.
2. Con trỏ `parent` của cây con chuyển vị trí.
3. Liên kết từ cha cũ tới nút mới ở đầu cây con.
4. Con trỏ `parent` của hai nút tham gia xoay.
5. `root` nếu nút được xoay trước đó là gốc.

Một lỗi cập nhật parent pointer có thể khiến đường đi lên cha không còn khớp với các liên kết con, làm splay tiếp theo hỏng cấu trúc.

## 3. Ba trường hợp splaying

Giả sử `x` là nút cần đưa lên gốc, `p` là cha của `x`, và `g` là ông của `x`. Mỗi vòng lặp xử lý một trong ba trường hợp.

### 3.1. Zig: cha của x đang là gốc

Nếu `p` không có cha, chỉ cần một phép xoay quanh `p`:

- Nếu `x` là con trái của `p`, xoay phải `p`.
- Nếu `x` là con phải của `p`, xoay trái `p`.

```text
       p                  x
      / \                / \
     x   C     -->      A   p
    / \                    / \
   A   B                  B   C
```

Sau một phép xoay, `x` trở thành gốc của cây.

### 3.2. Zig-zig: x và p cùng phía

Hai nút `x` và `p` nằm cùng phía so với `g`.

**Left-left:** `x` là con trái của `p`, và `p` là con trái của `g`. Xoay phải quanh `g`, sau đó xoay phải quanh `p`.

```text
          g                    p                    x
         / \                  / \                  / \
        p   D      -->       x   g      -->       A   p
       / \                  / \ / \                  / \
      x   C                A  B C  D                B   g
     / \                                              / \
    A   B                                            C   D
```

**Right-right:** trường hợp đối xứng. `x` là con phải của `p`, `p` là con phải của `g`; xoay trái quanh `g`, sau đó xoay trái quanh `p`.

Hai phép xoay cùng hướng đưa `x` đi lên hai tầng. Thứ tự xoay rất quan trọng: xoay ông trước, rồi xoay cha mới.

### 3.3. Zig-zag: x và p khác phía

Hai nút nằm khác phía so với `g`.

**Left-right:** `p` là con trái của `g`, còn `x` là con phải của `p`. Xoay trái quanh `p`, sau đó xoay phải quanh `g`.

```text
          g                    g                    x
         / \                  / \                  / \
        p   D      -->       x   D      -->       p   g
       / \                  / \                  / \ / \
      A   x                p   C                A  B C  D
         / \              / \
        B   C            A   B
```

**Right-left:** trường hợp đối xứng. Xoay phải quanh `p`, sau đó xoay trái quanh `g`.

Zig-zag đưa `x` lên hai tầng bằng hai phép xoay ngược hướng. Sau bước đầu, `x` nằm ở vị trí giữa; bước thứ hai đưa nó lên trên cả `p` và `g`.

### 3.4. Bảng ghi nhớ

| Trường hợp | Quan hệ | Chuỗi phép xoay |
|---|---|---|
| Zig trái | p là root, x là con trái | Xoay phải p |
| Zig phải | p là root, x là con phải | Xoay trái p |
| Zig-zig trái-trái | x trái p, p trái g | Xoay phải g, rồi xoay phải p |
| Zig-zig phải-phải | x phải p, p phải g | Xoay trái g, rồi xoay trái p |
| Zig-zag trái-phải | x phải p, p trái g | Xoay trái p, rồi xoay phải g |
| Zig-zag phải-trái | x trái p, p phải g | Xoay phải p, rồi xoay trái g |

Lặp lại cho tới khi `x.parent` là `None`. Khi đó `x` là root.

## 4. Splaying sau thao tác tìm kiếm

Tìm kiếm trong cây splay đi theo quy tắc BST thông thường. Khác biệt là sau khi tìm thấy khóa, nút tìm được được splay lên root.

### 4.1. Tìm thấy khóa

Giả sử cây có dạng:

```text
        40
       /
      20
        \
         30
```

Tìm khóa 30 đi từ 40 sang trái tới 20, rồi sang phải tới 30. Nút 30 là con phải của 20, còn 20 là con trái của 40: đây là zig-zag trái-phải. Xoay trái quanh 20 rồi xoay phải quanh 40:

```text
        30
       /  \
      20   40
```

Lần tìm tiếp theo khóa 30 chỉ cần kiểm tra root.

### 4.2. Không tìm thấy khóa

Khi tìm kiếm thất bại, không có nút đích để splay. Quy ước phổ biến là splay nút cuối cùng được truy cập — tức nút tại đó đường tìm kiếm kết thúc vì thiếu nhánh trái hoặc phải.

Ví dụ, tìm khóa 27 trong cây có các khóa 20, 30, 40 có thể kết thúc tại nút 30 vì nhánh trái của 30 rỗng. Splay 30 lên root. Cách này giúp vùng cây liên quan tới vị trí tìm kiếm thất bại được đưa gần root cho lần truy vấn tương tự.

Nếu cây rỗng, tìm kiếm trả kết quả không tồn tại và không có nút nào để splay.

### 4.3. Tìm kiếm có làm thay đổi cây không?

Có. Một thao tác `get` hoặc `contains` trong cây splay có thể thay đổi hình dạng cây dù tập cặp khóa-giá trị không đổi. Đây là khác biệt quan trọng so với BST tìm kiếm thuần túy hoặc cấu trúc chỉ đọc.

Nếu nhiều thread cùng truy cập, cần đồng bộ các thao tác splay vì chúng sửa liên kết node. Cây splay không tự thread-safe chỉ vì thao tác đang thực hiện là lookup.

## 5. Thêm khóa

Để thêm khóa mới:

1. Tìm vị trí chèn theo quy tắc BST.
2. Nếu khóa đã tồn tại, cập nhật value theo chính sách của map và splay nút đó.
3. Nếu khóa chưa tồn tại, tạo nút ở vị trí lá thích hợp.
4. Splay nút vừa chèn lên root.

Sau thao tác, BST invariant vẫn đúng. Nút mới ở root nên lần truy cập tiếp theo tới khóa đó có chi phí hằng số để tìm thấy, chưa kể các cập nhật khác có thể thay đổi cây.

### 5.1. Vì sao phải splay nút mới?

Nếu chèn một khóa nhưng để nó ở lá, cây không thích nghi ngay với việc khóa vừa được thêm và có thể được dùng tiếp. Splaying đưa nút đó lên root, thống nhất cách xử lý insert với truy cập thành công.

### 5.2. Khóa trùng lặp

Cần chọn rõ hợp đồng dữ liệu. Một map thường chỉ giữ một value cho mỗi key: nếu insert lại khóa đã tồn tại, cập nhật value rồi splay nút cũ. Nếu cần lưu nhiều phần tử có cùng key, phải định nghĩa cách gom duplicate trong node hoặc dùng khóa phụ; không nên vô tình tạo hai node có cùng key vì điều đó làm mơ hồ bất biến BST.

## 6. Xóa khóa

Xóa trong cây splay thường gồm hai giai đoạn:

1. Tìm khóa và splay nút đó lên root.
2. Ghép hai cây con trái và phải của root thành một cây BST.

Sau khi splay, root có khóa cần xóa. Gọi `L` là cây con trái và `R` là cây con phải. Mọi khóa trong L nhỏ hơn root; mọi khóa trong R lớn hơn root.

Nếu L rỗng, root mới là R. Nếu L không rỗng:

- Tạm đặt root thành L.
- Tìm nút lớn nhất trong L.
- Splay nút lớn nhất đó lên root của L.
- Vì đó là phần tử lớn nhất của L, root mới không có con phải.
- Gắn R vào con phải của root mới.

```text
Trước khi xóa:              Sau khi ghép:

       x                         max(L)
      / \                        /    \
     L   R                      L'     R

L' là cây L sau khi splay max(L).
```

Mọi khóa trong L' vẫn nhỏ hơn mọi khóa trong R, nên liên kết mới giữ BST invariant.

Nếu tìm không thấy khóa, splay nút cuối cùng đã truy cập và trả về kết quả xóa thất bại. Việc splay ở lần tìm thất bại vẫn có thể giúp các truy vấn lặp lại quanh vùng đó.

## 7. Cài đặt Python tham khảo

Ví dụ sau triển khai cây splay map cho khóa số nguyên. Mỗi node lưu `parent`, `left`, `right`, `key` và `value`. Các phép xoay cập nhật cả liên kết cha-con lẫn root. API `get`, `set`, `delete` và `items` thể hiện các thao tác cơ bản.

Cài đặt dùng parent pointer để trình bày rõ ba trường hợp splaying. Ví dụ dùng cú pháp union type và dataclass slots của Python 3.10+. Với mục tiêu học thuật, code ưu tiên tính dễ đọc; thư viện production có thể dùng top-down splaying hoặc tối ưu quản lý node khác.

```python
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterator


@dataclass(slots=True)
class SplayNode:
    key: int
    value: Any
    left: SplayNode | None = None
    right: SplayNode | None = None
    parent: SplayNode | None = None


class SplayTreeMap:
    def __init__(self) -> None:
        self.root: SplayNode | None = None
        self._size = 0

    def __len__(self) -> int:
        return self._size

    def _rotate_left(self, x: SplayNode) -> None:
        y = x.right
        if y is None:
            raise ValueError("left rotation requires a right child")

        x.right = y.left
        if y.left is not None:
            y.left.parent = x

        y.parent = x.parent
        if x.parent is None:
            self.root = y
        elif x is x.parent.left:
            x.parent.left = y
        else:
            x.parent.right = y

        y.left = x
        x.parent = y

    def _rotate_right(self, x: SplayNode) -> None:
        y = x.left
        if y is None:
            raise ValueError("right rotation requires a left child")

        x.left = y.right
        if y.right is not None:
            y.right.parent = x

        y.parent = x.parent
        if x.parent is None:
            self.root = y
        elif x is x.parent.left:
            x.parent.left = y
        else:
            x.parent.right = y

        y.right = x
        x.parent = y

    def _splay(self, x: SplayNode) -> None:
        while x.parent is not None:
            parent = x.parent
            grand = parent.parent

            # Zig: cha đang là root.
            if grand is None:
                if x is parent.left:
                    self._rotate_right(parent)
                else:
                    self._rotate_left(parent)

            # Zig-zig trái-trái.
            elif x is parent.left and parent is grand.left:
                self._rotate_right(grand)
                self._rotate_right(parent)

            # Zig-zig phải-phải.
            elif x is parent.right and parent is grand.right:
                self._rotate_left(grand)
                self._rotate_left(parent)

            # Zig-zag trái-phải.
            elif x is parent.right and parent is grand.left:
                self._rotate_left(parent)
                self._rotate_right(grand)

            # Zig-zag phải-trái.
            else:
                self._rotate_right(parent)
                self._rotate_left(grand)

        self.root = x

    def _find_node(self, key: int) -> SplayNode | None:
        current = self.root
        last: SplayNode | None = None

        while current is not None:
            last = current
            if key == current.key:
                self._splay(current)
                return current
            if key < current.key:
                current = current.left
            else:
                current = current.right

        # Khi miss, splay nút cuối cùng được truy cập.
        if last is not None:
            self._splay(last)
        return None

    def get(self, key: int, default: Any = None) -> Any:
        node = self._find_node(key)
        return default if node is None else node.value

    def __contains__(self, key: int) -> bool:
        return self._find_node(key) is not None

    def set(self, key: int, value: Any) -> bool:
        """Thêm mới hoặc cập nhật; trả True nếu key là khóa mới."""
        if self.root is None:
            self.root = SplayNode(key, value)
            self._size = 1
            return True

        current = self.root
        parent: SplayNode | None = None

        while current is not None:
            parent = current
            if key == current.key:
                current.value = value
                self._splay(current)
                return False
            if key < current.key:
                current = current.left
            else:
                current = current.right

        assert parent is not None
        node = SplayNode(key, value, parent=parent)

        if key < parent.key:
            parent.left = node
        else:
            parent.right = node

        self._size += 1
        self._splay(node)
        return True

    def delete(self, key: int) -> bool:
        node = self._find_node(key)
        if node is None:
            return False

        # _find_node đã splay node cần xóa thành root.
        left = node.left
        right = node.right

        if left is not None:
            left.parent = None
        if right is not None:
            right.parent = None

        node.left = None
        node.right = None
        node.parent = None

        if left is None:
            self.root = right
        else:
            self.root = left

            # Splay phần tử lớn nhất của L lên root.
            maximum = left
            while maximum.right is not None:
                maximum = maximum.right
            self._splay(maximum)

            # maximum không có con phải, nên có thể ghép R vào đây.
            self.root.right = right
            if right is not None:
                right.parent = self.root

        self._size -= 1
        return True

    def min_item(self) -> tuple[int, Any] | None:
        if self.root is None:
            return None

        node = self.root
        while node.left is not None:
            node = node.left
        self._splay(node)
        return node.key, node.value

    def max_item(self) -> tuple[int, Any] | None:
        if self.root is None:
            return None

        node = self.root
        while node.right is not None:
            node = node.right
        self._splay(node)
        return node.key, node.value

    def items(self) -> Iterator[tuple[int, Any]]:
        """Duyệt inorder, trả các cặp theo thứ tự key tăng dần."""
        stack: list[SplayNode] = []
        current = self.root

        while stack or current is not None:
            while current is not None:
                stack.append(current)
                current = current.left

            current = stack.pop()
            yield current.key, current.value
            current = current.right


tree = SplayTreeMap()
tree.set(40, "forty")
tree.set(20, "twenty")
tree.set(30, "thirty")

assert tree.get(30) == "thirty"
assert tree.root is not None and tree.root.key == 30

assert tree.set(30, "updated") is False
assert tree.get(30) == "updated"

assert tree.delete(20) is True
assert tree.delete(99) is False
assert list(tree.items()) == [(30, "updated"), (40, "forty")]
```

### 7.1. Những điểm cần quan sát trong code

- `_rotate_left` và `_rotate_right` thay đổi root khi nút được xoay đang ở root.
- `_splay` chọn zig, zig-zig hoặc zig-zag dựa trên vị trí tương đối của `x`, `parent` và `grand`.
- `_find_node` splay nút tìm thấy; nếu miss, splay nút cuối cùng đã truy cập.
- `set` splay nút vừa tạo hoặc nút đã tồn tại.
- `delete` splay khóa cần xóa, sau đó ghép hai cây con bằng cách splay maximum của cây trái.
- `items` duyệt inorder bằng stack tường minh, nên không phụ thuộc độ sâu đệ quy của cây.

### 7.2. Parent pointer là một phần của bất biến triển khai

Ngoài BST invariant, cài đặt này còn cần bất biến liên kết:

- Nếu `x.left` tồn tại thì `x.left.parent is x`.
- Nếu `x.right` tồn tại thì `x.right.parent is x`.
- Root luôn có `parent is None`.
- Nếu `x.parent` tồn tại thì `x` phải là đúng một trong hai child của parent.

Mọi rotation phải giữ cả hai nhóm bất biến: thứ tự khóa và tính nhất quán của con trỏ.

## 8. Phân tích amortized: vì sao chuỗi thao tác hiệu quả?

Một cây splay có thể cao tới n, nên không thể khẳng định mọi thao tác riêng lẻ đều `O(log n)`. Bảo đảm amortized dựa trên việc một lần splay tốn nhiều phép xoay thường làm thay đổi tiềm năng của cây theo hướng có lợi cho các thao tác tiếp theo.

### 8.1. Chi phí thực tế và chi phí khấu hao

- **Chi phí thực tế:** số nút được đi qua và số phép xoay trong thao tác hiện tại.
- **Tiềm năng:** đại lượng mô tả mức độ “khó” còn lại của cấu trúc.
- **Chi phí khấu hao:** chi phí thực tế cộng phần thay đổi tiềm năng.

Với một chuỗi thao tác, các thay đổi tiềm năng cộng dồn và triệt tiêu nhau ở giữa chuỗi. Một thao tác đắt có thể được bù bởi việc cây trở nên thuận lợi hơn sau đó.

### 8.2. Hàm tiềm năng

Một cách phân tích chuẩn gán cho mỗi nút `x`:

- `size(x)`: số nút trong cây con gốc tại x.
- `rank(x)=log2(size(x))`.

Hàm tiềm năng của cây là:

`Φ(T)=Σ rank(x)` với tổng trên mọi nút.

Định lý access lemma cho thấy chi phí khấu hao của việc splay nút `x` được chặn bởi một hằng số nhân với chênh lệch rank giữa root và x, cộng hằng số. Vì rank nằm trong khoảng từ 0 tới `log2(n)`, chi phí khấu hao là `O(log n)`.

Không cần cây có chiều cao logarit tại mọi thời điểm. Phân tích dùng thay đổi của hàm tiềm năng qua toàn bộ chuỗi thao tác.

### 8.3. Kết quả amortized

Với n bị chặn bởi kích thước tối đa của cấu trúc, tìm kiếm, thêm và xóa trong cây splay có chi phí amortized `O(log n)` mỗi thao tác. Một thao tác riêng lẻ vẫn có thể `O(n)`.

| Thước đo | Bảo đảm |
|---|---|
| Một lần tìm kiếm cụ thể | Worst-case `O(n)` |
| Một lần splay cụ thể | Worst-case `O(n)` |
| Chuỗi m thao tác | `O(m log n)` amortized khi đã tính quá trình khởi tạo; cây ban đầu tùy ý có thể cộng `O(n log n)` potential |
| Bộ nhớ lưu n khóa | `O(n)` |
| Một phép xoay | `O(1)` |
| Tìm min/max | `O(log n)` amortized; một lần có thể `O(n)` |
| Duyệt inorder | `O(n)` tổng thời gian, `O(h)` stack phụ với h là chiều cao hiện tại |

Khi insert/delete làm thay đổi n, cách phát biểu chính xác là chi phí amortized phụ thuộc kích thước hiện hành; trong phân tích chuỗi, thường dùng một cận trên N cho kích thước cây trong suốt chuỗi.

## 9. Tính cục bộ và khả năng thích nghi

Splay tree đặc biệt hữu ích khi workload có tính cục bộ: một số khóa được truy cập lặp lại hoặc các lần truy cập gần nhau trong thứ tự khóa.

### 9.1. Khóa truy cập thường xuyên

Một khóa được truy cập sẽ được đưa lên root. Nếu nó tiếp tục được dùng, lần truy cập sau rất rẻ. Các thao tác khác có thể đẩy nó xuống, nhưng lần truy cập kế tiếp lại đưa nó lên.

### 9.2. Working-set intuition

Nếu một khóa vừa được truy cập gần đây, nó thường nằm gần root hơn những khóa đã lâu không được dùng. Đây là trực giác của working-set property: chi phí khấu hao cho một truy cập có thể được liên hệ với số khóa phân biệt được truy cập kể từ lần trước của khóa đó.

Tính chất này giúp splay tree thích nghi với workload có tập hoạt động thay đổi theo thời gian. Không cần cung cấp trước tần suất hay xây dựng bảng đếm riêng cho từng khóa.

### 9.3. Truy cập tuần tự

Splay tree có hiệu năng tốt trên một số chuỗi truy cập có thứ tự hoặc có tính tuần tự. Ví dụ, duyệt các khóa theo thứ tự inorder có tổng chi phí tuyến tính theo số nút trong định lý sequential access. Điều này là bảo đảm cho cả chuỗi, không phải khẳng định mọi bước duyệt đều có worst-case `O(1)`.

### 9.4. Không phải lúc nào cũng nhanh hơn AVL hoặc red-black

Nếu workload là truy vấn ngẫu nhiên và cần giới hạn worst-case cho từng thao tác, AVL hoặc red-black tree có thể phù hợp hơn. Splay tree đánh đổi worst-case từng thao tác để có chi phí amortized tốt và thích nghi với lịch sử truy cập.

## 10. So sánh với các cây tìm kiếm cân bằng khác

| Tiêu chí | Splay tree | AVL tree | Red-black tree |
|---|---|---|---|
| Cách cân bằng | Tự điều chỉnh khi truy cập | Duy trì chênh lệch chiều cao | Duy trì quy tắc màu |
| Metadata cân bằng | Không cần height/color | Lưu height hoặc balance factor | Lưu màu |
| Tìm kiếm worst-case | `O(n)` | `O(log n)` | `O(log n)` |
| Tìm kiếm amortized | `O(log n)` | `O(log n)` | `O(log n)` |
| Update | Splay các node liên quan | Rebalance theo chiều cao | Rebalance theo màu |
| Tận dụng locality | Có, thích nghi theo truy cập | Không trực tiếp | Không trực tiếp |
| Cài đặt | Rotation và parent links; không metadata cân bằng | Cần xử lý nhiều trường hợp rebalance | Cần xử lý quy tắc màu và rotation |

Cây splay phù hợp khi chi phí amortized được chấp nhận và locality có giá trị. AVL hoặc red-black phù hợp hơn khi ứng dụng cần giới hạn độ sâu và thời gian cho từng thao tác riêng lẻ.

## 11. Lỗi thường gặp và cách kiểm tra

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chỉ dùng một rotation cho mọi trường hợp | Nút không được đưa lên root đúng cách | Phân biệt zig, zig-zig, zig-zag |
| Đảo thứ tự rotation trong zig-zig | Cấu trúc không đạt kết quả splay mong muốn | Xoay grandparent trước, rồi parent |
| Nhầm zig-zag với zig-zig | Tạo hình cây sai và có thể phá liên kết | Xác định hướng của x so với p và p so với g |
| Quên cập nhật parent pointer | Splay tiếp theo đi lên sai cha hoặc lặp | Kiểm tra cả liên kết con lẫn parent |
| Quên cập nhật root khi xoay ở gốc | Root không còn là nút trên cùng | Xử lý trường hợp `parent is None` |
| Không splay sau tìm kiếm thất bại | Bỏ qua điều chỉnh tại điểm kết thúc đường tìm | Splay nút cuối cùng đã truy cập |
| Xóa root rồi gắn hai cây tùy ý | Vi phạm thứ tự BST | Splay max của cây trái rồi gắn cây phải |
| Gộp cây mà quên parent | Root hoặc subtree có parent sai | Đặt parent của hai cây con về None trước khi ghép |
| Tuyên bố mọi thao tác worst-case `O(log n)` | Hiểu sai bảo đảm | Phân biệt worst-case từng thao tác và amortized |
| Coi lookup là read-only | Thread khác có thể thấy cây đổi hình | Đồng bộ thao tác truy cập có splay |

Khi kiểm tra một implementation, nên xác minh sau mỗi thao tác rằng inorder traversal vẫn tăng dần, root không có parent, các liên kết parent-child khớp nhau và số node bằng `_size`.

## 12. Bài tập tự luyện và gợi ý

**Bài 1 — Bất biến BST.** Sau một phép xoay phải, vì sao thứ tự inorder không đổi?

*Gợi ý:* Cây con A, B, C vẫn xuất hiện theo thứ tự A, y, B, x, C.

**Bài 2 — Zig.** Nếu x là con trái của root p, phép xoay nào đưa x lên root?

*Gợi ý:* Xoay phải quanh p.

**Bài 3 — Zig-zig.** x là con trái của p, p là con trái của g. Thứ tự hai phép xoay là gì?

*Gợi ý:* Xoay phải g trước, sau đó xoay phải p.

**Bài 4 — Zig-zag.** x là con phải của p, p là con trái của g. Thực hiện phép xoay nào trước?

*Gợi ý:* Xoay trái quanh p, rồi xoay phải quanh g.

**Bài 5 — Tìm kiếm thành công.** Một khóa được tìm thấy ở độ sâu 4. Sau khi splay hoàn tất, nó nằm ở đâu?

*Gợi ý:* Ở root; các phép xoay giữ nguyên BST invariant.

**Bài 6 — Tìm kiếm thất bại.** Vì sao nhiều implementation splay nút cuối cùng được truy cập khi không tìm thấy khóa?

*Gợi ý:* Nút đó nằm ở biên nơi đường tìm kiếm kết thúc; đưa nó lên root giúp các truy vấn gần đó.

**Bài 7 — Insert.** Khi thêm một khóa chưa tồn tại, nút nào được splay?

*Gợi ý:* Nút vừa được tạo ở vị trí lá.

**Bài 8 — Duplicate key.** Nếu map đã có khóa k và gọi set(k, value mới), size thay đổi thế nào?

*Gợi ý:* Không đổi; cập nhật value của node hiện tại rồi splay node đó.

**Bài 9 — Delete.** Sau khi splay nút cần xóa lên root, vì sao có thể nối cây phải vào maximum của cây trái?

*Gợi ý:* Maximum của cây trái không có con phải và mọi khóa bên trái đều nhỏ hơn mọi khóa cây phải.

**Bài 10 — Worst-case.** Một thao tác tìm kiếm có thể mất O(n) trong cây splay không?

*Gợi ý:* Có; cây có thể đang là một đường thẳng.

**Bài 11 — Amortized.** Vì sao worst-case O(n) cho một thao tác không mâu thuẫn với amortized O(log n)?

*Gợi ý:* Chi phí được đánh giá trên chuỗi thao tác; một lần đắt có thể làm giảm tiềm năng và giúp các lần sau rẻ hơn.

**Bài 12 — Locality.** Một khóa được truy cập lặp lại nhiều lần sẽ có xu hướng nằm ở đâu?

*Gợi ý:* Gần root; sau một lần splay thành công, nó nằm ngay tại root.

**Bài 13 — Parent pointer.** Sau xoay trái quanh x, parent của cây con beta phải là nút nào?

*Gợi ý:* Beta trở thành cây con trái của x, nên beta.parent phải là x.

**Bài 14 — So sánh cây.** Khi cần worst-case O(log n) cho mỗi lookup, vì sao red-black tree thường thích hợp hơn splay tree?

*Gợi ý:* Red-black tree duy trì giới hạn chiều cao logarit sau mỗi update.

**Bài 15 — Chọn cấu trúc.** Một cache có một nhóm khóa được truy cập lặp lại trong từng giai đoạn và không yêu cầu worst-case chặt cho từng thao tác. Cây splay có lợi thế nào?

*Gợi ý:* Nó tự đưa khóa vừa truy cập lên root và thích nghi với working set mà không cần lưu tần suất riêng.

---

**Điểm cần nắm:** Cây splay là BST tự điều chỉnh bằng cách đưa nút vừa truy cập lên root. Zig dùng một phép xoay; zig-zig xoay grandparent rồi parent theo cùng hướng; zig-zag xoay parent rồi grandparent theo hai hướng ngược nhau. Search miss thường splay nút cuối cùng được truy cập; insert splay nút mới; delete splay nút cần xóa rồi ghép hai cây con bằng maximum của cây trái. Một thao tác riêng lẻ có thể tốn O(n), nhưng chuỗi thao tác có chi phí amortized O(log n) mỗi thao tác nhờ phân tích tiềm năng. Splay tree phù hợp với workload có locality và chấp nhận bảo đảm khấu hao; AVL hoặc red-black phù hợp hơn khi cần worst-case logarit cho từng thao tác.
