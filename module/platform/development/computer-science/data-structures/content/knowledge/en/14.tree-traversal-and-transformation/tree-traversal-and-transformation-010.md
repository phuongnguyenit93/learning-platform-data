# Sao chép, giải phóng và duyệt cây có độ sâu lớn

> **Chương:** Duyệt và biến đổi cây  
> **Học phần:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

Cây thư mục, cây cú pháp và cây phân cấp dữ liệu có thể rất sâu. Một cây cân bằng với hàng triệu nút có thể chỉ cao vài chục mức, nhưng một cây suy biến thành **chuỗi** có chiều cao gần bằng số nút. Nếu dùng đệ quy để duyệt, sao chép hoặc giải phóng một cây như vậy, chương trình có thể vượt giới hạn call stack dù tổng số nút vẫn nằm trong bộ nhớ cho phép.

Khi làm việc với cây lớn, cần hiểu ba nhóm thao tác có liên hệ chặt chẽ:

- **Duyệt** (*traversal*): thăm các nút theo thứ tự như preorder, postorder hoặc level-order.
- **Sao chép** (*copy/clone*): tạo cây mới có cấu trúc tương đương và chính sách sao chép dữ liệu rõ ràng.
- **Giải phóng** (*release/destruction*): bỏ quyền sở hữu hoặc tháo liên kết để bộ nhớ được thu hồi đúng cách.

Bài học tập trung vào cách chuyển thao tác đệ quy thành **vòng lặp với stack hoặc queue tường minh**, cách bảo toàn quan hệ cha–con khi clone, và cách giải phóng cây sâu mà không tạo chuỗi hủy đệ quy quá dài. Nội dung kết nối với phạm vi `COMPUTER_SCIENCE_DATA_STRUCTURES`: hiểu bất biến, thao tác, thời gian và bộ nhớ của mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị để chọn cấu trúc phù hợp.

## 1. Cây sâu gây áp lực lên call stack như thế nào?

Với một cây có gốc, gọi:

- `n` là số nút.
- `h` là chiều cao tính theo số cạnh từ gốc tới lá sâu nhất.
- `w` là độ rộng lớn nhất của một mức.
- `degree(v)` là số con trực tiếp của nút `v`.

Một phép DFS đệ quy thường có thời gian `O(n)` vì mỗi nút và cạnh được xử lý số lần hằng số. Tuy nhiên, **bộ nhớ call stack** phụ thuộc vào chiều cao `h`, không chỉ tổng số nút:

\[
T(n)=O(n),\qquad S_{\mathrm{call}}(n)=O(h).
\]

### 1.1. Cây cân bằng và cây dạng chuỗi

Cây gần cân bằng có chiều cao khoảng `O(log n)`. Cây dạng chuỗi có chiều cao `n-1`:

```text
Cây gần cân bằng:            Cây dạng chuỗi:

          A                         A
        /   \                       |
       B     C                      B
      / \   / \                     |
     D   E F   G                    C
                                    |
                                    D
                                    |
                                    ...
```

Với cây chuỗi, lời gọi đệ quy `visit(child)` lồng sâu gần `n` lần. Nếu mỗi lời gọi cần một frame, call stack tăng theo `O(n)`. Một giới hạn độ sâu nhỏ của ngôn ngữ/runtime có thể bị chạm tới trước khi chương trình hết heap.

### 1.2. Đệ quy và stack tường minh

Đệ quy để runtime quản lý các frame. Phiên bản lặp dùng cấu trúc dữ liệu do chương trình quản lý:

- **Stack** cho DFS và thao tác cần quay lại trạng thái cha.
- **Queue** cho BFS/level-order.
- **Frame** chứa nút hiện tại cùng vị trí con tiếp theo nếu cần mô phỏng sát một lời gọi đệ quy.

Chuyển sang stack tường minh **không tự giảm số nút phải thăm** và cũng không làm biến mất nhu cầu lưu công việc đang chờ. Nó giúp tránh giới hạn call stack của một số môi trường và cho phép kiểm soát thứ tự, hủy thao tác hoặc lưu trạng thái duyệt.

## 2. Thứ tự duyệt quyết định cấu trúc công việc cần lưu

Với cây nhiều nhánh có thứ tự, ba kiểu duyệt thường dùng là:

| Thứ tự | Khi xử lý nút | Cấu trúc phụ thường dùng |
|---|---|---|
| **Preorder** | Trước khi đi vào các con | Stack hoặc frame DFS |
| **Postorder** | Sau khi mọi cây con hoàn tất | Stack có trạng thái/phase |
| **Level-order** | Theo từng mức từ gần gốc tới xa | Queue |

### 2.1. Preorder: nút trước, con sau

Với cây:

```text
          A
        / | \
       B  C  D
      / \ |
     E   F G
```

Preorder theo thứ tự con trái sang phải là:

```text
A, B, E, F, C, G, D
```

Cài đặt đệ quy tự nhiên:

```python
def preorder_recursive(node):
    if node is None:
        return
    visit(node)
    for child in node.children:
        preorder_recursive(child)
```

Có thể thay bằng stack. Vì stack là LIFO, nếu muốn thăm con trái trước thì phải push các con **theo thứ tự ngược**:

```python
def preorder_stack(root):
    if root is None:
        return []

    result = []
    stack = [root]

    while stack:
        node = stack.pop()
        result.append(node.value)
        stack.extend(reversed(node.children))

    return result
```

Cách này đúng thứ tự nhưng cần lưu tất cả các con đang chờ của nút vừa lấy ra. Với cây hình sao có một gốc và `n-1` lá, stack có thể chứa `O(n)` nút cùng lúc.

### 2.2. Frame DFS: giữ iterator để chỉ lưu đường đi hiện tại

Nếu muốn mô phỏng tiến trình đệ quy và chỉ giữ một frame cho mỗi nút trên đường đi hiện tại, hãy lưu **iterator con tiếp theo**:

```python
def preorder_frames(root):
    if root is None:
        return []

    result = [root.value]
    stack = [(root, iter(root.children))]

    while stack:
        node, children = stack[-1]
        try:
            child = next(children)
        except StopIteration:
            stack.pop()
        else:
            result.append(child.value)
            stack.append((child, iter(child.children)))

    return result
```

