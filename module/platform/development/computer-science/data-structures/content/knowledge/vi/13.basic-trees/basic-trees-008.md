# Biểu diễn cây bằng liên kết cha–con

> **Chương:** Cây cơ bản  
> **Học phần:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

Một thư mục có thể chứa nhiều thư mục con; một mục lục có các chương, mỗi chương có các bài; một cây phân tích cú pháp có những biểu thức con. Điểm chung của các ví dụ là các đối tượng được tổ chức thành quan hệ **phân cấp**, trong đó mỗi đối tượng (ngoại trừ gốc) thuộc về đúng một đối tượng cha trực tiếp.

**Cây có gốc** (*rooted tree*) mô hình hóa quan hệ này bằng **các nút** (*nodes*) và **các cạnh cha–con** (*parent–child edges*). Muốn cài đặt cây, ta phải quyết định lưu liên kết theo hướng nào: mỗi nút biết **cha**, mỗi nút biết danh sách **con**, hay lưu cả hai. Quyết định ấy ảnh hưởng tới tốc độ đi lên, đi xuống, duyệt toàn cây, chuyển một nhánh, bộ nhớ và độ khó duy trì bất biến.

Bài học tập trung vào **biểu diễn cây bằng liên kết cha–con**, gồm cây nhiều nhánh và cây nhị phân; giới thiệu mảng cha (*parent array*), danh sách con, nút chứa tham chiếu, và kỹ thuật *first-child/next-sibling*. Mục tiêu của học phần `COMPUTER_SCIENCE_DATA_STRUCTURES` là hiểu bất biến và chi phí thao tác để lựa chọn cấu trúc, kết nối với mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị.

## 1. Cây có gốc là gì?

Một cây có gốc không rỗng gồm một tập hữu hạn các nút và một nút được chỉ định là **gốc** (*root*). Mỗi nút khác gốc có đúng **một cha trực tiếp**; từ gốc có thể đi theo các cạnh cha → con để tới mọi nút. Không có chu trình.

Ví dụ:

```text
                    A              ← gốc (root)
                  / | \
                 B  C  D            ← con trực tiếp của A
                / \ |
               E   F G              ← các nút lá

Quan hệ cha → con:
A → B, A → C, A → D
B → E, B → F
C → G
```

Trong cây minh họa:

- `A` là **gốc**: không có cha.
- `B`, `C`, `D` là **con** của `A`; `A` là cha của cả ba.
- `E` và `F` là **anh/chị/em cùng cha** (*siblings*) vì đều có cha `B`.
- `E`, `F`, `G` và `D` là **lá** (*leaves*) vì không có con.
- `A` là **tổ tiên** (*ancestor*) của `E`; `E` là **hậu duệ** (*descendant*) của `A`.
- **Cây con tại `B`** (*subtree rooted at B*) gồm `B` và mọi hậu duệ của `B`, tức `\{B,E,F\}`.

Các nhãn `A`, `B`, ... là **dữ liệu** của nút. Trong một cây tổng quát, hai nút khác nhau có thể mang cùng nhãn. Bất biến cây nói về **danh tính và liên kết nút**, không tự yêu cầu giá trị nhãn duy nhất.

### 1.1. Những khái niệm thường dùng

| Thuật ngữ | Định nghĩa với cây có gốc |
|---|---|
| Gốc (*root*) | Nút duy nhất không có cha |
| Cha (*parent*) | Nút đứng ngay trước trên đường từ gốc tới nút hiện tại |
| Con (*child*) | Nút nối trực tiếp từ một nút cha |
| Anh/chị/em (*siblings*) | Những nút khác nhau cùng một cha |
| Lá (*leaf*) | Nút không có con |
| Nút trong (*internal node*) | Nút có ít nhất một con |
| Bậc con của nút (*out-degree*) | Số con trực tiếp của nút |
| Độ sâu (*depth*) | Số cạnh từ gốc đến nút; gốc có độ sâu 0 |
| Chiều cao (*height*) | Số cạnh trên đường dài nhất từ nút tới một lá trong cây con của nó; lá có chiều cao 0 |
| Cây con (*subtree*) | Nút được chọn và toàn bộ hậu duệ của nó |
| Rừng (*forest*) | Tập các cây rời nhau; có thể có nhiều gốc |

Ở ví dụ trên, `depth(E)=2`, `height(B)=1`, `height(A)=2`, và `out_degree(A)=3`.

Có tài liệu đo chiều cao bằng **số nút** thay vì **số cạnh**. Bài này thống nhất đo theo số **cạnh**; khi ấy lá có chiều cao 0. Với **cây rỗng**, có thể chọn quy ước chiều cao `-1` để công thức đệ quy thuận tiện; phải nêu rõ quy ước trước khi dùng.

### 1.2. Cây có thứ tự và không có thứ tự

Nếu danh sách con của `A` là `[B,C,D]`, đó là một **cây có thứ tự** (*ordered tree*): vị trí trái–phải của các con có ý nghĩa.

```text
children(A) = [B, C, D]    # thứ tự quan trọng
```

Nếu bài toán chỉ quan tâm tập các con và không quan tâm thứ tự, có thể xem đó là **cây không thứ tự** (*unordered tree*). Việc lựa chọn lưu con bằng `list`, mảng, tập hợp hay cấu trúc khác sẽ quyết định liệu thao tác “con thứ `i`” có được định nghĩa và hiệu quả hay không.

Đừng tự suy rằng “cây nhị phân” luôn có tối đa hai **con bất kỳ** mà không phân biệt vị trí: trong **cây nhị phân**, có hai vị trí riêng biệt **con trái** và **con phải**, và một nút có thể chỉ có con phải mà không có con trái.

## 2. Bất biến quan hệ cha–con

Giả sử cây có `n≥1` nút, gốc `r`, mỗi nút `v` có trường `parent(v)` và một tập hoặc danh sách `children(v)`.

Các bất biến cốt lõi:

1. **Gốc duy nhất:** `parent(r)=null`; không có nút nào khác trong cây có `parent=null`.
2. **Mỗi nút không gốc có đúng một cha:** với mọi `v≠r`, `parent(v)` là một nút khác của chính cây.
3. **Liên kết hai chiều nhất quán:** `u` xuất hiện trong `children(v)` khi và chỉ khi `parent(u)=v`.
4. **Không có chu trình:** lần lượt đi qua `parent` từ bất kỳ nút nào cuối cùng phải tới `r`, không quay lại một nút cũ.
5. **Có thể tới mọi nút từ gốc:** đi theo `children` từ `r` phải thăm được tất cả `n` nút đúng một lần.
6. **Không trùng danh tính con trong cùng danh sách:** một nút vật lý không được ghi lặp hai lần như hai cạnh độc lập nếu đó là cây thông thường.

Một hệ thống chỉ lưu hướng **cha → con** sẽ không kiểm trực tiếp được bất biến số 3 theo chiều ngược vì không có trường `parent`. Nhưng các điều kiện toán học “mỗi nút không gốc có đúng một cha”, không chu trình và liên thông từ gốc vẫn phải được bảo đảm theo biểu diễn đó.

### 2.1. Tính chất số cạnh `n-1`

Trong cây có gốc gồm `n≥1` nút, gốc có 0 cạnh đi vào và mỗi nút không gốc có đúng một cạnh đi từ cha đến nó. Vì vậy:

\[
|E|=n-1.
\]

Ví dụ cây có bảy nút `A,B,C,D,E,F,G` thì có sáu cạnh cha–con.

**Cảnh báo:** chỉ kiểm `|E|=n-1` **chưa đủ** để xác nhận dữ liệu là cây. Một cấu trúc có thể vừa chứa chu trình ở một thành phần, vừa có những nút không tới được từ gốc, nhưng tổng số cạnh vẫn là `n-1`. Phải kiểm tra cả **không chu trình và khả năng đi tới**.

### 2.2. Ba trường hợp biên

**Cây rỗng** (nếu ADT cho phép): không có nút gốc, thường biểu diễn bằng `root=None` và `size=0`.

**Cây chỉ một nút:**

```text
     R
parent(R) = None
children(R) = []
size = 1
```

**Cây nhiều nút:** mọi nút khác gốc phải thuộc đúng một danh sách con và đi theo `parent` phải về gốc.

Có thể có nhiều **rễ** khi biểu diễn một **rừng**; đó không phải cây đơn gốc theo hợp đồng đang xét. Nếu muốn gộp rừng thành một cây, có thể tạo một **gốc ảo** (*virtual root*) làm cha của tất cả gốc cũ; nhớ phân biệt gốc ảo với nút dữ liệu thật.

## 3. Biểu diễn nút bằng trường `parent` và danh sách `children`

Với cây nhiều nhánh, cách biểu diễn trực quan là mỗi nút giữ:

```text
Node:
    value
    parent            # tham chiếu nút cha hoặc null
    children          # dãy tham chiếu các nút con
```

Ví dụ:

```text
A.parent = null       A.children = [B, C, D]
B.parent = A          B.children = [E, F]
C.parent = A          C.children = [G]
D.parent = A          D.children = []
E.parent = B          E.children = []
F.parent = B          F.children = []
G.parent = C          G.children = []
```

Sơ đồ các con đi xuống và cha đi lên:

```text
                parent ↑
          ┌────────────────────┐
          │                    │
          A ── children ──▶ [B, C, D]
                           │
                 B.children ──▶ [E, F]

Mỗi nút E, F đều trỏ parent về B.
```

### 3.1. Lợi thế của việc lưu cả hai hướng

- Từ nút tới **cha**: `O(1)` nếu có trường `parent`.
- Từ nút tới **con thứ `i`**: `O(1)` nếu `children` là mảng/list và `i` hợp lệ.
- Duyệt tất cả `k` con trực tiếp: `O(k)`.
- Thêm một con mới ở cuối danh sách: thường `O(1)` **khấu hao** khi `children` là mảng động.
- Từ một nút đi ngược về gốc: thời gian `O(depth(v))`.

Nhược điểm: cùng một cạnh được thể hiện bằng **hai liên kết logic** (cha chứa con, con chứa cha), nên mọi thay đổi phải sửa **đồng bộ hai phía**. Nếu bỏ quên một phía, cây trở nên không nhất quán.

### 3.2. Không nhất thiết cần `parent`

Một cây chỉ lưu `children` vẫn đủ để đi **từ gốc xuống** và duyệt toàn bộ. Nhưng nếu chỉ có tham chiếu tới một nút `v` mà muốn tìm cha của nó, có thể phải tìm từ gốc qua nhiều nút: `O(n)` ở trường hợp xấu nhất.

Trường `parent` là **chỉ mục phụ để đi ngược**. Nó đánh đổi thêm một tham chiếu/nút và yêu cầu cập nhật cẩn thận lấy khả năng đi lên nhanh.

### 3.3. Danh tính nút không đồng nghĩa giá trị nút

Giả sử có hai nút cùng `value="A"` nhưng là hai đối tượng khác nhau. Chúng có thể ở hai vị trí khác nhau trong cây.

```text
        root ("A")
        /
     child ("A")
```

Kiểm tra “nút này là tổ tiên của nút kia?” phải dựa vào **danh tính tham chiếu** hoặc ID bất biến duy nhất, không chỉ dựa trên việc `node.value == "A"`. Nếu dùng Python, toán tử `is` là một cách so sánh danh tính đối tượng.

## 4. Ví dụ Python: cấu trúc cây cha–con có các thao tác an toàn

Đoạn mã dưới đây minh họa mô hình **cây nhiều nhánh có thứ tự**; mỗi nút có trường `parent` và danh sách `children`. Mã sử dụng Python 3.10 trở lên.

### 4.1. Khai báo nút và thêm lá mới

```python
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Iterator


@dataclass(eq=False, slots=True)
class TreeNode:
    value: str
    parent: TreeNode | None = None
    children: list[TreeNode] = field(default_factory=list)


def add_leaf(parent: TreeNode, value: str) -> TreeNode:
    """Tạo nút mới chưa có cha, rồi thêm vào cuối danh sách con."""
    child = TreeNode(value=value, parent=parent)
    parent.children.append(child)
    return child


def depth(node: TreeNode) -> int:
    """Độ sâu đo bằng số cạnh từ gốc đến node."""
    result = 0
    current = node
    while current.parent is not None:
        result += 1
        current = current.parent
    return result


def root_of(node: TreeNode) -> TreeNode:
    """Tìm gốc bằng cách đi qua các liên kết parent."""
    current = node
    while current.parent is not None:
        current = current.parent
    return current
```

Với thao tác `add_leaf`, nút con là một **đối tượng mới**, chưa xuất hiện trong cây; do đó không thể tạo chu trình hoặc khiến nút có hai cha bằng cách thêm lại cùng một đối tượng. Nếu thiết kế API nhận **một nút đã tồn tại**, cần kiểm tra thêm quyền sở hữu, trạng thái cha và khả năng tạo chu trình.

`@dataclass(eq=False)` giúp giữ so sánh danh tính mặc định của đối tượng thay vì coi hai nút mang cùng `value` là bằng nhau. `field(default_factory=list)` bảo đảm mỗi nút có **danh sách con riêng**, không chia sẻ một danh sách mặc định giữa nhiều nút.

### 4.2. Duyệt tiền tự, hậu tự và theo mức

**Tiền tự** (*preorder*): xử lý nút trước, sau đó duyệt các cây con từ trái sang phải.

**Hậu tự** (*postorder*): duyệt tất cả cây con trước, xử lý nút sau.

**Theo mức** (*level-order* hoặc BFS trên cây): xử lý theo độ sâu tăng dần, giữ thứ tự trái–phải của các nút cùng mức.

```python
def preorder(root: TreeNode | None) -> list[str]:
    if root is None:
        return []

    result: list[str] = []
    stack = [root]

    while stack:
        node = stack.pop()
        result.append(node.value)

        # Stack là LIFO: push ngược để con bên trái được lấy ra trước.
        stack.extend(reversed(node.children))

    return result


def postorder(root: TreeNode | None) -> list[str]:
    if root is None:
        return []

    result: list[str] = []
    stack = [(root, False)]

    while stack:
        node, expanded = stack.pop()
        if expanded:
            result.append(node.value)
        else:
            stack.append((node, True))  # xử lý sau các con
            for child in reversed(node.children):
                stack.append((child, False))

    return result


def level_order(root: TreeNode | None) -> list[str]:
    if root is None:
        return []

    result: list[str] = []
    queue = deque([root])

    while queue:
        node = queue.popleft()
        result.append(node.value)
        queue.extend(node.children)

    return result
```

Các hàm trên **giả định biểu diễn đúng là cây** và không có chu trình hoặc nút chung nhiều cha. Nếu hai nhánh cùng trỏ tới một nút, nó có thể được xử lý nhiều lần; nếu có chu trình, phép duyệt có thể không kết thúc. Với một **đồ thị tổng quát**, cần quy tắc `visited` phù hợp; không được áp nguyên điều kiện duyệt cây cho đồ thị có chu trình.

### 4.3. Kiểm tra bất biến trên vùng tới được từ gốc