Bất biến của stack: mỗi frame đại diện một nút đã được vào nhưng chưa xử lý hết các con; iterator của frame cho biết **con kế tiếp cần xét**. Khi một cây con kết thúc, frame của nó bị pop và cha tiếp tục từ iterator đã lưu.

- Thời gian: `O(n)` nếu mỗi nút/cạnh được xét một lần.
- Stack phụ: `O(h)` frame.
- Danh sách kết quả trong ví dụ: thêm `O(n)` bộ nhớ; nếu chỉ gọi callback/stream kết quả, có thể không cần giữ toàn bộ output.

Không được sửa danh sách con trong lúc iterator đang được dùng, trừ khi API duyệt có quy định cụ thể về việc đó.

### 2.3. Postorder: phải nhớ thời điểm xử lý nút

Postorder của cây trên là:

```text
E, F, B, G, C, D, A
```

Một frame phải biết các con đã hoàn tất trước khi xử lý cha. Cách mô phỏng bằng trạng thái `expanded`:

```python
def postorder_events(root):
    if root is None:
        return []

    result = []
    stack = [(root, False)]

    while stack:
        node, expanded = stack.pop()
        if expanded:
            result.append(node.value)
        else:
            stack.append((node, True))
            for child in reversed(node.children):
                stack.append((child, False))

    return result
```

Thuật toán này đơn giản, nhưng với một nút có rất nhiều con, nó push toàn bộ con vào stack; stack có thể là `O(n)`. Nếu muốn `O(h)` frame, có thể dùng iterator giống preorder và chỉ append giá trị khi iterator của nút đã cạn:

```python
def postorder_frames(root):
    if root is None:
        return []

    result = []
    stack = [(root, iter(root.children))]

    while stack:
        node, children = stack[-1]
        try:
            child = next(children)
        except StopIteration:
            result.append(node.value)
            stack.pop()
        else:
            stack.append((child, iter(child.children)))

    return result
```

### 2.4. Level-order: queue theo từng mức

BFS dùng queue để thăm gốc trước, rồi lần lượt tới các con, cháu:

```python
from collections import deque


def level_order(root):
    if root is None:
        return []

    result = []
    queue = deque([root])

    while queue:
        node = queue.popleft()
        result.append(node.value)
        queue.extend(node.children)

    return result
```

Thời gian `O(n)`. Queue phụ có thể lên tới `O(w)`, với `w` là số nút lớn nhất trên một mức; trong trường hợp xấu nhất `w=O(n)`.

### 2.5. Chọn stack hay queue

- Cần đi sâu một nhánh rồi quay lui: DFS/stack.
- Cần xử lý theo khoảng cách cạnh từ gốc: BFS/queue.
- Cần xử lý con trước cha để tính kích thước cây con, giải phóng hoặc tổng hợp giá trị: postorder.
- Cần tránh call stack trên cây rất sâu: dùng vòng lặp tường minh, và tính cả bộ nhớ stack/queue phụ.

## 3. Sao chép nông và sao chép sâu

Hai thao tác cùng được gọi là “copy” nhưng có ý nghĩa khác nhau.

**Sao chép nông** (*shallow copy*) tạo một đối tượng gốc mới nhưng những liên kết tới các nút con vẫn trỏ về các đối tượng cũ. Hai cây nhìn có thể giống nhau lúc đầu nhưng **chia sẻ trạng thái**.

**Sao chép sâu** (*deep copy/clone*) tạo nút mới cho mỗi nút trong cây, giữ cấu trúc và thứ tự con; các liên kết cha–con trong cây mới phải trỏ tới **các nút mới**.

### 3.1. Hình dung shallow copy

```text
Cây gốc:                 Bản sao nông:

    A                         A'
   / \                       / \
  B   C                     B   C
   \                         \
    D                         D

A' là đối tượng mới,
nhưng A'.children vẫn trỏ tới B và C cũ.
```

Nếu sửa `B.value` qua một trong hai biến tham chiếu, bên kia cũng thấy thay đổi. Nếu sửa danh sách con dùng chung, cả hai cấu trúc bị ảnh hưởng.

Trong Python:

```python
import copy

shallow = copy.copy(root)
assert shallow is not root
assert shallow.children is root.children
```

Đây không phải clone độc lập của cây.

### 3.2. Deep copy cần bảo toàn cấu trúc

Với một cây có gốc hợp lệ, clone sâu cần đảm bảo:

1. Mỗi nút nguồn có đúng một nút đích tương ứng.
2. Giá trị/nội dung được sao chép theo chính sách đã chọn.
3. Thứ tự các con được giữ nguyên.
4. `clone_root.parent` là `None` nếu clone thành cây độc lập.
5. Nếu `child` là con của `parent` trong nguồn, `clone_child.parent` phải là `clone_parent`.
6. Không liên kết nút nguồn vào cây mới và không chia sẻ danh sách `children`.

Với một cây con được clone độc lập, gốc bản sao thường **không giữ cha bên ngoài** của gốc nguồn. Nếu muốn clone cả ngữ cảnh cha, cần định nghĩa một thao tác khác.

### 3.3. Clone đệ quy đơn giản và giới hạn độ sâu

Mã đệ quy thường dễ hiểu:

```python
def clone_recursive(node):
    if node is None:
        return None

    cloned = TreeNode(copy.deepcopy(node.value))
    for child in node.children:
        child_copy = clone_recursive(child)
        child_copy.parent = cloned
        cloned.children.append(child_copy)

    return cloned
```

Thời gian `O(n)` và call stack `O(h)`, chưa tính chi phí sao chép từng giá trị. Với cây chuỗi sâu, hàm có thể vượt giới hạn đệ quy. Phiên bản lặp ở phần tiếp theo giữ các frame trên heap thay vì call stack.

## 4. Clone cây sâu bằng stack tường minh

Giả sử nút Python có dạng:

```python
from __future__ import annotations

import copy
from dataclasses import dataclass, field


@dataclass(eq=False, slots=True)
class TreeNode:
    value: object
    parent: TreeNode | None = None
    children: list[TreeNode] = field(default_factory=list)
```