```python
def validate_tree(root: TreeNode | None) -> int:
    """Trả số nút tới được nếu cấu trúc có gốc hợp lệ."""
    if root is None:
        return 0

    assert root.parent is None
    seen: set[TreeNode] = set()
    stack = [root]

    while stack:
        node = stack.pop()
        assert node not in seen, "cycle or duplicate child reference"
        seen.add(node)

        for child in node.children:
            assert child.parent is node, "broken parent-child link"
            stack.append(child)

    return len(seen)
```

Đoạn kiểm tra phát hiện một số lỗi: trỏ lại nút đã gặp, cùng một nút xuất hiện trong nhiều danh sách con, và con không trỏ ngược về đúng cha.

**Giới hạn quan trọng:** chỉ có thể kiểm tra những nút **tới được từ `root`**. Nếu chương trình còn giữ nút tách rời ngoài cây nhưng vẫn tính nó trong biến `size`, phải so `validate_tree(root)` với `size` và/hoặc tập nút được quản lý để phát hiện. Ngoài ra, `assert` trong Python có thể bị vô hiệu ở chế độ tối ưu, nên với dữ liệu không tin cậy hoặc API công khai cần kiểm tra và ném ngoại lệ chủ động thay vì chỉ dựa vào `assert`.

### 4.4. Ghép cây mẫu và chạy kiểm tra nhỏ

```python
#          A
#        / | \
#       B  C  D
#      / \ |
#     E   F G

a = TreeNode("A")
b = add_leaf(a, "B")
c = add_leaf(a, "C")
d = add_leaf(a, "D")
e = add_leaf(b, "E")
f = add_leaf(b, "F")
g = add_leaf(c, "G")

assert validate_tree(a) == 7
assert depth(a) == 0
assert depth(g) == 2
assert root_of(f) is a
assert preorder(a) == ["A", "B", "E", "F", "C", "G", "D"]
assert postorder(a) == ["E", "F", "B", "G", "C", "D", "A"]
assert level_order(a) == ["A", "B", "C", "D", "E", "F", "G"]

# Gốc rỗng là một trạng thái hợp lệ nếu ADT cho phép.
assert validate_tree(None) == 0
assert preorder(None) == []
```

Ở ví dụ này, `children(A)=[B,C,D]` nên các hàm tiền tự, hậu tự và BFS giữ đúng **thứ tự con** đã chèn. Nếu dùng cấu trúc con không có thứ tự, không thể yêu cầu chính xác cùng chuỗi kết quả giữa mọi triển khai.

## 5. Tháo nhánh và chuyển cây con: tránh tạo chu trình

Các thao tác cấu trúc trên cây khó hơn việc chỉ đọc liên kết. Một lần **chuyển cây con** (*reparent/move subtree*) có thể làm hỏng cả hai phía của liên kết hoặc tạo chu trình nếu gắn một nút làm con của chính hậu duệ của nó.

### 5.1. Tháo một cây con

Cho cây:

```text
        A                     A
       / \                   /
      B   C       →         B         C → G
          |
          G

Sau tháo C khỏi A:
- C.parent = None
- A.children không còn C
- C vẫn giữ con G
```

Hành động **tháo liên kết giữa `C` và `A`** không đồng nghĩa phải xóa toàn bộ các nút của cây con `C` khỏi bộ nhớ. Nếu còn tham chiếu tới `C`, cấu trúc `C → G` có thể tiếp tục tồn tại như một cây riêng.

```python
def detach_subtree(node: TreeNode) -> TreeNode:
    """Tách một nút không gốc và toàn bộ cây con khỏi cha cũ."""
    old_parent = node.parent
    if old_parent is None:
        raise ValueError("node is already a root")

    old_parent.children.remove(node)
    node.parent = None
    return node
```

Việc `list.remove(node)` tìm phần tử trong danh sách con của cha tốn `O(degree(old_parent))` ở trường hợp xấu nhất, và việc dồn các tham chiếu sau xóa trong list cũng có chi phí cùng bậc.

Nếu ứng dụng chủ động **giải phóng mọi nút** của cây con vừa xóa, phải tính thêm công duyệt/giải phóng theo **số nút trong cây con**. Trong Python, khi còn tham chiếu ở nơi khác thì nút chưa nhất thiết được giải phóng.

### 5.2. Chuyển cây con trong cùng một cây

Giả sử muốn chuyển cây con gốc tại `F` từ `B` sang `C`:

```text
Trước:                  Sau:

        A                        A
      / | \                    / | \
     B  C  D                  B  C  D
    / \ |                     /  / \
   E   F G                   E  G   F
```

Hãy kiểm tra trước khi chỉnh sửa:

1. `node` không phải gốc theo hợp đồng của hàm.
2. `new_parent` thuộc **cùng cây** nếu hàm chỉ hỗ trợ chuyển nội bộ.
3. `new_parent` **không nằm trong cây con của `node`**, nếu không sẽ tạo chu trình.
4. Sau khi hợp lệ mới tháo liên kết với cha cũ và gắn vào cha mới.

```python
def move_subtree(node: TreeNode, new_parent: TreeNode) -> None:
    """Chuyển một cây con không gốc trong cùng cây."""
    old_parent = node.parent
    if old_parent is None:
        raise ValueError("cannot move the root with this API")

    if root_of(node) is not root_of(new_parent):
        raise ValueError("nodes are in different trees")

    current: TreeNode | None = new_parent
    while current is not None:
        if current is node:
            raise ValueError("would create a cycle")
        current = current.parent

    if old_parent is new_parent:
        return

    old_parent.children.remove(node)
    new_parent.children.append(node)
    node.parent = new_parent


# Sử dụng các nút A..G đã tạo ở ví dụ trước.
move_subtree(f, c)
assert validate_tree(a) == 7
assert b.children == [e]
assert c.children == [g, f]
assert f.parent is c

assert preorder(a) == ["A", "B", "E", "C", "G", "F", "D"]
assert postorder(a) == ["E", "B", "G", "F", "C", "D", "A"]
assert level_order(a) == ["A", "B", "C", "D", "E", "G", "F"]

# Không được chuyển C xuống dưới G, vì G là hậu duệ của C.
try:
    move_subtree(c, g)
except ValueError:
    pass
else:
    raise AssertionError("cycle must be rejected")

# Tháo C ra thành một cây độc lập.
detached_root = detach_subtree(c)
assert detached_root is c
assert c.parent is None
assert validate_tree(a) == 4
assert validate_tree(c) == 3
```

**Độ phức tạp của `move_subtree`** theo cách cài trên: đi lên để tìm gốc và kiểm tra tổ tiên mất `O(h)` với `h` là chiều cao cây; xóa khỏi danh sách con cha cũ tốn `O(degree(old_parent))`; thêm cuối danh sách con mới là `O(1)` khấu hao. Tổng được chặn bởi `O(h+degree(old_parent))` nếu chi phí nối/xóa mảng được tính theo số tham chiếu.

Phần mã minh họa **không lưu biến `size` toàn cây**. Nếu có lớp `Tree` quản lý số nút, thao tác chuyển **trong cùng cây** giữ nguyên `size`, còn tháo hẳn một cây con có `s` nút phải giảm `size` của cây cũ đi `s` và cập nhật chủ sở hữu tương ứng. Nếu có cơ chế giữ ID/nút trong một bảng băm phụ trợ, phải cập nhật bảng đó cùng lúc.

### 5.3. Tại sao kiểm tra tổ tiên phải diễn ra trước khi nối?

Giả sử ta gắn `A` làm con của `G` khi `G` đã là hậu duệ của `A`:

```text
A → C → G
↑       |
└───────┘    (chu trình)
```

Khi đó, đi theo `parent` hoặc duyệt từ gốc có thể **không bao giờ kết thúc**. Một phép kiểm tra trước khi thay liên kết nên đi từ `new_parent` ngược lên theo `parent`: nếu gặp chính `node`, phải từ chối.