Dùng `eq=False` để so sánh danh tính nút thay vì chỉ so giá trị. Hàm clone dưới đây dùng iterator trong mỗi frame, giữ bộ nhớ stack phụ theo chiều cao. Một tập `seen` phát hiện chu trình hoặc nút bị dùng chung bởi nhiều cha — hai trường hợp không hợp lệ đối với cây thông thường.

```python
def clone_tree_iterative(root: TreeNode | None) -> TreeNode | None:
    if root is None:
        return None

    cloned_root = TreeNode(copy.deepcopy(root.value))
    seen = {id(root)}

    # Mỗi frame: (nút nguồn, nút đích, iterator các con nguồn).
    stack = [(root, cloned_root, iter(root.children))]

    while stack:
        source, target, children = stack[-1]

        try:
            child = next(children)
        except StopIteration:
            stack.pop()
            continue

        if child.parent is not source:
            raise ValueError("inconsistent parent-child link")

        identity = id(child)
        if identity in seen:
            raise ValueError("cycle or shared child: input is not a tree")
        seen.add(identity)

        child_copy = TreeNode(
            value=copy.deepcopy(child.value),
            parent=target,
        )
        target.children.append(child_copy)

        stack.append((child, child_copy, iter(child.children)))

    return cloned_root
```

### 4.1. Vì sao liên kết cha trong bản sao phải trỏ tới nút mới?

Trong lúc xử lý một frame gồm `(source, target, iterator)`, `target` là bản sao của `source`. Khi gặp `child`:

- Tạo `child_copy` mới.
- Đặt `child_copy.parent = target`.
- Thêm `child_copy` vào `target.children`.
- Push frame cho cặp `(child, child_copy)` để tiếp tục clone các hậu duệ.

Không được viết `child_copy.parent = source`, vì như vậy cây mới sẽ có liên kết quay ngược sang cây gốc. Đó là lỗi **trộn hai đồ thị đối tượng**.

### 4.2. Kiểm thử các bất biến của clone

```python
root = TreeNode("A")
b = TreeNode("B", parent=root)
c = TreeNode("C", parent=root)
root.children.extend([b, c])

d = TreeNode(["payload"], parent=b)
b.children.append(d)

cloned = clone_tree_iterative(root)

assert cloned is not None
assert cloned is not root
assert [child.value for child in cloned.children] == ["B", "C"]
assert cloned.children[0] is not b
assert cloned.children[0].parent is cloned
assert cloned.children[0].children[0].parent is cloned.children[0]

# Giá trị mutable cũng đã được deep-copy trong ví dụ.
cloned.children[0].children[0].value.append("new")
assert d.value == ["payload"]
assert cloned.children[0].children[0].value == ["payload", "new"]
```

### 4.3. Chính sách sao chép giá trị

Ví dụ dùng `copy.deepcopy` cho từng `node.value`. Điều đó phù hợp khi giá trị là dữ liệu có thể sao chép độc lập. Nhưng ứng dụng thực tế có thể cần:

- Sao chép giá trị bất biến như số/chuỗi mà không cần tạo đối tượng độc lập.
- Dùng callback `clone_value(value)` để định nghĩa cách clone một kiểu dữ liệu riêng.
- Giữ lại tham chiếu tới một tài nguyên dùng chung (ví dụ đối tượng dịch vụ) thay vì sao chép sâu.
- Dùng một `memo` chung nếu nhiều giá trị nút có chủ đích chia sẻ cùng một đối tượng và bản sao cần giữ quan hệ chia sẻ đó.

Nếu giá trị chứa file handle, socket, khóa đồng bộ hoặc tài nguyên bên ngoài, `deepcopy` có thể không hợp lệ hoặc không mang ý nghĩa mong muốn. **Clone cấu trúc cây** và **clone ngữ nghĩa của dữ liệu trong nút** là hai chính sách cần xác định riêng.

### 4.4. Độ phức tạp

Với `n` nút, `h` chiều cao:

| Thành phần | Chi phí |
|---|---|
| Tạo một nút đích cho mỗi nút nguồn | `O(n)` thời gian |
| Xét mọi cạnh cha–con | `O(n)` |
| Stack frame dùng iterator | `O(h)` phụ |
| Tập `seen` kiểm tra danh tính | `O(n)` phụ |
| Toàn bộ cây đích | `O(n)` bộ nhớ |
| Sao chép giá trị | Cộng thêm tổng chi phí clone các giá trị |

Nếu đầu vào được tin cậy và đã được xác minh là cây, có thể bỏ `seen` để giảm bộ nhớ phụ xuống `O(h)`. Nhưng nếu không có kiểm tra chu trình/nút dùng chung, dữ liệu lỗi có thể khiến thuật toán lặp vô hạn hoặc clone sai. Khi xử lý dữ liệu ngoài, chi phí bảo vệ thường đáng được tính rõ.

## 5. Duyệt cây sâu: chọn cách biểu diễn frame theo mục tiêu

Một cách DFS lặp dùng stack các nút và push tất cả con thường ngắn gọn, nhưng stack phụ có thể đạt `O(n)` với một nút có rất nhiều con. Nếu cần giới hạn theo chiều cao, hãy giữ **iterator con tiếp theo** trong frame như ở phần 2.

### 5.1. So sánh hai phiên bản preorder

| Đặc điểm | Stack chứa nút chờ | Stack frame/iterator |
|---|---|---|
| Cách viết | Ngắn, dễ hiểu | Phức tạp hơn một chút |
| Thứ tự con | Push ngược thứ tự mong muốn | Iterator đi theo thứ tự list |
| Bộ nhớ stack xấu nhất | `O(n)` | `O(h)` frame |
| Mô phỏng quay lui về cha | Không lưu rõ iterator | Lưu đúng vị trí tiếp tục |
| Phù hợp | Nút ít con, cần code gọn | Cây sâu/rộng, muốn kiểm soát stack |

### 5.2. BFS và độ rộng lớn nhất

BFS cần giữ các nút của frontier — những nút đã được phát hiện nhưng chưa lấy ra xử lý. Bộ nhớ phụ theo `O(w)`, không phải theo chiều cao. Một cây cực sâu nhưng mỗi nút chỉ có một con có queue rất nhỏ; một cây hình sao có queue chứa gần `n` lá.

Đừng chọn BFS chỉ vì “không đệ quy”: nếu cây rất rộng, queue có thể là nút thắt bộ nhớ. Nếu cần duyệt theo mức nhưng bộ nhớ chặt, có thể xử lý từng mức theo streaming hoặc lưu frontier ngoài bộ nhớ, nhưng phải tính chi phí I/O và giữ thứ tự.

### 5.3. Không sửa cây trong lúc duyệt nếu chưa có quy tắc

Giả sử iterator đang trỏ tới `children` của một nút. Nếu callback xóa hoặc thêm con vào cùng danh sách, hành vi phụ thuộc ngôn ngữ và container: iterator có thể bị vô hiệu, bỏ sót mục hoặc thăm mục mới ngoài dự kiến.

Có ba cách thiết kế thường gặp:

1. **Không cho phép biến đổi cấu trúc trong callback duyệt.**
2. **Duyệt trên ảnh chụp** danh sách con; tốn bộ nhớ phụ và không tự phản ánh thay đổi.
3. **Định nghĩa thao tác biến đổi an toàn** bằng chỉ số/iterator cập nhật rõ ràng, kèm bất biến và thứ tự thăm cụ thể.

Đối với clone, nguồn nên bất biến trong suốt quá trình sao chép. Nếu một thread khác có thể sửa cây đồng thời, cần khóa, snapshot hoặc giao thức phiên bản; chỉ dùng stack tường minh không làm thao tác clone trở thành nguyên tử.

## 6. Giải phóng cây trong ngôn ngữ có garbage collector

Trong Python, Java, C# và nhiều runtime khác, chương trình thường **không gọi free từng nút**. Khi một đối tượng không còn được tham chiếu theo quy tắc runtime, bộ thu gom bộ nhớ có thể thu hồi nó.

Với mô hình cha giữ danh sách con và con giữ tham chiếu ngược tới cha, đồ thị đối tượng có **vòng tham chiếu**. Vòng tham chiếu không phải chu trình trong quan hệ cha → con của cây; nó chỉ là hai đối tượng cùng giữ tham chiếu tới nhau.

### 6.1. Python và vòng tham chiếu

Python có cơ chế đếm tham chiếu kết hợp bộ thu gom chu trình. Vì vậy khi chủ sở hữu bỏ tham chiếu tới gốc, nếu không còn tham chiếu bên ngoài tới các nút thì chu trình cha–con có thể được phát hiện và thu gom.

```python
# Giả sử owner.root là gốc cây.
owner.root = None

# Nếu không còn tham chiếu ngoài tới bất kỳ nút nào,
# runtime có thể thu hồi cây khi quá trình GC xử lý.
```

**Không nên kết luận** rằng gán `None` đồng nghĩa mọi byte được trả về hệ điều hành ngay lập tức. Runtime có thể giữ vùng heap để tái sử dụng. Nếu code khác vẫn giữ một nút con, nút đó và những đối tượng còn được tham chiếu từ nó vẫn có thể sống.

### 6.2. Khi nào cần tháo liên kết rõ ràng?

Một ứng dụng có thể cần:

- Gỡ cây khỏi registry/cache để nó không còn được truy cập.
- Hủy các tham chiếu tới tài nguyên bên ngoài theo thứ tự xác định.
- Tránh giữ một cây lớn qua biến tạm hoặc callback.
- Thực hiện cleanup nghiệp vụ trước khi đối tượng được GC.

Khi ấy, hãy thiết kế một thao tác `close()`/`detach()` có hợp đồng rõ. Không nên dựa vào thời điểm GC chạy để đóng file, trả connection hay giải phóng tài nguyên hệ thống quan trọng; dùng context manager hoặc phương thức cleanup xác định.

### 6.3. Vì sao không nên viết hàm xóa đệ quy cho cây sâu?

Một hàm kiểu:

```python
def clear_recursive(node):
    for child in node.children:
        clear_recursive(child)
    node.children.clear()
```

có thể dùng call stack `O(h)`. Với cây chuỗi rất sâu, chính thao tác dọn cây cũng có thể vượt giới hạn đệ quy. Trong Python, GC có thể tự thu gom chu trình, nên thường chỉ cần bỏ tham chiếu sở hữu và đảm bảo không giữ nút ở nơi khác. Nếu cần **duyệt cleanup từng nút**, hãy dùng stack/queue tường minh.

## 7. Giải phóng cây trong C++: quyền sở hữu và hủy đệ quy

Trong C++, nếu mỗi nút sở hữu các con bằng `std::unique_ptr`, việc hủy một nút sẽ hủy vector con; mỗi `unique_ptr` lại hủy nút con, tiếp tục đệ quy xuống sâu.

```cpp
#include <memory>
#include <string>
#include <utility>
#include <vector>

struct Node {
    std::string value;
    Node* parent = nullptr;  // non-owning
    std::vector<std::unique_ptr<Node>> children;

    explicit Node(std::string v) : value(std::move(v)) {}
};
```

Mô hình sở hữu:

- Gốc được giữ bởi `std::unique_ptr<Node>`.
- Cha sở hữu các nút con qua `children`.
- `parent` là con trỏ ngược **không sở hữu**.
- Không tạo `shared_ptr` mạnh theo cả hai hướng, tránh vòng sở hữu khiến nút không được giải phóng.

### 7.1. Vì sao destructor mặc định có thể sâu?

Nếu cây có dạng chuỗi:

```text
root
 └─ child
     └─ child
         └─ child
             └─ ...
```

Khi hủy `root`, vector con hủy `unique_ptr` của nút tiếp theo; nút tiếp theo lại hủy con của nó. Chuỗi destructor có thể lồng sâu `O(h)` lần. Với cây có chiều cao rất lớn, điều này có thể gây stack overflow trong quá trình hủy dù việc duyệt trước đó dùng vòng lặp.

### 7.2. Hủy theo vòng lặp bằng stack sở hữu