Để giữ trạng thái hợp lệ khi có ngoại lệ hoặc nhiều tác nhân sửa cây, cần thiết kế thao tác có ranh giới giao dịch/đồng bộ; các dòng gán trong ví dụ tuần tự **không tự nguyên tử**. Với ứng dụng cần đảm bảo mạnh hơn, có thể phải khóa cây, chuẩn bị vùng lưu và có chiến lược rollback.

## 6. Biểu diễn cây bằng mảng cha (*parent array*)

Nếu các nút có ID nguyên liên tiếp `0..n-1`, ta có thể lưu một mảng:

\[
parent[i]=\text{ID cha trực tiếp của nút }i.
\]

Quy ước `parent[root]=-1` và `parent[i]` là chỉ số hợp lệ nếu `i` không phải gốc.

Ví dụ cây:

```text
         0
       /   \
      1     2
     / \     \
    3   4     5

parent = [-1, 0, 0, 1, 1, 2]
index:      0  1  2  3  4  5
```

### 6.1. Ưu và nhược điểm

- Từ một nút biết **cha**: `O(1)` qua `parent[i]`.
- Tìm đường từ nút về gốc: `O(depth(i))`.
- Nếu **chỉ** có mảng cha, tìm tất cả con của nút `u` thường phải quét mọi phần tử `i` và lọc `parent[i]==u`: `O(n)`.
- Bộ nhớ chỉ riêng liên kết cha: `Θ(n)` số nguyên hoặc ID.
- Khi thay cha của nút `u` bằng một ID khác, phép gán mảng là `O(1)`, nhưng **đảm bảo không tạo chu trình** và duy trì các chỉ mục phụ có thể tốn thêm thời gian.

Đây là biểu diễn đơn giản cho những thuật toán thường đi lên hoặc xử lý nút theo ID, nhưng không phù hợp nếu cần lặp lại hàng nghìn lần thao tác “liệt kê con của u” mà không có cấu trúc phụ trợ.

### 6.2. Xây danh sách con từ mảng cha

Có thể xây cấu trúc `children[u]` bằng cách quét mảng cha **một lượt**:

```python
def children_from_parent(parent: list[int]) -> list[list[int]]:
    n = len(parent)
    result = [[] for _ in range(n)]

    for node, p in enumerate(parent):
        if p == -1:
            continue
        if not 0 <= p < n:
            raise ValueError("parent index out of range")
        result[p].append(node)

    return result


parents = [-1, 0, 0, 1, 1, 2]
children = children_from_parent(parents)
assert children == [[1, 2], [3, 4], [5], [], [], []]
```

Thời gian xây danh sách con là `O(n)` và bộ nhớ thêm `O(n)`, với giả định mỗi chỉ số hợp lệ. Tuy nhiên, hàm ngắn này **chưa xác minh mảng cha mô tả một cây hợp lệ**: chưa kiểm tra duy nhất một gốc, chưa phát hiện chu trình ở thành phần tách rời, và chưa xác minh tất cả nút tới được từ gốc.

### 6.3. Kiểm chứng cấu trúc từ mảng cha

Một cách kiểm chứng mạnh hơn là dựng các nút, xác nhận chỉ có một gốc, liên kết cha–con rồi duyệt từ gốc:

```python
def tree_from_parent_index(parent_index: list[int]) -> TreeNode | None:
    n = len(parent_index)
    if n == 0:
        return None

    roots = [i for i, p in enumerate(parent_index) if p == -1]
    if len(roots) != 1:
        raise ValueError("a non-empty tree requires exactly one root")

    nodes = [TreeNode(str(i)) for i in range(n)]

    for i, p in enumerate(parent_index):
        if p == -1:
            continue
        if not 0 <= p < n or p == i:
            raise ValueError("invalid parent index")

        nodes[i].parent = nodes[p]
        nodes[p].children.append(nodes[i])

    root = nodes[roots[0]]
    if validate_tree(root) != n:
        raise ValueError("disconnected nodes or a separate cycle")

    return root


built = tree_from_parent_index([-1, 0, 0, 1, 1, 2])
assert preorder(built) == ["0", "1", "3", "4", "2", "5"]

try:
    tree_from_parent_index([-1, 0, 3, 2])
except ValueError:
    pass
else:
    raise AssertionError("disconnected cycle must be rejected")
```

Ở đầu vào không hợp lệ `[-1,0,3,2]`, có gốc duy nhất là 0 và tổng số cạnh được chỉ ra vẫn bằng 3 với 4 nút, nhưng 2 và 3 trỏ qua lại, tạo **một chu trình tách rời**. Bài học: **đúng số cạnh và một gốc chưa đủ**; cần kiểm khả năng tới được toàn bộ nút và không lặp danh tính.

Đoạn code trên là minh họa cho dữ liệu đầu vào hữu hạn; trong một API xử lý dữ liệu không tin cậy, kiểm tra đầu vào, giới hạn kích thước và xử lý lỗi nên được bổ sung theo yêu cầu hệ thống.

## 7. Danh sách con theo ID: cây như một danh sách kề đặc biệt

Thay vì tạo một đối tượng cho mỗi nút, có thể lưu:

```text
value[i]    = dữ liệu của nút i
parent[i]   = ID cha của nút i
children[i] = danh sách ID con trực tiếp của nút i
```

Ví dụ:

```text
i     parent[i]    children[i]
0       -1           [1,2]
1        0           [3,4]
2        0           [5]
3        1           []
4        1           []
5        2           []
```

Biểu diễn này tương tự **danh sách kề** (*adjacency list*) trong đồ thị, nhưng có ràng buộc mạnh hơn: hướng cạnh là cha → con, có một gốc, không chu trình, mọi nút không gốc có đúng một cạnh đi vào.

### 7.1. Khi nào phù hợp?

- Nút đã có **ID nguyên** ổn định và dữ liệu muốn được lưu theo mảng.
- Cần duyệt từ gốc xuống và tra cứu cha trong `O(1)`.
- Muốn giảm overhead mỗi đối tượng và có khả năng đặt dữ liệu trong những vùng nhớ liên tiếp.
- Thường tính thuật toán trên cây mà không cần mỗi nút là một đối tượng mang phương thức riêng.

Đánh đổi: khi xóa nút, có thể cần đổi ID hoặc giữ lỗ trống; khi nén lại mảng, phải cập nhật mọi tham chiếu bằng ID liên quan. Không nên vừa đổi vị trí trong mảng vừa coi ID đó bất biến nếu API không quy định một tầng ánh xạ riêng.

### 7.2. Con có thứ tự hay không?

Nếu `children[i]` là một danh sách/mảng, thứ tự con được giữ theo thứ tự chèn hoặc quy ước xây dựng. Nếu `children[i]` là một tập hợp, không có thứ tự anh/chị/em được bảo đảm. Nếu ứng dụng cần con theo khóa riêng (chẳng hạn tên thư mục), có thể cân nhắc map `name → child` cho từng nút; điều đó làm thay đổi bộ nhớ và chi phí tra cứu/thêm/xóa.

Cần phân biệt **cấu trúc cây** với cấu trúc **lưu danh sách con**. Chọn mảng, danh sách liên kết hay bảng băm ở mỗi nút không thay đổi định nghĩa cây nhưng thay đổi hiệu năng của thao tác trên các con.

## 8. Biểu diễn *first-child/next-sibling*

Nếu số con của mỗi nút biến thiên rất lớn, một phương án khác là mỗi nút chỉ giữ:

- `first_child`: con đầu tiên của nó, hoặc `null` nếu không có con;
- `next_sibling`: anh/chị/em ngay sau nó trong danh sách con của cùng cha, hoặc `null` nếu là con cuối.