Ta có thể di chuyển quyền sở hữu từng nút vào một vector công việc, **lấy hết các con ra trước khi hủy nút cha**. Khi destructor của nút chạy, vector `children` của nó chỉ còn các `unique_ptr` rỗng nên không kéo theo chuỗi hủy con.

```cpp
#include <cstddef>
#include <memory>
#include <utility>
#include <vector>

// node_count phải là cận trên đủ lớn cho số nút trong cây.
// Hàm nhận quyền sở hữu gốc và tiêu thụ toàn bộ cây.
void destroy_tree_iterative(
    std::unique_ptr<Node> root,
    std::size_t node_count
) {
    if (!root) {
        return;
    }

    std::vector<std::unique_ptr<Node>> pending;
    pending.reserve(node_count);  // chuẩn bị trước khi di chuyển ownership

    root->parent = nullptr;
    pending.push_back(std::move(root));

    while (!pending.empty()) {
        auto current = std::move(pending.back());
        pending.pop_back();

        for (auto& child : current->children) {
            if (child) {
                child->parent = nullptr;
                pending.push_back(std::move(child));
            }
        }

        // Mọi unique_ptr con đã được chuyển sang pending.
        // clear() chỉ hủy các unique_ptr rỗng.
        current->children.clear();

        // current giờ không còn nút con sở hữu; destructor không đệ quy xuống cây.
        current.reset();
    }
}
```

### 7.3. Các điều kiện của cách hủy lặp

- Cây phải có cấu trúc sở hữu đúng: mỗi nút con thuộc đúng một `unique_ptr`, không có con trỏ sở hữu vòng.
- `node_count` phải đủ lớn để `pending.reserve(node_count)` dự trữ được chỗ cho toàn bộ nút; nếu biết chính xác số nút càng tốt.
- Hàm tiêu thụ quyền sở hữu gốc; sau lời gọi, caller không được tiếp tục dùng các con trỏ tới nút đã hủy.
- Các `parent` thô được đặt về `nullptr` trước khi nút cha bị hủy; không dùng chúng để truy cập trong quá trình teardown.
- Ví dụ giả định destructor của `Node` và dữ liệu thành viên không tự gọi lại logic hủy cây sâu.

Việc cấp phát vector công việc có thể thất bại. `reserve` được gọi **trước khi di chuyển gốc**, nhưng nếu cấp phát thất bại, tham số `root` vẫn phải bị hủy khi thoát hàm và có thể quay lại destructor đệ quy mặc định. Hệ thống cần bảo đảm tuyệt đối khi thiếu bộ nhớ phải có chiến lược dự phòng phù hợp (ví dụ arena/pool có quy trình hủy riêng), không được coi đoạn code minh họa là giải pháp miễn phí mọi lỗi cấp phát.

### 7.4. Chi phí giải phóng lặp

Mỗi nút được chuyển vào `pending` đúng một lần và bị hủy đúng một lần:

- Thời gian: `O(n)`, không tính chi phí destructor của giá trị riêng.
- Bộ nhớ phụ: tối đa `O(n)` `unique_ptr` trong vector công việc.
- Độ sâu call stack của thuật toán hủy: `O(1)` ở phần điều khiển vòng lặp, nếu destructor của từng nút không tự hủy sâu.

Đây là đánh đổi rõ ràng: **đổi call stack sâu thành bộ nhớ heap cho vector pending**. Nếu số nút đã biết, có thể dự trữ trước để tránh cấp phát lặp trong lúc đang chuyển quyền sở hữu.

## 8. Sao chép cây trong C++ mà không dùng đệ quy

`std::unique_ptr` không thể copy mặc định vì nó đại diện quyền sở hữu độc quyền. Muốn clone phải tạo các nút mới và dựng lại danh sách con. Với dữ liệu nút là chuỗi, ta có thể dùng frame gồm nút nguồn, nút đích và chỉ số con kế tiếp.

```cpp
#include <memory>
#include <string>
#include <utility>
#include <vector>

std::unique_ptr<Node> clone_tree_iterative(const Node* source) {
    if (source == nullptr) {
        return nullptr;
    }

    auto cloned_root = std::make_unique<Node>(source->value);

    struct Frame {
        const Node* source;
        Node* target;
        std::size_t next_child;
    };

    std::vector<Frame> stack;
    stack.push_back({source, cloned_root.get(), 0});

    while (!stack.empty()) {
        Frame& frame = stack.back();

        if (frame.next_child == frame.source->children.size()) {
            stack.pop_back();
            continue;
        }

        const Node* child =
            frame.source->children[frame.next_child++].get();

        auto child_copy = std::make_unique<Node>(child->value);
        child_copy->parent = frame.target;

        Node* child_copy_raw = child_copy.get();
        frame.target->children.push_back(std::move(child_copy));

        stack.push_back({child, child_copy_raw, 0});
    }

    return cloned_root;
}
```

**Bất biến frame:** mỗi frame giữ một nút nguồn và bản sao tương ứng; các con có chỉ số nhỏ hơn `next_child` đã được clone, các con còn lại chưa xử lý. Khi con được clone, liên kết `parent` của bản sao trỏ về đúng nút đích.

Mã này giả định nguồn là cây hợp lệ với sở hữu `unique_ptr` và không bị sửa đồng thời. `Node` có giá trị `std::string` nên copy giá trị theo ngữ nghĩa của chuỗi. Với giá trị phức tạp hơn, phải định nghĩa cách clone riêng. Nếu copy giá trị có thể ném ngoại lệ, việc hủy cây đích chưa hoàn chỉnh cũng cần được tính đến; destructor mặc định của `unique_ptr` có thể đi đệ quy qua phần cây đã tạo. Hệ thống xử lý cây cực sâu và ngoại lệ cần có chiến lược rollback/cleanup an toàn tương ứng.

### 8.1. Kiểm tra clone C++

Sau clone, cần xác nhận:

- Gốc đích khác địa chỉ gốc nguồn.
- Mỗi nút đích là đối tượng mới.
- Thứ tự số lượng con giữ nguyên.
- `child_copy->parent == parent_copy`.
- Không có nút đích nào trỏ sang cây nguồn.
- Thay đổi dữ liệu mutable ở cây đích không làm thay đổi dữ liệu cây nguồn, nếu hợp đồng yêu cầu deep copy.

Nếu chỉ copy danh sách `unique_ptr` hoặc cố copy con trỏ thô, có thể tạo alias hoặc lỗi quyền sở hữu; clone phải **tạo nút mới**, không chia sẻ quyền sở hữu độc quyền.

## 9. Cây không hợp lệ và đồ thị tổng quát

Các thuật toán ở trên giả định đầu vào là **cây**. Nếu dữ liệu thực tế có thể là đồ thị có chu trình hoặc nhiều đường đi tới cùng một đối tượng, cần quyết định một trong hai hợp đồng:

1. **Từ chối dữ liệu không phải cây:** dùng tập danh tính `seen` để phát hiện chu trình/nút dùng chung.
2. **Clone đồ thị:** dùng bảng ánh xạ `source_node → cloned_node` (*memo*) để mỗi nút nguồn chỉ được tạo bản sao một lần, sau đó dựng lại mọi cạnh. Kết quả có thể vẫn là đồ thị, không còn là cây một cha.

### 9.1. Vì sao không dùng một `seen` đơn giản để clone mọi đồ thị?

Với đồ thị:

```text
A → C
B → C
C → A
```

Nếu clone mỗi lần gặp `C` thành một nút mới, quan hệ chia sẻ bị phá và số nút tăng. Nếu không đánh dấu chu trình, thuật toán có thể chạy vô hạn. Clone đồ thị tổng quát cần một **memo**:

```text
Nếu source chưa có trong memo:
    tạo clone và đưa source → clone vào memo
    đưa các cạnh của source vào danh sách công việc

Khi gặp source đã có trong memo:
    tái sử dụng clone đã tạo
```

Cách này giữ được alias và chu trình trong đồ thị đích, nếu đó là mục tiêu. Nhưng trường `parent` đơn nhất của cây không còn đủ để biểu diễn mọi cạnh vào; cần cấu trúc cạnh tổng quát.

### 9.2. Cây con và gốc ngoài

Khi clone một cây con bắt đầu từ nút `x`, cây mới thường đặt `clone_x.parent = None`, dù `x.parent` trong cây nguồn không rỗng. Các hậu duệ vẫn trỏ cha về bản sao tương ứng. Đây là cách tạo một cây độc lập từ một vùng của cây lớn.

Khi giải phóng một cây con trong C++, phải **tháo `unique_ptr` của nó khỏi vector con của cha trước** rồi mới chuyển quyền sở hữu vào hàm hủy. Trong Python, bỏ tham chiếu từ danh sách con của cha và bỏ các tham chiếu sở hữu khác là một phần của việc tách cây con; GC quản lý việc thu hồi đối tượng còn lại.

## 10. So sánh thời gian và bộ nhớ của các thao tác

Đặt `n` là số nút, `h` là chiều cao, `w` là độ rộng lớn nhất. Các cận dưới đây tính thao tác trên liên kết và bỏ qua chi phí sao chép giá trị.

| Thao tác | Thời gian | Bộ nhớ phụ | Ghi chú |
|---|---:|---:|---|
| Preorder đệ quy | `O(n)` | `O(h)` call stack | Có nguy cơ tràn stack nếu cây quá sâu |
| Preorder stack push tất cả con | `O(n)` | `O(n)` xấu nhất | Đơn giản, pending siblings có thể nhiều |
| Preorder frame/iterator | `O(n)` | `O(h)` | Giữ đúng vị trí con tiếp theo |
| Postorder frame/iterator | `O(n)` | `O(h)` | Xử lý cha sau mọi con |
| BFS/level-order | `O(n)` | `O(w)` | Queue giữ frontier của mức |
| Clone lặp có `seen` | `O(n)` | `O(n)` `seen` + `O(h)` stack + cây đích | Bảo vệ trước chu trình/nút dùng chung |
| Clone lặp trên cây đã tin cậy | `O(n)` | `O(h)` stack + cây đích | Không tự phát hiện input sai |
| Tháo liên kết gốc cây con | `O(degree(parent))` nếu dùng list | `O(1)` | Chưa giải phóng các nút |
| Hủy cây C++ lặp | `O(n)` | `O(n)` ownership worklist | Tránh destructor lồng sâu |
| Duyệt/cleanup mọi nút | `O(n)` | Tùy stack/queue | Cần xử lý tài nguyên từng nút theo hợp đồng |

### 10.1. Bộ nhớ kết quả không phải bộ nhớ phụ của thuật toán

Một hàm trả về list chứa toàn bộ giá trị preorder/postorder cần `O(n)` bộ nhớ cho kết quả. Khi nói frame dùng `O(h)`, ta đang nói **bộ nhớ phụ để điều khiển duyệt**, không tính output.

Nếu ứng dụng chỉ cần tính tổng, đếm nút hoặc gửi từng giá trị sang callback, có thể streaming để tránh lưu danh sách kết quả. Nhưng nếu callback tự giữ tất cả giá trị, bộ nhớ cuối cùng vẫn tăng theo số kết quả.

### 10.2. Khi cây có chiều cao lớn nhưng dữ liệu bị giới hạn

Nếu `h≈n`, frame iterator có thể dùng `O(n)` frame — vẫn lớn, nhưng nằm trong heap và không bị giới hạn theo call stack như lời gọi đệ quy. Nếu ngay cả `O(n)` bộ nhớ phụ cũng không phù hợp, cần xem lại mô hình thao tác: duyệt bằng liên kết cha và trạng thái tạm trong nút, dùng Morris traversal cho một số cây nhị phân (đổi liên kết tạm và phải khôi phục chính xác), hoặc lưu trạng thái ngoài bộ nhớ. Những phương pháp đó có ràng buộc và không áp dụng chung cho mọi cây nhiều nhánh.

## 11. Các trường hợp biên phải kiểm tra