```text
          A
         /|\
        B C D
       / \  \
      E   F  G

A.first_child ─────────▶ B
B.next_sibling ────────▶ C
C.next_sibling ────────▶ D
D.next_sibling ────────▶ null

B.first_child ─────────▶ E
E.next_sibling ────────▶ F
F.next_sibling ────────▶ null

D.first_child ─────────▶ G
```

Đây là biểu diễn **con đầu–anh/chị/em kế tiếp**, còn gọi là *left-child/right-sibling* (LCRS). Một cây có thể có vô số nhánh theo lý thuyết về bậc nút, nhưng với cách mã hóa này mỗi nút chỉ cần **hai liên kết chính** để lưu hướng đi xuống và đi ngang theo anh/chị/em.

### 8.1. Bất biến của LCRS

Với cây có thứ tự:

1. `first_child(u)` trỏ tới con đầu tiên của `u` hoặc `null`.
2. Từ `first_child(u)`, lần theo `next_sibling` phải gặp **đúng các con trực tiếp** của `u`, mỗi con một lần, theo thứ tự.
3. Con cuối có `next_sibling=null`; không có vòng trong chuỗi anh/chị/em.
4. Gốc không có anh/chị/em nên thường `root.next_sibling=null`.
5. Mọi nút không gốc xuất hiện trong **đúng một chuỗi con** của một cha.
6. Nếu còn lưu `parent`, mỗi con trong chuỗi của `u` phải có `parent=u`.

### 8.2. Tính chi phí

| Thao tác | LCRS không lưu thêm chỉ mục |
|---|---|
| Lấy con đầu | `O(1)` qua `first_child` |
| Lấy anh/chị/em kế tiếp | `O(1)` qua `next_sibling` |
| Liệt kê `k` con | `O(k)` |
| Lấy con thứ `i` | `O(i)` do đi dọc chuỗi anh/chị/em |
| Tìm con cuối để thêm cuối | `O(k)` nếu không lưu con cuối |
| Thêm con ở đầu | `O(1)` khi nút mới hợp lệ |
| Tìm cha nếu không có `parent` | Có thể `O(n)` bằng cách tìm từ gốc |
| Xóa một con đã biết nhưng không biết con trước | Có thể `O(k)` để tìm con đứng trước |

Nếu lưu thêm trường `last_child` tại mỗi cha hoặc `parent` tại mỗi nút, một số thao tác nhanh hơn nhưng tốn thêm tham chiếu và phải cập nhật các bất biến mới.

### 8.3. LCRS không biến cây tổng quát thành “cây nhị phân có ý nghĩa trái/phải”

Ta có thể **mã hóa** cây nhiều nhánh bằng hai liên kết nhìn giống `left` và `right` của cây nhị phân, nhưng ý nghĩa khác:

```text
left  = con đầu tiên
right = anh/chị/em kế tiếp
```

Vì thế **right của nút không phải con phải trực tiếp của nút ấy** theo nghĩa cây nhị phân gốc. Nếu duyệt LCRS bằng thuật toán duyệt nhị phân thông thường mà không giải mã quan hệ, có thể nhận sai quan hệ cha–con và thứ tự mong muốn.

## 9. Cây nhị phân: liên kết con trái, con phải và cha

Trong **cây nhị phân**, mỗi nút có hai vị trí liên kết:

```text
Node:
    value
    left
    right
    parent (có thể không lưu)
```

Ví dụ:

```text
           8
          / \
         3  10
          \   \
           6  14
```

Nút 3 có **con phải** 6 mà không có con trái. Việc biểu diễn `left=None` và `right=6` giữ được thông tin vị trí; lưu `children=[6]` đơn thuần không nói rõ 6 thuộc bên trái hay bên phải nếu không có quy ước khác.

### 9.1. Các bất biến khi lưu thêm `parent`

Với mỗi nút `u`:

- Nếu `u.left=v` thì `v.parent=u`.
- Nếu `u.right=v` thì `v.parent=u`.
- Không được để `u.left is u.right` trỏ cùng một nút khác `None`.
- Gốc có `parent=None`; mọi nút khác gốc có đúng một cha.
- Không có chu trình và mọi nút được quản lý đều tới được từ gốc.

**Cây nhị phân thường** không tự có tính chất **cây tìm kiếm nhị phân (BST)** như `key(left)<key(root)<key(right)`. Thứ tự khóa là một **bất biến bổ sung** của BST. Tương tự, cấu trúc binary heap có tính chất ưu tiên theo quan hệ cha–con nhưng không phải mọi cây nhị phân đều là heap.

### 9.2. Mã Python ngắn cho cây nhị phân

```python
from dataclasses import dataclass


@dataclass(eq=False)
class BinaryNode:
    value: int
    parent: BinaryNode | None = None
    left: BinaryNode | None = None
    right: BinaryNode | None = None


root = BinaryNode(8)
left = BinaryNode(3, parent=root)
right = BinaryNode(10, parent=root)
root.left = left
root.right = right

leaf = BinaryNode(6, parent=left)
left.right = leaf

assert root.parent is None
assert root.left is left
assert left.right is leaf
assert leaf.parent is left
```

Đoạn mã tạo cây trực tiếp để minh họa liên kết; trong thư viện thực, nên dùng phương thức `set_left`/`set_right` có kiểm tra trước để tránh vô tình gán một nút đã có cha hoặc tạo chu trình.

### 9.3. Khi nào nên dùng nút nhị phân thay vì danh sách con?

- Khi bài toán **quy định vị trí trái/phải**, ví dụ cây biểu thức nhị phân hoặc BST.
- Khi số vị trí con cố định là hai và cần truy cập hai vị trí trong `O(1)`.
- Khi cần một trong các bất biến bổ sung như thứ tự BST hoặc heap.

Một danh sách con tổng quát cho phép bậc nút tùy ý. Một cây nhị phân cần bảo toàn **hai vai trò con cụ thể**, dù một vị trí đang rỗng.

## 10. Quyền sở hữu và vòng tham chiếu trong bộ nhớ

Khi lưu cả `parent` và `children`, về mặt cấu trúc đối tượng sẽ xuất hiện đường tham chiếu hai chiều:

```text
parent.children chứa child
child.parent trỏ ngược về parent
```

Điều này **không phải chu trình của quan hệ cha → con** theo định nghĩa toán học: chu trình chỉ xuất hiện nếu đi **theo cạnh cha → con** lại quay về một nút cũ. Nhưng các tham chiếu đối tượng theo cả hai chiều vẫn tạo ra một **vòng tham chiếu** trong đồ thị đối tượng, có thể ảnh hưởng đến cách quản lý bộ nhớ của một số ngôn ngữ.

### 10.1. Python

Python có cơ chế quản lý bộ nhớ có thể thu gom nhiều chu trình tham chiếu khi không còn tham chiếu ngoài, nhưng không nên giả định rằng **tháo liên kết đồng nghĩa lập tức giải phóng toàn bộ cây con**. Nếu caller còn giữ một nút, các nút tới được từ đó vẫn có thể tồn tại.

### 10.2. C++: phân biệt sở hữu và tham chiếu ngược

Một thiết kế có thể cho **cha sở hữu con** qua `std::unique_ptr` và con lưu `Node* parent` **không sở hữu**. Điều này tránh vòng sở hữu giữa cha và con.

```cpp
#include <cassert>
#include <memory>
#include <string>
#include <utility>
#include <vector>

struct Node {
    std::string value;
    Node* parent = nullptr;  // tham chiếu ngược, không sở hữu
    std::vector<std::unique_ptr<Node>> children;

    explicit Node(std::string v) : value(std::move(v)) {}
};

Node& append_child(Node& parent, std::string value) {
    auto child = std::make_unique<Node>(std::move(value));
    child->parent = &parent;

    Node& reference = *child;
    parent.children.push_back(std::move(child));
    return reference;
}

int main() {
    auto root = std::make_unique<Node>("A");
    Node& b = append_child(*root, "B");
    append_child(*root, "C");
    Node& e = append_child(b, "E");

    assert(b.parent == root.get());
    assert(e.parent == &b);
    assert(root->children.size() == 2);
}
```