- **Cây rỗng:** clone trả `None`/`nullptr`; traversal trả kết quả rỗng; destroy không làm gì.
- **Một nút:** gốc không có con; preorder, postorder và BFS đều thăm đúng một nút.
- **Chuỗi rất sâu:** kiểm tra phiên bản iterative với số nút lớn; tránh phiên bản đệ quy.
- **Một gốc có rất nhiều con:** so sánh stack push-all `O(n)` với frame iterator `O(h)`; BFS cũng có frontier lớn.
- **Giá trị mutable:** clone sâu phải có chính sách sao chép nội dung; thay đổi bản sao không tác động nguồn nếu yêu cầu độc lập.
- **Nút có hai cha hoặc chu trình:** từ chối nếu hợp đồng là cây, hoặc dùng memo nếu đang clone đồ thị.
- **Gốc là cây con:** bản clone độc lập nên có parent null; bản nguồn không bị thay đổi.
- **Đang có tham chiếu bên ngoài:** giải phóng quyền sở hữu không đảm bảo đối tượng biến mất nếu caller vẫn giữ nút.
- **Thao tác đồng thời:** clone/traversal/free cần snapshot hoặc khóa nếu cây có thể bị sửa từ thread khác.
- **Ngoại lệ khi cấp phát/copy:** bảo đảm cây nguồn còn nguyên; cleanup phần cây đích dở dang phải không gây hủy đệ quy sâu nếu đó là yêu cầu.

## 12. Quy trình chọn giải pháp

### Bước 1 — Xác nhận đầu vào thực sự là cây

Kiểm tra gốc, cha–con, không chu trình, không nút dùng chung và khả năng tới mọi nút. Nếu dữ liệu là đồ thị, đổi thuật toán và hợp đồng.

### Bước 2 — Ước lượng chiều cao và độ rộng

Cây sâu cần tránh call stack; cây rộng có thể làm BFS hoặc stack pending siblings chiếm nhiều bộ nhớ. Không chỉ dựa vào số nút `n`.

### Bước 3 — Chọn traversal theo kết quả cần có

- Preorder cho xử lý cha trước con, xuất cấu trúc phân cấp.
- Postorder cho tính toán/cleanup cần xử lý con trước cha.
- BFS cho xử lý theo mức.
- Frame iterator nếu muốn stack điều khiển `O(h)` trên cây tổng quát.

### Bước 4 — Xác định semantics của copy

Shallow hay deep? Có clone giá trị không? Clone một cây con có tách parent bên ngoài không? Nếu đầu vào có alias/cycle, từ chối hay clone như graph bằng memo?

### Bước 5 — Xác định quyền sở hữu và cleanup

Ngôn ngữ GC thường cần bỏ các tham chiếu sở hữu và quản lý tài nguyên tường minh. C++ cần xác định ai sở hữu nút, ai chỉ tham chiếu, và destructor có thể đệ quy sâu hay không.

### Bước 6 — Đo cả thời gian lẫn bộ nhớ phụ

Đo trên cây cân bằng, chuỗi sâu, cây hình sao, dữ liệu thật và các trường hợp lỗi. Ghi thời gian, peak memory, kích thước stack/queue và chi phí clone giá trị; không kết luận chỉ từ Big-O hoặc một ca thuận lợi.

## 13. Những hiểu nhầm thường gặp

| Hiểu nhầm | Cách hiểu đúng |
|---|---|
| “Duyệt `O(n)` thì bộ nhớ cũng chỉ `O(1)`.” | Đệ quy dùng `O(h)` call stack; BFS dùng `O(w)` queue; stack pending có thể `O(n)`. |
| “Chuyển sang vòng lặp làm thuật toán nhanh hơn.” | Chủ yếu thay cách quản lý trạng thái; số nút/cạnh phải thăm vẫn là `O(n)`. |
| “Mọi DFS iterative chỉ cần `O(h)`.” | Chỉ đúng với frame/iterator hoặc cách quản lý phù hợp; push tất cả con có thể `O(n)`. |
| “BFS luôn tiết kiệm bộ nhớ hơn DFS.” | BFS có thể giữ cả một mức rộng `O(w)`; tùy hình dạng cây. |
| “Shallow copy là một cây độc lập.” | Nó có thể chia sẻ danh sách con và các nút nguồn. |
| “Deep copy chỉ cần copy root.” | Phải clone từng nút và dựng lại mọi liên kết cha–con. |
| “Clone nút con rồi giữ parent nguồn cũng được.” | Cây mới bị liên kết chéo sang cây nguồn; parent phải trỏ về bản sao. |
| “deepcopy luôn an toàn với mọi giá trị.” | Tài nguyên, handle hoặc đối tượng đặc biệt có thể không copy được hoặc không nên copy. |
| “Bỏ tham chiếu root trong Python giải phóng ngay mọi byte.” | GC có thời điểm riêng; tham chiếu bên ngoài và allocator ảnh hưởng vòng đời/thu hồi. |
| “unique_ptr tự động hủy cây sâu an toàn.” | Destructor có thể lồng theo độ sâu cây; chuỗi rất sâu có thể tràn call stack. |
| “Đặt children rỗng sau khi hủy cha là đủ.” | Phải chuyển quyền sở hữu các con ra trước, rồi mới hủy nút cha để tránh hủy đệ quy. |
| “Một seen đơn giản clone được mọi đồ thị.” | Đồ thị cần memo source→clone để giữ alias/cycle; cây có thể từ chối cấu trúc không hợp lệ. |
| “Hủy một cây con đồng nghĩa các nút biến mất ngay.” | Caller hoặc cấu trúc khác còn tham chiếu thì đối tượng có thể tiếp tục sống; ownership quyết định. |
| “Clone và traversal có thể chạy trong khi thread khác sửa cây mà không cần quy tắc.” | Có race, iterator invalidation và snapshot không nhất quán; cần đồng bộ hoặc phiên bản. |

## 14. Bài tập tự luyện và gợi ý

**Bài 1 — Chiều cao và call stack.** Một cây chuỗi có `n=50.000` nút. Nếu duyệt preorder đệ quy, chiều sâu frame lớn nhất theo bậc nào? Vì sao phiên bản iterative có thể hữu ích?

*Gợi ý:* `h=n-1=49.999` cạnh; call stack tăng tuyến tính. Vòng lặp với frame lưu trong heap tránh giới hạn call stack runtime, dù vẫn cần bộ nhớ cho trạng thái.

**Bài 2 — Thứ tự preorder.** Với cây `A` có con `[B,C]`, `B` có con `[D,E]`, `C` có con `[F]`, hãy viết preorder trái sang phải. Khi dùng stack push-all, vì sao phải push `C` trước `B`?

*Gợi ý:* `A,B,D,E,C,F`. LIFO nên push ngược thứ tự mong muốn.

**Bài 3 — Stack frame.** Trong preorder frame/iterator, mỗi frame lưu những gì? Điều gì xảy ra khi iterator của nút đã hết?

*Gợi ý:* Nút hiện tại và iterator con tiếp theo. Pop frame để quay về cha và tiếp tục iterator cha.

**Bài 4 — Postorder.** Vì sao phải lưu trạng thái expanded hoặc iterator trong frame khi muốn xử lý nút sau các con?

*Gợi ý:* Cần biết tất cả cây con đã hoàn tất trước khi append/xử lý nút cha.

**Bài 5 — Độ rộng BFS.** Một cây có 100.000 nút nhưng mỗi nút tối đa một con. Queue BFS lớn nhất khoảng bao nhiêu nút? Nếu gốc có 99.999 con thì sao?

*Gợi ý:* Chuỗi: queue gần 1; hình sao: queue có thể gần 99.999 sau khi lấy gốc.

**Bài 6 — Shallow hay deep?** Một shallow copy của root giữ cùng đối tượng children. Nếu thêm một con qua bản sao, điều gì xảy ra với cây nguồn?

*Gợi ý:* Danh sách con dùng chung nên cây nguồn cũng nhìn thấy phần tử mới; hai cấu trúc không độc lập.

**Bài 7 — Parent của bản clone.** Khi clone child từ source sang target, vì sao phải gán child_copy.parent = target thay vì source?

*Gợi ý:* Mọi liên kết trong cây đích phải trỏ tới nút đích; gán nguồn sẽ tạo cạnh chéo giữa hai cây.

**Bài 8 — Clone cây con.** Nút X có cha trong cây gốc và ba cây con. Khi clone bắt đầu từ X thành một cây độc lập, clone_X.parent nên là gì? Các liên kết cha của ba con thì sao?

*Gợi ý:* None; ba con phải trỏ parent về clone_X.

**Bài 9 — Alias.** Hai danh sách con khác nhau cùng chứa tham chiếu tới một đối tượng nút Q. Đây có phải cây thông thường không? seen giúp phát hiện điều gì?

*Gợi ý:* Không, Q có hai cha logic. seen phát hiện một danh tính nút đã được gặp trước.

**Bài 10 — Python GC.** Một cây có parent và children tham chiếu hai chiều. Vì sao bỏ tham chiếu gốc vẫn có thể thu gom được, và vì sao không cam kết thu hồi ngay?

*Gợi ý:* GC chu trình có thể phát hiện các đối tượng không còn reachable từ root bên ngoài; thời điểm thu gom và trả heap phụ thuộc runtime.

**Bài 11 — C++ destructor.** Với unique_ptr con lồng sâu, vì sao hủy root có thể tạo call stack sâu? Cách hủy lặp làm gì trước khi gọi destructor từng nút?

*Gợi ý:* Destructor của cha hủy vector unique_ptr, mỗi con lại hủy con. Hủy lặp chuyển quyền sở hữu các con ra worklist, làm rỗng children rồi mới hủy cha.

**Bài 12 — Bộ nhớ hủy lặp.** Hàm hủy C++ dùng vector pending chứa các unique_ptr. Nếu cây có `n` nút, bộ nhớ phụ xấu nhất là bao nhiêu? Đánh đổi với call stack là gì?

*Gợi ý:* `O(n)` ownership handles; đổi call stack sâu `O(h)` lấy vector worklist trên heap.

**Bài 13 — Clone C++ và exception.** Vì sao một hàm clone lặp vẫn cần nghĩ tới việc dọn cây đích nếu copy giá trị hoặc cấp phát vector ném ngoại lệ?

*Gợi ý:* Cây đích có thể chưa hoàn chỉnh; unique_ptr dọn tự động nhưng destructor mặc định vẫn có thể đệ quy sâu. Hệ thống cần cleanup phù hợp với giới hạn độ sâu.

**Bài 14 — Chọn traversal.** Một ứng dụng cần tính kích thước cây con của từng nút và xử lý cha sau khi tất cả con đã xong. Nên chọn preorder, postorder hay level-order?

*Gợi ý:* Postorder; kết quả cây con có sẵn khi xử lý nút cha.

**Bài 15 — Tính tổng.** Viết ý tưởng duyệt lặp để tính tổng giá trị nguyên của mọi nút mà không tạo danh sách output. Bộ nhớ phụ của frame iterator là bao nhiêu?

*Gợi ý:* Preorder hoặc postorder frame, cộng giá trị ngay khi thăm; `O(h)` frame, không tính dữ liệu cây và một biến tổng.

**Bài 16 — Đồ thị.** Một cấu trúc có chu trình và hai đường đi cùng tới một nút. Vì sao clone cây thông thường không đủ? Cần cấu trúc phụ nào để clone đúng đồ thị?

*Gợi ý:* Cần memo từ nút nguồn sang nút bản sao, tạo mỗi bản sao một lần rồi dựng lại cạnh, giữ alias và chu trình.

---

**Điểm cần nắm:** Cây sâu khiến đệ quy cần call stack `O(h)` và có thể vượt giới hạn runtime khi `h≈n`. Dùng **stack frame/iterator** cho DFS để giữ vị trí con tiếp theo, hoặc **queue** cho BFS theo mức; phân tích bộ nhớ theo chiều cao `h` hay độ rộng `w` và phân biệt với stack push-all có thể `O(n)`. **Clone sâu** phải tạo nút mới và nối parent/children về đúng bản sao; **shallow copy** có thể chia sẻ trạng thái. Với GC, bỏ tham chiếu sở hữu và quản lý tài nguyên theo hợp đồng; với C++ `unique_ptr`, cân nhắc destructor đệ quy và dùng worklist lặp khi cây rất sâu. Luôn xác nhận đầu vào là cây, xác định chính sách clone giá trị, quyền sở hữu và hành vi khi cấp phát/cleanup thất bại.