Trong mô hình này, `std::vector<std::unique_ptr<Node>>` có thể cấp lại vùng chứa **các smart pointer**, nhưng bản thân các đối tượng `Node` mà `unique_ptr` sở hữu vẫn ở vị trí riêng; tham chiếu tới nút có thể tiếp tục hợp lệ **miễn là nút chưa bị xóa hoặc hủy**. Khi gỡ một `unique_ptr` sở hữu cây con, các con có thể bị hủy; mọi `Node*` ở bên ngoài trỏ vào phần bị hủy trở nên không hợp lệ.

**Không nên** dùng `shared_ptr` theo cả chiều cha→con và con→cha một cách không suy nghĩ: vòng sở hữu mạnh có thể giữ các đối tượng không được giải phóng khi không còn chủ sở hữu bên ngoài. Nếu thực sự cần sở hữu chia sẻ, một hướng thường phải dùng tham chiếu yếu như `weak_ptr` và hợp đồng vòng đời rõ ràng.

## 11. Chi phí bộ nhớ của các cách biểu diễn

Gọi `n` là số nút và `e=n-1` là số cạnh của một cây không rỗng. Các cách biểu diễn thường có tổng bộ nhớ **`Θ(n)`** theo số nút, nhưng hằng số rất khác nhau.

| Biểu diễn | Phần liên kết lưu trữ | Đánh đổi đáng chú ý |
|---|---|---|
| **Chỉ mảng cha** | Một ID cha cho mỗi nút, khoảng `n` ID | Gọn, đi lên nhanh; tìm mọi con mất `O(n)` nếu không có chỉ mục |
| **Danh sách con theo ID** | Một danh sách con/nút và tổng `n-1` ID con | Duyệt xuống tốt; muốn đi lên cần thêm parent |
| **Nút có `parent` + `children`** | Một tham chiếu cha/nút, một danh sách con/nút và tổng `n-1` tham chiếu con | Hai chiều thuận tiện, overhead đối tượng/list |
| **LCRS không parent** | Hai tham chiếu `first_child` và `next_sibling`/nút | Số trường liên kết cố định, con thứ `i` phải đi qua sibling |
| **Nút nhị phân `left/right`** | Hai vị trí con/nút; tùy chọn một parent | Phù hợp đúng hai vị trí trái/phải |
| **Mảng `k` vị trí con cố định** | `k` vị trí cho mỗi nút | Truy cập vị trí nhanh nhưng phí slot null nếu cây thưa |

**Không được suy từ ký hiệu `Θ(n)` rằng các biểu diễn dùng cùng số byte.** Một tham chiếu, ID nguyên, đối tượng Python, vector rỗng, hoặc node cấp phát riêng có chi phí khác nhau tùy runtime và môi trường.

Nếu mỗi nút có nhiều metadata (nhãn, trọng số, dấu thăm, khoảng thời gian, chiều cao...), hãy tách **bộ nhớ dữ liệu** khỏi **bộ nhớ liên kết** khi so sánh.

### 11.1. Tính cục bộ bộ nhớ (*cache locality*)

Mảng cha hoặc những mảng ID liên tiếp có thể thuận lợi cho việc quét toàn bộ cấu trúc. Cây các đối tượng cấp phát riêng có thể dẫn tới nhiều phép truy cập bộ nhớ rời rạc khi lần theo `parent` hoặc `children`.

Tuy nhiên, locality không chỉ phụ thuộc một từ “mảng” hay “con trỏ”; nó còn phụ thuộc cách cấp phát, kích thước nút, thứ tự duyệt và mức độ sử dụng dữ liệu. Một mảng con `children` lưu liên tiếp các **tham chiếu**, nhưng các **đối tượng con** vẫn có thể nằm rải rác trong bộ nhớ.

## 12. Bảng độ phức tạp theo thao tác

Giả định cây có `n` nút, chiều cao `h`, nút `u` có `k=degree(u)` con, và thao tác đọc/ghi một tham chiếu có chi phí hằng số. Mảng danh sách con dùng mảng động với append cuối `O(1)` khấu hao; không tính chi phí sao chép dữ liệu giá trị lớn.

| Thao tác | `parent + children list` | Chỉ mảng `parent[i]` | LCRS `first_child/next_sibling` |
|---|---|---|---|
| Tìm cha của nút đã biết | `O(1)` | `O(1)` | `O(n)` xấu nhất nếu không thêm parent |
| Lấy con đầu | `O(1)` nếu còn con | `O(n)` để quét | `O(1)` |
| Liệt kê tất cả `k` con | `O(k)` | `O(n)` | `O(k)` |
| Lấy con thứ `i` | `O(1)` nếu list và `i` hợp lệ | `O(n)` để quét/chọn | `O(i)` |
| Thêm lá vào cuối danh sách con | `O(1)` khấu hao | `O(1)` nếu ID mới/chỗ chứa có sẵn | `O(k)` nếu phải tìm anh/chị/em cuối |
| Tách một con đã biết khỏi cha | `O(k)` nếu `children` là list | Gán lại cha `O(1)` nhưng thành rừng/đổi root | `O(k)` nếu cần tìm sibling trước |
| Đi từ nút về gốc | `O(depth)≤O(h)` | `O(depth)≤O(h)` | Có thể `O(n)` hoặc hơn nếu phải tìm cha từng bước |
| Duyệt toàn cây | `O(n)` | `O(n)` sau khi xây `children`; nếu quét parent cho mỗi nút có thể `O(n²)` | `O(n)` |
| Tìm nút theo nhãn không có chỉ mục | `O(n)` | `O(n)` | `O(n)` |
| Bộ nhớ liên kết tổng | `O(n)` | `O(n)` | `O(n)` |

**Lưu ý cách đọc bảng:** “Tách con” trong mảng cha chỉ sửa `parent[i]` nhanh về mặt vật lý nhưng có thể tạo ra **hai gốc**, do đó không còn là một cây đơn gốc nếu không có hợp đồng mới. Nếu bài toán yêu cầu xóa và giải phóng toàn bộ cây con, còn phải duyệt qua các nút bị xóa hoặc cập nhật hệ thống quản lý dung lượng.

### 12.1. DFS, BFS và bộ nhớ phụ

Trong một cây đúng với `n` nút:

- **DFS đệ quy** duyệt từng nút/cạnh một lần: `O(n)` thời gian, call stack `O(h)`.
- **DFS tường minh** dùng stack chứa những nút đang chờ: `O(n)` thời gian, stack có thể lên tới `O(n)` với cây tổng quát có nút rất nhiều con (ví dụ cây hình sao).
- **DFS tường minh dùng frame giữ iterator của mỗi nút đang đi sâu** có thể chỉ cần `O(h)` frame, đổi lại code phức tạp hơn.
- **BFS** dùng queue: `O(n)` thời gian và có thể cần `O(w)` bộ nhớ phụ, với `w` là độ rộng lớn nhất theo mức.

Không được mặc định mọi DFS tường minh luôn dùng `O(h)` chỗ: dạng stack chứa **toàn bộ anh/chị/em chưa thăm** như hàm `preorder` ở trên có thể dùng `O(n)` ở cây có một nút với `n-1` con.

### 12.2. Khi có chỉ mục theo giá trị

Nếu thường hỏi “tìm nút có ID `x`”, có thể bổ sung một bảng băm `id → node`. Việc tìm theo ID có thể đạt `O(1)` kỳ vọng dưới giả định băm phù hợp, nhưng cần:

- ID duy nhất và ổn định;
- thêm/xóa nút phải cập nhật cả chỉ mục;
- bộ nhớ tăng theo số nút;
- không coi tìm theo ID là `O(1)` **xấu nhất** nếu chỉ mục là hash map thông thường.

Đây là ví dụ dùng kết hợp **cây** và **bảng băm** để đạt các thao tác mà một trong hai cấu trúc riêng lẻ không thực hiện tối ưu.

## 13. Cây có gốc khác đồ thị tổng quát ở điểm nào?

Một cây có gốc là một trường hợp đặc biệt của đồ thị: có đúng một đường đơn vô hướng từ gốc đến mỗi nút, và chọn hướng cha → con tạo quan hệ phân cấp rõ ràng.

Ở đồ thị tổng quát, một đỉnh có thể có **nhiều cạnh đi vào**, tồn tại nhiều đường khác nhau từ một đỉnh đến đỉnh khác, và có chu trình. Chỉ giữ một `parent` cho mỗi đỉnh khi duyệt DFS/BFS là đang xây dựng **một cây duyệt** (*traversal tree*), không phải lưu mọi cạnh của đồ thị gốc.

Ví dụ:

```text
Đồ thị:
A → B
A → C
B → D
C → D

D có hai đường từ A:
A → B → D
A → C → D
```

Nếu buộc `D` có đúng một cha trong cây duyệt, phải chọn **B hoặc C**, không thể biểu diễn **cả hai cạnh tới D** bằng một cấu trúc cây đơn giản mà vẫn giữ bất biến đúng một cha.

Với đồ thị có chu trình, DFS/BFS thường dùng tập `visited` để tránh lặp; trong cây hợp lệ, ta có thể duyệt con không cần visited vì bất biến đã loại bỏ chu trình và chia sẻ nút.

## 14. Ứng dụng và lựa chọn biểu diễn

### 14.1. Cây thư mục

Một thư mục lưu danh sách mục con; mỗi mục biết thư mục cha giúp đi lên và tính đường dẫn. Nếu cần tra nhanh một tên con, có thể dùng `dict[name] → child` thay vì quét list.

- Nếu tên trong cùng thư mục phải duy nhất, đó là **bất biến nghiệp vụ** bổ sung; không phải quy tắc của mọi cây.
- Di chuyển thư mục phải ngăn việc chuyển một thư mục vào chính cây con của nó.
- Đổi tên thư mục cần cập nhật chỉ mục tên nếu có.

### 14.2. Cây DOM hoặc cấu trúc giao diện

Một nút giao diện có thể có nhiều thành phần con có **thứ tự**. Trường `parent` thuận tiện khi xử lý sự kiện từ nút con đi lên; danh sách `children` thuận tiện khi render từ gốc xuống.

Phải xác định liệu một thành phần có thể thuộc nhiều cha hay không. Nếu framework cho phép một đối tượng được tái sử dụng ở nhiều vị trí bằng cơ chế đặc biệt, đó có thể là **mô hình khác** với cây nút vật lý một cha.

### 14.3. Cây biểu thức

Biểu thức `(a+b)×c` có thể có:

```text
         ×
        / \
       +   c
      / \
     a   b
```

Đây là cây nhị phân có vị trí trái/phải rõ. Duyệt hậu tự cho `a,b,+,c,×`, thuận tiện khi tính giá trị. Không phải cây biểu thức nào cũng có đúng hai con ở mọi nút: toán tử một ngôi, biến và hằng số có thể có bậc khác nhau.

### 14.4. Cây tìm kiếm và heap

- **BST:** bổ sung bất biến thứ tự theo khóa trên các cây con trái/phải. Có thể lưu `left/right/parent`, cần thêm cơ chế cân bằng nếu muốn cận `O(log n)` xấu nhất cho tìm/chèn/xóa.
- **Binary heap đầy đủ gần như hoàn chỉnh:** thường lưu **bằng mảng** thay vì đối tượng liên kết; với chỉ số gốc `0`, cha của `i>0` là `(i-1)//2`, con trái `2i+1`, con phải `2i+2` nếu còn trong mảng. Đây là ví dụ cây có thể được biểu diễn **ngầm bằng chỉ số**, không cần con trỏ cha–con.
- **Cây tổng quát nhiều nhánh:** danh sách `children` hoặc LCRS thuận lợi hơn việc cưỡng ép hai vị trí trái/phải có ý nghĩa khác.

### 14.5. Cây quyết định cấu trúc một tài liệu

Một tài liệu có phần, mục, tiểu mục. Biểu diễn parent + children rất tự nhiên: đi lên để tính đường dẫn mục lục, đi xuống để xuất nội dung theo thứ tự. Nếu cần liên kết tham chiếu chéo giữa hai mục ở hai nhánh, những liên kết ấy là **cạnh phụ**, không nên trộn vào `children` rồi làm một nút có hai cha.

## 15. Lỗi thường gặp và cách tránh

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Một nút xuất hiện trong hai danh sách con khác nhau | Nút có hai cha logic; không còn là cây | Kiểm tra quyền sở hữu và cha hiện tại trước khi gắn |
| Quên sửa `child.parent` khi thêm/xóa | Hai chiều không nhất quán | Dùng API attach/detach chung |
| Gắn một tổ tiên làm con của hậu duệ | Tạo chu trình, duyệt có thể không kết thúc | Đi từ cha mới lên gốc kiểm tra có gặp nút cần chuyển |
| So sánh nút chỉ theo `value` | Hai nút có nhãn giống nhau bị nhầm thành một | Dùng danh tính đối tượng/ID bất biến |
| Coi `root=None` như một nút thật | Truy cập thuộc tính của null | Xử lý trường hợp cây rỗng riêng |
| Gọi mọi nút không có con là “nút trong” | Sai định nghĩa | Nút không có con là **lá** |
| Nhầm `depth` và `height` | Tính sai số cạnh và giới hạn stack | Định nghĩa rõ: depth từ gốc; height tới lá xa nhất |
| Kiểm chỉ `n-1` cạnh rồi kết luận là cây | Có thể có chu trình tách rời/thiếu reachability | Kiểm thêm gốc duy nhất, chu trình và tới được |
| Chỉ lưu parent nhưng quên chi phí tìm con | Phải quét toàn mảng mỗi lần tìm con | Dựng `children` hoặc chỉ mục phụ nếu truy cập xuống thường xuyên |
| Dùng LCRS mà đọc `next_sibling` như con phải | Mất ý nghĩa quan hệ cha–con | Duyệt chuỗi sibling để liệt kê các con của một cha |
| Xóa nút mà không xét cây con của nó | Rò rỉ dữ liệu logic hoặc mất tham chiếu | Quy định rõ xóa nút, tháo cây con hay chuyển con lên cha |
| Giữ con trỏ tới nút bị hủy | Truy cập bộ nhớ không hợp lệ trong ngôn ngữ quản lý thủ công | Thiết kế quyền sở hữu/vòng đời rõ |
| Mặc định mọi DFS dùng `O(h)` bộ nhớ | Stack pending siblings có thể đạt `O(n)` | Phân tích biểu diễn stack cụ thể |
| Xem cây có mọi nút nhiều nhất hai con là BST | BST còn đòi bất biến thứ tự khóa | Phân biệt cây nhị phân, BST và heap |
| Cho rằng hai hướng tham chiếu là chu trình cây | Nhầm đối tượng tham chiếu với cạnh cha→con | Kiểm chu trình theo đúng hướng quan hệ đang mô hình hóa |

## 16. Câu hỏi tự luyện và gợi ý

**Bài 1 — Xác định quan hệ.** Với cây `A` có các con `B,C,D`; `B` có `E,F`; `C` có `G`. Hãy cho biết cha của `G`, anh/chị/em của `C`, số nút lá, độ sâu của `F` và chiều cao của `A` theo số cạnh.

*Gợi ý:* `parent(G)=C`; anh/chị/em của C là B và D; lá là D,E,F,G (4 nút); depth(F)=2; height(A)=2.

**Bài 2 — Số cạnh.** Một cây có gốc chứa 150 nút. Nó có bao nhiêu cạnh cha–con? Vì sao số cạnh đó **chưa đủ** để xác nhận một dữ liệu đầu vào là cây?

*Gợi ý:* `149` cạnh; vẫn cần tính liên thông từ gốc, không chu trình và cha duy nhất.

**Bài 3 — Mảng cha.** Cho `parent=[-1,0,0,1,1,2]`. Viết `children[i]` của mỗi nút và nêu thứ tự duyệt tiền tự nếu con được xếp theo chỉ số tăng.

*Gợi ý:* `children=[[1,2],[3,4],[5],[],[],[]]`; preorder `0,1,3,4,2,5`.

**Bài 4 — Dữ liệu sai.** Mảng cha `[-1,0,3,2]` có đúng một root và đúng `n-1` cạnh được chỉ ra. Vì sao vẫn không phải một cây có gốc hợp lệ?

*Gợi ý:* Nút 2 và 3 tạo chu trình riêng; từ gốc 0 không tới được chúng.

**Bài 5 — Bất biến liên kết.** Một lập trình viên thêm nút `X` vào `B.children` nhưng không đặt `X.parent=B`. Bất biến nào bị phá? Một lượt duyệt xuống từ gốc có nhất thiết phát hiện ngay lỗi không?

*Gợi ý:* Bất biến hai chiều bị hỏng. Duyệt xuôi đơn thuần có thể vẫn thấy X; bộ kiểm tra đối chiếu cha–con sẽ phát hiện.

**Bài 6 — Ngăn chu trình.** Cho đường cha–con `A→C→G`. Vì sao không được đặt `G.children.append(A)`? Kiểm tra nào có thể thực hiện trước khi chuyển cây con?

*Gợi ý:* A là tổ tiên của G; đi từ cha mới G lên theo `parent` sẽ gặp A, nên phải từ chối.

**Bài 7 — Chi phí tìm con.** Vì sao mảng cha cho phép lấy cha của nút `i` trong `O(1)` nhưng muốn liệt kê toàn bộ con của `u` có thể tốn `O(n)`?

*Gợi ý:* Mảng chỉ đánh chỉ số theo **nút con**, không lập chỉ mục ngược từ cha tới danh sách con; phải quét tìm các chỉ số có `parent[i]==u`.

**Bài 8 — LCRS.** Một nút `A` có ba con theo thứ tự `B,C,D`. Trong LCRS, `A.first_child` và `B.next_sibling`, `C.next_sibling`, `D.next_sibling` trỏ tới đâu?

*Gợi ý:* Lần lượt là B, C, D và null.

**Bài 9 — Cây nhị phân.** Nút `P` chỉ có một con và con đó là **con phải** `Q`. Vì sao biểu diễn `children=[Q]` có thể không đủ nếu không có quy ước bổ sung?

*Gợi ý:* Không còn biết Q là con trái hay con phải. Dùng hai trường `left/right` với vị trí rỗng rõ ràng.

**Bài 10 — DFS và bộ nhớ.** Một cây hình sao có gốc và 10.000 lá. Với DFS dùng một stack push **tất cả** con rồi pop, stack có thể lớn bao nhiêu? Với DFS dùng frame giữ iterator trên nhánh hiện tại thì khác ra sao?

*Gợi ý:* Cách push toàn bộ con có thể dùng `Θ(n)` phần tử chờ. Cách giữ iterator theo khung lời gọi chỉ cần `O(h)` frame (ở đây `h=1`), nếu mỗi frame giữ tham chiếu tới danh sách con và chỉ số tiếp theo.

**Bài 11 — Tháo cây con.** Cây có 20 nút, một cây con gốc `X` có 7 nút. Sau khi tách X thành một cây riêng, số nút mỗi cây là bao nhiêu? Thay một liên kết cha–con đã đủ để cập nhật biến `size` của hai cây chưa?

*Gợi ý:* Cây cũ còn 13 nút, cây tách có 7 nút. Phải cập nhật số đếm/chủ sở hữu và các chỉ mục phụ nếu có.

**Bài 12 — Phân biệt cây và đồ thị.** Trong đồ thị có `A→B`, `A→C`, `B→D`, `C→D`, tại sao một cấu trúc nút D chỉ có một trường `parent` không thể lưu toàn bộ các cạnh gốc như một cây?

*Gợi ý:* D có hai cạnh đi vào. Cây duyệt có thể chọn một cha cho D nhưng không thể giữ đồng thời cả hai theo bất biến cây.

**Bài 13 — Chọn biểu diễn.** Một hệ thống thư mục cần chuyển nhanh từ con lên cha và duyệt mọi mục con theo thứ tự tạo. Nên chọn liên kết nào? Nếu thêm yêu cầu tìm con theo tên trong thư mục đông, có thể thêm cấu trúc gì?

*Gợi ý:* Lưu `parent` cùng danh sách `children` có thứ tự; có thể bổ sung map `name→child` cho từng thư mục và duy trì nhất quán.

**Bài 14 — Quyền sở hữu trong C++.** Vì sao thiết kế cha sở hữu con bằng `unique_ptr`, còn con trỏ ngược `parent` không sở hữu, thường an toàn hơn dùng `shared_ptr` mạnh theo cả hai hướng?

*Gợi ý:* Tránh vòng sở hữu mạnh khiến bộ nhớ không được giải phóng. Cần bảo đảm vòng đời của `parent` và không dùng con trỏ sau khi nút bị hủy.

**Bài 15 — Heap và liên kết tường minh.** Một binary heap hoàn chỉnh gần như đầy được lưu trong mảng với gốc ở chỉ số 0. Tính chỉ số cha và hai con của nút `i=5`. Vì sao không nhất thiết cần con trỏ?

*Gợi ý:* Cha `(5-1)//2=2`; con trái 11, con phải 12 nếu còn trong mảng. Bất biến hình dạng heap cho phép suy liên kết qua chỉ số.

**Bài 16 — Bảng chi phí.** Một cây có `n` nút và mỗi nút có danh sách con dạng mảng động. Phân tích thời gian của `add_leaf`, `detach_subtree` và `move_subtree` theo `h` và bậc nút cha.

*Gợi ý:* Thêm lá cuối `O(1)` khấu hao; tháo một con khỏi list `O(k)`; chuyển cây con với kiểm tra tổ tiên và tìm/xóa trong list `O(h+k)`. Nếu giải phóng toàn bộ cây con, tính thêm số nút bị loại.

---

**Điểm cần nắm:** Biểu diễn cây bằng **liên kết cha–con** phải bảo đảm gốc duy nhất, mỗi nút không gốc có đúng một cha, mọi nút tới được từ gốc, không chu trình, và các liên kết `parent/children` nhất quán. Lưu **parent** giúp đi lên `O(1)`; lưu **children** giúp đi xuống và duyệt các cây con; lưu cả hai thuận tiện nhưng phải cập nhật đồng bộ. **Mảng cha** gọn cho ID liên tiếp, **danh sách con** hỗ trợ duyệt xuống, **LCRS** mã hóa cây nhiều nhánh bằng hai liên kết, còn **left/right** bảo toàn hai vị trí đặc biệt của cây nhị phân. Lựa chọn biểu diễn dựa trên thao tác cần dùng, độ sâu/bậc cây, chi phí bộ nhớ, quản lý vòng đời và khả năng bảo toàn bất biến.
