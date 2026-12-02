# Tìm đường từ gốc và xác định tổ tiên chung

Trong chương **Duyệt và biến đổi cây** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**, nhiều bài toán bắt đầu bằng hai câu hỏi: **Từ gốc đi qua những nút nào để tới một nút đích?** và **Hai nút có chung tổ tiên gần nhất là nút nào?** Những câu hỏi này xuất hiện trong cây thư mục, cấu trúc tổ chức, cây cú pháp, phân cấp quyền và nhiều thuật toán trên cây.

Một **đường đi từ gốc tới nút** là dãy nút bắt đầu ở root và kết thúc tại nút đích. Trong cây có gốc hợp lệ, mỗi nút có đúng một đường từ root tới nó. Tính chất này cho phép ta tìm đường bằng DFS, lưu lại các nút đã đi qua, rồi so sánh hai đường để tìm **tổ tiên chung thấp nhất (Lowest Common Ancestor — LCA)**.

Bài học trình bày cách tìm đường trong cây nhị phân, cách nhận diện tổ tiên và hậu duệ, ba phương pháp tìm LCA (so sánh đường đi, duyệt đệ quy một lượt và dùng liên kết cha), đồng thời phân biệt cây nhị phân thông thường với BST. Ta sẽ chứng minh tính đúng, phân tích thời gian/bộ nhớ, xử lý nút có giá trị trùng và xem xét trường hợp nhiều truy vấn. Những nguyên tắc này liên hệ với mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị để lựa chọn cấu trúc dữ liệu phù hợp.

## 1. Cây có gốc và đường đi duy nhất

Một **cây có gốc (rooted tree)** có một nút được chọn làm gốc. Mọi nút khác có một cha duy nhất và có thể có một hoặc nhiều con tùy loại cây. Trong bài, phần lớn ví dụ dùng **cây nhị phân** với hai liên kết `left` và `right`.

Xét cây:

```text
                     A
                   /   \
                  B     C
                 / \   / \
                D   E F   G
                   /
                  H
```

Ta có:

- `A` là root.
- `B` và `C` là con của `A`.
- `D`, `E` là con của `B`; `F`, `G` là con của `C`.
- `H` là con trái của `E`.
- Đường từ root tới `H` là `A → B → E → H`.
- Đường từ root tới `G` là `A → C → G`.

**Đường đi (path)** là dãy nút mà mỗi cặp nút liên tiếp có một cạnh nối. Trong cây, giữa hai nút bất kỳ thuộc cùng cây có đúng một đường đi đơn (không lặp cạnh/nút). Nếu có hai đường đi khác nhau giữa cùng một cặp nút, cấu trúc đã có chu trình hoặc không còn là cây theo định nghĩa này.

### 1.1. Độ sâu, tổ tiên và hậu duệ

- **Độ sâu (depth)** của nút `v`: số cạnh từ root tới `v`. Root có depth 0.
- **Tổ tiên (ancestor)** của `v`: nút nằm trên đường từ root tới `v`. Trong bài, dùng quy ước **tổ tiên bao gồm chính nút đó** khi nói về tập tổ tiên; nếu muốn loại chính nó, gọi rõ là tổ tiên thực sự (*proper ancestor*).
- **Hậu duệ (descendant)** của `u`: nút nằm trong cây con gốc `u`; theo quy ước bao gồm chính `u`.
- **Tổ tiên chung (common ancestor)** của `u` và `v`: nút là tổ tiên của cả hai.
- **Tổ tiên chung thấp nhất (LCA)**: tổ tiên chung nằm sâu nhất, tức gần hai nút đích nhất trên cây.

Ví dụ:

| Nút | Đường từ root | Depth |
|---|---|---:|
| `A` | `A` | 0 |
| `B` | `A → B` | 1 |
| `E` | `A → B → E` | 2 |
| `H` | `A → B → E → H` | 3 |
| `G` | `A → C → G` | 2 |

Tổ tiên của `H` (tính cả chính nó) là `{A, B, E, H}`. Tổ tiên của `G` là `{A, C, G}`. Tổ tiên chung là `{A}`, nên `LCA(H,G)=A`.

### 1.2. Tổ tiên chung thấp nhất không nhất thiết là cha

Với `H` và `E`:

- `path(A,H) = A → B → E → H`.
- `path(A,E) = A → B → E`.

Tổ tiên chung sâu nhất là `E`, vì `E` là tổ tiên của `H` và cũng là chính nút thứ hai. Do đó `LCA(H,E)=E`, không phải cha của `E`.

Nếu hai nút nằm ở hai nhánh khác nhau, LCA có thể là một nút tổ tiên ở phía trên. Với `D` và `H`, `LCA(D,H)=B`.

### 1.3. Bất biến cấu trúc cần có

Các thuật toán trong bài giả định:

1. Cây có một root hoặc rỗng.
2. Mỗi nút khác root có đúng một cha.
3. Không có chu trình.
4. Không có nút con được chia sẻ bởi hai cha khác nhau.
5. Các liên kết `left/right` ổn định trong lúc tìm đường.
6. Đích được nhận diện theo **danh tính nút** (object identity) hoặc theo một khóa duy nhất đã được đặc tả.

Nếu cấu trúc có chu trình, chia sẻ nút hoặc thay đổi liên kết giữa lúc duyệt, mã duyệt cây thuần túy có thể lặp vô hạn hoặc xử lý một đối tượng nhiều lần. Trường hợp đó cần xác định lại ngữ nghĩa và có thể phải dùng tập `visited` như khi duyệt đồ thị.

## 2. Biểu diễn nút và nhận diện đích

Ví dụ Python dùng đối tượng nút có `value`, `left`, `right`. Ta đặt `eq=False` cho dataclass để phép so sánh `is` và phép băm mặc định theo danh tính đối tượng được dùng nhất quán:

```python
from __future__ import annotations
from dataclasses import dataclass


@dataclass(eq=False, slots=True)
class Node:
    value: object
    left: Node | None = None
    right: Node | None = None
```

`eq=False` có ý nghĩa trong ví dụ: hai nút khác nhau vẫn là hai nút khác nhau, kể cả khi `value` bằng nhau. Điều này giúp các hàm tìm đường nhận diện đúng **đối tượng đích**.

### 2.1. Vì sao không nên chỉ so sánh giá trị?

Cây hoàn toàn có thể có hai nút cùng mang giá trị `7`:

```text
        A
       / \
      7   7

Hai nút có value bằng nhau, nhưng là hai vị trí khác nhau.
```

Nếu yêu cầu “tìm đường tới nút thứ hai có giá trị 7” mà chỉ truyền `value=7`, API chưa xác định được nút đích nào. Có ba cách giải quyết:

- Truyền **tham chiếu trực tiếp tới nút** cần tìm, như các ví dụ chính trong bài.
- Gán mỗi nút một **ID duy nhất** và tìm theo ID.
- Nếu bài toán bảo đảm giá trị duy nhất, có thể dùng giá trị làm khóa, nhưng phải ghi rõ tiền điều kiện đó.

Trong bài, các hàm `root_to_target_path` và LCA nhận **đối tượng nút**; phép kiểm tra đích dùng `node is target`.

### 2.2. Dựng cây mẫu và giữ tham chiếu đích

```python
A = Node("A")
B = Node("B")
C = Node("C")
D = Node("D")
E = Node("E")
F = Node("F")
G = Node("G")
H = Node("H")

A.left, A.right = B, C
B.left, B.right = D, E
C.left, C.right = F, G
E.left = H

root = A
```

Ta giữ `H`, `G`, `D` như các biến tham chiếu tới nút cụ thể. Nhờ vậy, các truy vấn `LCA(D,H)` hay `LCA(H,G)` không bị mơ hồ dù có thể có các giá trị trùng trong dữ liệu khác.

## 3. Tìm đường từ root tới một nút bằng DFS

Cách trực tiếp là duyệt sâu từ root. Khi đi xuống một nhánh, thêm nút hiện tại vào danh sách `path`. Nếu nhánh đó không chứa đích, bỏ nút ra khi quay lui (*backtracking*).

### 3.1. Mã giả

```text
find_path(node, target, path):
    if node == null:
        return false

    path.append(node)

    if node is target:
        return true

    if find_path(node.left, target, path):
        return true

    if find_path(node.right, target, path):
        return true

    path.pop()
    return false
```

`path` chỉ giữ các nút trên **nhánh đang xét**, không giữ tất cả nút đã duyệt. Khi một nhánh thất bại, `pop()` khôi phục trạng thái trước khi thử nhánh khác.

### 3.2. Cài đặt Python

```python
def root_to_target_path(root: Node | None, target: Node) -> list[Node] | None:
    path: list[Node] = []

    def search(node: Node | None) -> bool:
        if node is None:
            return False

        path.append(node)

        if node is target:
            return True

        if search(node.left):
            return True

        if search(node.right):
            return True

        # Cả hai cây con đều không chứa target.
        path.pop()
        return False

    return path if search(root) else None


path_h = root_to_target_path(root, H)
assert path_h is not None
assert [node.value for node in path_h] == ["A", "B", "E", "H"]

path_g = root_to_target_path(root, G)
assert path_g is not None
assert [node.value for node in path_g] == ["A", "C", "G"]

assert root_to_target_path(root, Node("missing")) is None
assert root_to_target_path(None, H) is None
```

Kết quả là danh sách nút theo thứ tự **root → target**. Nếu không tìm thấy, hàm trả `None`, phân biệt rõ với đường đi có một nút.

### 3.3. Tại sao cần `path.pop()` khi quay lui?

Giả sử tìm `G`:

1. Thêm `A`, rồi thử cây con trái `B`.
2. Thêm `B`, thử `D`, rồi `D` không phải đích và không có con: bỏ `D`.
3. Thử `E`, rồi `H`; các nhánh này không chứa `G`, nên lần lượt bỏ `H`, `E`, `B`.
4. Quay lại `A`, thử cây con phải `C`.
5. Thêm `C`, rồi `F` thất bại, bỏ `F`.
6. Thử `G`, tìm thấy; trả về đường `[A,C,G]`.

Nếu quên `pop()` khi nhánh thất bại, danh sách có thể chứa nút từ nhánh trái đã bỏ qua. Khi đó, kết quả đường đi không còn là một chuỗi cạnh liên tiếp từ root tới target.

### 3.4. Bất biến của danh sách đường đi

Tại đầu mỗi lời gọi `search(node)`:

- Nếu lời gọi đang xét một nút khác `None`, `path` chứa đường từ root tới **cha của `node`**.
- Sau `path.append(node)`, `path` chứa đường từ root tới `node`.
- Nếu tìm thấy target, hàm giữ nguyên đường đó và trả `True`.
- Nếu cả hai cây con thất bại, `path.pop()` đưa danh sách về đúng đường tới cha trước khi trả `False`.

Nhờ bất biến này, khi trả về thành công, `path` chính xác là đường root → target; khi thất bại ở root, `path` trở lại rỗng.

### 3.5. Độ phức tạp

Gọi `n` là số nút và `h` là chiều cao theo số nút:

- **Thời gian:** O(n) trong trường hợp xấu nhất, vì có thể phải duyệt toàn cây để xác nhận target vắng mặt hoặc nằm ở nút cuối.
- **Bộ nhớ phụ trợ:** O(h) cho ngăn xếp đệ quy và danh sách đường đi.
- Nếu cây cân bằng, `h=O(log n)`; nếu cây lệch, `h=O(n)`.

Kết quả đường đi có tối đa `h` nút, nên bản thân danh sách kết quả cũng O(h). Nếu giữ kết quả sau khi hàm kết thúc, nó vẫn chiếm bộ nhớ tương ứng.

## 4. Tìm đường không đệ quy bằng stack

Với cây rất sâu, đệ quy có thể vượt giới hạn stack của ngôn ngữ. Có thể dùng stack tường minh và một bảng `parent` để ghi cha của mỗi nút được phát hiện.

Ý tưởng:

1. Đưa root vào stack và ghi `parent[root] = None`.
2. Lấy một nút ra; nếu đó là target thì dừng.
3. Đưa các con chưa xét vào stack và ghi cha của chúng.
4. Khi tìm thấy target, lần ngược bảng cha về root rồi đảo danh sách.

```python
def root_to_target_path_iter(
    root: Node | None,
    target: Node,
) -> list[Node] | None:
    if root is None:
        return None

    parent: dict[Node, Node | None] = {root: None}
    pending = [root]

    while pending:
        node = pending.pop()

        if node is target:
            break

        # Đẩy phải trước để DFS lấy trái ra trước.
        for child in (node.right, node.left):
            if child is not None and child not in parent:
                parent[child] = node
                pending.append(child)

    if target not in parent:
        return None

    path: list[Node] = []
    current: Node | None = target

    while current is not None:
        path.append(current)
        current = parent[current]

    path.reverse()
    return path


assert [n.value for n in root_to_target_path_iter(root, H)] == [
    "A", "B", "E", "H"
]
assert [n.value for n in root_to_target_path_iter(root, G)] == [
    "A", "C", "G"
]
assert root_to_target_path_iter(root, Node("missing")) is None
```

Ở đây `parent` được dùng như một **bảng băm** ánh xạ đối tượng nút → nút cha. Nhờ `Node` dùng identity equality/hash, hai nút có cùng `value` vẫn là hai khóa khác nhau.

### 4.1. Đánh đổi của cách lặp

- Thời gian vẫn O(n) trường hợp xấu nhất.
- Stack và bảng cha có thể lưu tới O(n) nút, nên bộ nhớ phụ trợ O(n).
- Không phụ thuộc giới hạn đệ quy.
- Có thể dừng sớm khi tìm thấy target, nhưng bảng `parent` vẫn giữ các nút đã phát hiện trước đó.

Bản đệ quy chỉ giữ đường đang xét, thường dùng O(h) bộ nhớ; bản iterative dùng bảng cha đơn giản hơn khi muốn tái tạo đường sau khi tìm thấy nhưng trả O(n) bộ nhớ trong trường hợp xấu nhất. Chọn theo chiều sâu cây, giới hạn runtime và nhu cầu lưu thông tin.

## 5. Từ hai đường root-to-node tìm tổ tiên chung thấp nhất

Giả sử ta đã có:

- `path_p`: đường root → `p`.
- `path_q`: đường root → `q`.

Hai đường cùng bắt đầu ở root. Trong một cây, chúng có một **tiền tố chung liên tiếp**. Tới một nút nào đó, chúng có thể tách sang hai nhánh khác nhau; nút chung cuối cùng trước khi tách chính là **LCA**.

### 5.1. Ví dụ `LCA(D,H)`

```text
Đường tới D: A → B → D
Đường tới H: A → B → E → H
             └──┘
          tiền tố chung

LCA(D,H) = B
```

### 5.2. Ví dụ `LCA(H,G)`

```text
Đường tới H: A → B → E → H
Đường tới G: A → C → G
             └
         tiền tố chung chỉ có A

LCA(H,G) = A
```

### 5.3. Thuật toán so sánh tiền tố

Duyệt hai danh sách cùng chỉ số:

- Nếu hai nút tại vị trí hiện tại là cùng đối tượng, cập nhật `last_common`.
- Khi hai nút khác nhau hoặc một đường kết thúc, dừng.
- `last_common` là nút chung sâu nhất.

```python
def lca_from_paths(
    path_p: list[Node],
    path_q: list[Node],
) -> Node | None:
    last_common = None

    for node_p, node_q in zip(path_p, path_q):
        if node_p is not node_q:
            break
        last_common = node_p

    return last_common


def lowest_common_ancestor_by_paths(
    root: Node | None,
    p: Node,
    q: Node,
) -> Node | None:
    path_p = root_to_target_path(root, p)
    if path_p is None:
        return None

    path_q = root_to_target_path(root, q)
    if path_q is None:
        return None

    return lca_from_paths(path_p, path_q)


assert lowest_common_ancestor_by_paths(root, D, H) is B
assert lowest_common_ancestor_by_paths(root, H, G) is A
assert lowest_common_ancestor_by_paths(root, E, H) is E
assert lowest_common_ancestor_by_paths(root, D, D) is D
```

Hàm trả `None` nếu một trong hai nút không thuộc cây. Nếu `p` và `q` là cùng một đối tượng có trong cây, LCA của chúng là chính nút đó.

### 5.4. Độ phức tạp

Tìm hai đường riêng biệt cần tối đa hai lượt DFS:

- **Thời gian:** O(n) + O(n) + O(h) = O(n).
- **Bộ nhớ:** hai đường có tối đa O(h) nút mỗi đường, cộng stack đệ quy O(h), tổng O(h).
- So sánh tiền tố chỉ cần O(h), không làm tăng bậc thời gian.

Cách này dễ hiểu và hữu ích khi ta còn cần **dùng lại hai đường đi** để dựng đường giữa hai nút, hiển thị breadcrumb hoặc giải thích tổ tiên chung.

## 6. Từ LCA dựng đường đi giữa hai nút

Khi có đường root → `p`, đường root → `q` và vị trí LCA trong hai đường, ta có thể tạo đường duy nhất `p → q`.

Giả sử:

```text
path_p = [A, B, E, H]
path_q = [A, C, G]
LCA = A
```

Đường từ `p` lên LCA là `H → E → B → A`; đường từ LCA xuống `q` là `C → G`. Ghép lại nhưng chỉ giữ LCA một lần:

```text
H → E → B → A → C → G
```

### 6.1. Mã Python

```python
def path_between(
    root: Node | None,
    p: Node,
    q: Node,
) -> list[Node] | None:
    path_p = root_to_target_path(root, p)
    if path_p is None:
        return None

    path_q = root_to_target_path(root, q)
    if path_q is None:
        return None

    common_length = 0
    limit = min(len(path_p), len(path_q))

    while (
        common_length < limit
        and path_p[common_length] is path_q[common_length]
    ):
        common_length += 1

    if common_length == 0:
        return None

    # Bao gồm LCA ở cuối phần đi lên.
    p_to_lca = list(reversed(path_p[common_length - 1:]))
    # Bỏ LCA khỏi phần đi xuống để không lặp nút.
    lca_to_q = path_q[common_length:]

    return p_to_lca + lca_to_q


assert [n.value for n in path_between(root, H, G)] == [
    "H", "E", "B", "A", "C", "G"
]
assert [n.value for n in path_between(root, D, H)] == [
    "D", "B", "E", "H"
]
assert [n.value for n in path_between(root, E, E)] == ["E"]
```

### 6.2. Khoảng cách giữa hai nút

Nếu mỗi cạnh có trọng số 1, khoảng cách là số cạnh trên đường:

\[
dist(p,q)=|path(p,q)|-1.
\]

Với đường `H → E → B → A → C → G`, có 6 nút và 5 cạnh, nên khoảng cách là 5.

Nếu đã biết độ sâu của mỗi nút và LCA:

\[
dist(p,q)=depth(p)+depth(q)-2\,depth(LCA(p,q)).
\]

Công thức này trừ đi hai lần đoạn chung từ root tới LCA. Phần còn lại là đường từ LCA xuống `p` cộng đường từ LCA xuống `q`.

Nếu cạnh có trọng số, thay depth bằng **khoảng cách có trọng số từ root** (tổng trọng số cạnh trên đường root → nút). Công thức tương tự áp dụng khi đường đi trong cây là duy nhất.

## 7. Tìm LCA trực tiếp bằng một lượt đệ quy

Nếu chỉ cần LCA, không nhất thiết phải tạo hai danh sách đường đi. Có thể duyệt cây một lần và trả thông tin lên cha.

### 7.1. Ý tưởng

Với nút hiện tại `node`, xét ba khả năng:

1. Chính `node` là `p` hoặc `q`.
2. `p` nằm trong cây con trái và `q` nằm trong cây con phải (hoặc ngược lại): `node` là LCA.
3. Cả hai nằm trong cùng một cây con: LCA được trả lên từ cây con đó.

Nếu một trong hai nút vắng mặt, cách cài đặt phổ biến chỉ trả nút còn lại. Điều này có thể **không phù hợp** với API yêu cầu cả `p` và `q` phải tồn tại. Ta sẽ dùng phiên bản trả thêm hai cờ hiện diện để xử lý trường hợp đó tường minh.

### 7.2. Mã Python kiểm tra cả hai nút có tồn tại

```python
def lowest_common_ancestor(
    root: Node | None,
    p: Node,
    q: Node,
) -> Node | None:
    def visit(
        node: Node | None,
    ) -> tuple[Node | None, bool, bool]:
        if node is None:
            return None, False, False

        left_lca, left_has_p, left_has_q = visit(node.left)
        right_lca, right_has_p, right_has_q = visit(node.right)

        is_p = node is p
        is_q = node is q

        has_p = is_p or left_has_p or right_has_p
        has_q = is_q or left_has_q or right_has_q

        if is_p or is_q:
            candidate = node
        elif left_lca is not None and right_lca is not None:
            candidate = node
        elif left_lca is not None:
            candidate = left_lca
        else:
            candidate = right_lca

        return candidate, has_p, has_q

    candidate, found_p, found_q = visit(root)
    return candidate if found_p and found_q else None


assert lowest_common_ancestor(root, D, H) is B
assert lowest_common_ancestor(root, H, G) is A
assert lowest_common_ancestor(root, E, H) is E
assert lowest_common_ancestor(root, D, D) is D
assert lowest_common_ancestor(root, D, Node("missing")) is None
```

### 7.3. Vì sao phải trả hai cờ `found_p`, `found_q`?

Nếu chỉ trả một ứng viên LCA, một nút duy nhất có thể bị nhầm là câu trả lời khi nút kia không tồn tại. Ví dụ `p=D` có trong cây nhưng `q` là một object mới không thuộc cây. Thuật toán rút gọn có thể trả `D` vì đã tìm thấy `p`, dù không có tổ tiên chung của **hai nút trong cây**.

Hai cờ cho biết:

- `found_p=True` khi `p` được phát hiện ở chính nút hiện tại hoặc một cây con.
- `found_q=True` tương tự cho `q`.
- Chỉ trả ứng viên nếu **cả hai cờ đều đúng**.

Nếu `p is q`, tại nút đó cả hai cờ đều thành `True`, nên kết quả là chính nút ấy.

### 7.4. Chứng minh tính đúng

Ta chứng minh theo quy nạp trên cây con:

- **Cây rỗng:** không chứa `p` hoặc `q`, trả `(None, False, False)`.
- **Nút hiện tại là `p` hoặc `q`:** nút hiện tại là tổ tiên của chính nó và của mọi nút trong cây con. Nếu nút còn lại xuất hiện bên dưới, nút hiện tại chính là LCA; nếu nút còn lại ở nhánh khác, kết quả vẫn được xác định khi hai kết quả con được kết hợp.
- **Hai nút ở hai cây con khác nhau:** cả hai cây con trả về thông tin hiện diện tương ứng; nút hiện tại là tổ tiên chung đầu tiên từ dưới đi lên, nên là LCA.
- **Cả hai ở cùng một cây con:** ứng viên LCA của cây con đó được truyền lên, vì không có nút con nào sâu hơn mà bao phủ cả hai.
- **Một nút vắng mặt:** cờ tương ứng là `False`, do đó kết quả cuối là `None`.

Mỗi nút được thăm một lần, nên thời gian O(n); độ sâu lời gọi tối đa O(h).

### 7.5. Khi nào nên dùng phương pháp này?

- Chỉ cần LCA, không cần giữ đường đi đầy đủ.
- Muốn xử lý một truy vấn trong một lượt duyệt.
- Muốn phát hiện trường hợp một hoặc cả hai nút không thuộc cây.
- Cần một lời giải có thể mở rộng sang các thuộc tính trả ngược từ cây con.

Nếu đồng thời cần đường đi `p → q`, cách lưu hai đường root-to-node ở mục 5–6 thường tiện hơn vì đã có sẵn dữ liệu để dựng đường.

## 8. Dùng liên kết cha (parent pointer)

Một số cấu trúc cây lưu sẵn tham chiếu `parent` ở mỗi nút. Khi đó, từ một nút bất kỳ ta có thể lần ngược lên root mà không cần tìm lại từ root.

### 8.1. Biểu diễn có parent

```python
@dataclass(eq=False, slots=True)
class ParentNode:
    value: object
    left: ParentNode | None = None
    right: ParentNode | None = None
    parent: ParentNode | None = None


def attach_left(parent: ParentNode, child: ParentNode | None) -> None:
    parent.left = child
    if child is not None:
        child.parent = parent


def attach_right(parent: ParentNode, child: ParentNode | None) -> None:
    parent.right = child
    if child is not None:
        child.parent = parent
```

Các hàm `attach_left` và `attach_right` giữ invariant: nếu `child` là con trái/phải của `parent`, thì `child.parent is parent`. Một cài đặt đầy đủ còn cần tháo liên kết cha cũ nếu cho phép di chuyển một nút từ cha khác; không được để một nút có hai cha.

### 8.2. LCA bằng tập tổ tiên của nút thứ nhất

Cách đơn giản:

1. Đi từ `p` lên root, lưu tất cả tổ tiên vào một set.
2. Đi từ `q` lên root.
3. Nút đầu tiên gặp trong set là tổ tiên chung thấp nhất.

```python
def lca_with_parent(
    p: ParentNode | None,
    q: ParentNode | None,
) -> ParentNode | None:
    ancestors: set[ParentNode] = set()

    current = p
    while current is not None:
        ancestors.add(current)
        current = current.parent

    current = q
    while current is not None:
        if current in ancestors:
            return current
        current = current.parent

    return None
```

Do ta đi từ `q` lên theo thứ tự **nút sâu nhất → tổ tiên gần hơn → root**, tổ tiên chung đầu tiên xuất hiện là nút chung sâu nhất.

### 8.3. Độ phức tạp

Gọi `h_p`, `h_q` là số nút trên chuỗi từ `p`/`q` lên root:

- Thời gian O(h_p + h_q) kỳ vọng, vì thao tác thêm/kiểm tra set dùng bảng băm theo mô hình thông thường.
- Bộ nhớ O(h_p) cho set tổ tiên.
- Nếu cây cân bằng, các độ sâu có thể O(log n); nếu cây lệch, O(n).

Cách này thuận tiện khi cấu trúc đã có `parent`. Nhưng thêm trường `parent` làm tăng bộ nhớ mỗi nút và mọi thao tác chèn, xóa, xoay cây phải cập nhật liên kết cha đúng.

### 8.4. Không có parent thì không thể lần ngược trực tiếp

Trong cây chỉ có `left/right`, một nút không biết cha của nó. Muốn tìm tổ tiên phải:

- Tìm đường từ root tới nút, hoặc
- Duyệt cây từ root với thuật toán LCA một lượt.

Đây là khác biệt quan trọng giữa **dữ liệu có tham chiếu cha** và **dữ liệu chỉ có liên kết từ cha xuống con**. Không thể giả định mọi cây đều có parent pointer.

## 9. LCA trong cây tìm kiếm nhị phân (BST)

BST có thêm invariant thứ tự:

- Khóa trong cây con trái nhỏ hơn khóa nút.
- Khóa trong cây con phải lớn hơn khóa nút.
- Các cây con cũng là BST.

Nếu cả hai khóa `a` và `b` tồn tại trong BST, LCA có thể tìm bằng cách so sánh khóa, không cần duyệt toàn cây.

### 9.1. Ý tưởng phân nhánh

Đặt `low = min(a,b)` và `high = max(a,b)`.

Tại nút `node`:

- Nếu `high < node.key`, cả hai khóa nằm bên trái: đi trái.
- Nếu `low > node.key`, cả hai nằm bên phải: đi phải.
- Nếu `low <= node.key <= high`, `node` là LCA vì hai khóa nằm ở hai phía hoặc một khóa chính là nút hiện tại.

### 9.2. Mã Python và tiền điều kiện

```python
def bst_contains(root: Node | None, key: int) -> bool:
    current = root
    while current is not None:
        if key == current.value:
            return True
        if key < current.value:
            current = current.left
        else:
            current = current.right
    return False


def lca_bst(
    root: Node | None,
    key_a: int,
    key_b: int,
) -> Node | None:
    # Xác nhận cả hai khóa tồn tại để API có nghĩa rõ ràng.
    if not bst_contains(root, key_a):
        return None
    if not bst_contains(root, key_b):
        return None

    low, high = sorted((key_a, key_b))
    current = root

    while current is not None:
        if high < current.value:
            current = current.left
        elif low > current.value:
            current = current.right
        else:
            return current

    return None


bst = Node(
    8,
    Node(3, Node(1), Node(6, Node(4), Node(7))),
    Node(10, None, Node(14, Node(13))),
)

assert lca_bst(bst, 4, 7) is bst.left.right
assert lca_bst(bst, 4, 13) is bst
assert lca_bst(bst, 3, 7) is bst.left
assert lca_bst(bst, 4, 99) is None
```

Để ví dụ rõ ràng, BST này chứa các khóa duy nhất và dùng số nguyên có thứ tự tự nhiên. Trong API thực tế, nếu BST cho phép khóa trùng, cần định nghĩa quy tắc lưu trùng (ví dụ đếm tần suất hoặc quy định khóa trùng đi về một phía) và sửa thuật toán tương ứng.

### 9.3. Vì sao nút phân tách là LCA?

Nếu cả hai khóa nhỏ hơn `node.key`, cả hai nằm trong cây trái; `node` không thể là LCA thấp nhất vì cây con trái đã chứa cả hai. Tương tự nếu cả hai lớn hơn.

Khi `node.key` nằm giữa hai khóa:

- Nếu một khóa bằng `node.key`, `node` là một trong hai nút và là tổ tiên của nút kia.
- Nếu hai khóa ở hai phía, một nút nằm trong cây trái và nút còn lại trong cây phải. Mọi đường từ root tới chúng đều đi qua `node`, và không có nút con nào là tổ tiên chung của cả hai nhánh.

Vì thế, `node` là LCA.

### 9.4. Độ phức tạp

Gọi `h` là chiều cao BST:

- Hai lần xác nhận khóa tồn tại và một lần tìm LCA đều O(h), tổng vẫn O(h).
- Bộ nhớ phụ trợ O(1) cho cách lặp.
- Nếu BST cân bằng, `h=O(log n)`, nên truy vấn O(log n).
- Nếu BST lệch, `h=O(n)`, nên trường hợp xấu nhất O(n).

Không được gọi mọi BST là O(log n). Chỉ cây có bảo đảm cân bằng (AVL, Red–Black Tree...) mới đảm bảo chiều cao logarithmic trong trường hợp xấu nhất.

## 10. So sánh các phương pháp tìm LCA

| Phương pháp | Tiền điều kiện | Thời gian cho một truy vấn | Bộ nhớ phụ trợ | Điểm mạnh |
|---|---|---:|---:|---|
| Hai đường root-to-node | Có root, tìm được từng target | O(n) | O(h) | Dễ hiểu; có sẵn đường đi để dựng path giữa hai nút. |
| Đệ quy một lượt trên cây thường | Có root, cấu trúc cây hợp lệ | O(n) | O(h) | Chỉ cần trả LCA và trạng thái hiện diện; không phải giữ hai đường. |
| Parent pointer + set | Mỗi nút có liên kết cha đúng | O(h_p+h_q) kỳ vọng | O(h_p) | Không cần duyệt toàn cây từ root. |
| BST theo khóa | Cây thỏa invariant BST, khóa truy vấn tồn tại | O(h) | O(1) với bản lặp | Dùng thứ tự khóa để bỏ qua nhánh không liên quan. |
| BST tự cân bằng | BST cân bằng, khóa tồn tại | O(log n) | O(1) với bản lặp | Cận truy vấn logarithmic trong trường hợp xấu nhất. |

Lựa chọn phương pháp cần xem **thông tin cấu trúc có sẵn**. Không có parent pointer thì không thể dùng trực tiếp phương pháp lần ngược cha. Không có invariant BST thì không thể quyết định nhánh chỉ bằng so sánh khóa.

## 11. Nhiều truy vấn LCA trên cùng một cây

Nếu chỉ có một vài truy vấn, DFS O(n) mỗi lần thường đủ đơn giản. Nếu cần trả lời **rất nhiều truy vấn** trên một cây không thay đổi, việc duyệt lại toàn cây cho từng truy vấn có thể tốn O(Qn), với `Q` là số truy vấn.

Một phương án phổ biến là **binary lifting (tổ tiên lũy thừa hai)**:

- Tiền xử lý `depth[v]`.
- `up[v][j]` lưu tổ tiên của `v` cách `2^j` cạnh lên trên.
- Dùng DFS/BFS để tính `depth` và bảng `up`.
- Khi truy vấn LCA, nâng nút sâu hơn lên cùng độ sâu, sau đó nâng cả hai theo các bước lớn nhất mà tổ tiên của chúng còn khác nhau.

### 11.1. Công thức chuyển trạng thái

\[
up[v][0]=parent(v)
\]

\[
up[v][j]=up[\,up[v][j-1]\,][j-1].
\]

Nói cách khác, tổ tiên cách `2^j` cạnh là tổ tiên cách `2^{j-1}` của tổ tiên cách `2^{j-1}`.

Chỉ cần khoảng:

\[
L=\lceil\log_2(n+1)\rceil
\]

mức tổ tiên cho cây có `n` nút.

### 11.2. Độ phức tạp

| Giai đoạn | Thời gian | Bộ nhớ |
|---|---:|---:|
| Duyệt cây tính depth/parent | O(n) | O(n) |
| Xây bảng `up` | O(n log n) | O(n log n) |
| Một truy vấn LCA | O(log n) | O(1) ngoài bảng tiền xử lý |
| `Q` truy vấn | O(Q log n) | Bảng dùng chung O(n log n) |

Đây là cách đánh đổi **tiền xử lý và bộ nhớ** để giảm chi phí truy vấn lặp lại. Nếu cây thường xuyên thay đổi cấu trúc, bảng tổ tiên có thể phải cập nhật hoặc xây lại; không nên dùng bảng tĩnh mà bỏ qua việc thay đổi parent/depth.

Một phương án khác là Euler tour kết hợp RMQ (Range Minimum Query), có các lựa chọn tiền xử lý và thời gian truy vấn khác nhau. Binary lifting dễ trình bày và thường đủ tốt cho bài toán LCA phổ biến.

## 12. Đường đi trong cây tổng quát và đồ thị

Trong **cây có gốc**, giữa hai nút có đúng một đường đơn, nên tìm hai đường root-to-node rồi ghép quanh LCA là đủ.

Trong **đồ thị tổng quát**, có thể có nhiều đường đi, chu trình hoặc không có đường nào. Khái niệm LCA không tự áp dụng cho đồ thị bất kỳ nếu chưa định nghĩa một cây gốc hoặc quan hệ tổ tiên. Để tìm một đường trong đồ thị không trọng số, ta thường dùng BFS và bảng `parent`/`predecessor`; để duyệt sâu, dùng DFS và `visited`.

### 12.1. Vì sao BFS/DFS trên cây không cần visited?

Theo invariant cây:

- Không có chu trình.
- Mỗi nút khác root chỉ có một cha.
- Mỗi nút được tới qua đúng một đường từ root.

Vì vậy, DFS từ root không thể đi vòng về nút đã thăm qua đường khác. Trên đồ thị, điều này không còn đúng; phải đánh dấu visited khi phát hiện nút để tránh lặp.

### 12.2. Dùng bảng băm để ghi cha trong đồ thị

```python
from collections import deque


def graph_path(graph, start, target):
    parent = {start: None}
    pending = deque([start])

    while pending:
        node = pending.popleft()

        if node == target:
            break

        for neighbor in graph.get(node, []):
            if neighbor not in parent:
                parent[neighbor] = node
                pending.append(neighbor)

    if target not in parent:
        return None

    path = []
    current = target
    while current is not None:
        path.append(current)
        current = parent[current]

    path.reverse()
    return path
```

Ở đây dictionary `parent` vừa là **bảng băm** lưu cha vừa đóng vai trò visited: một đỉnh đã có trong `parent` thì không đưa vào queue lần nữa. BFS tìm đường có ít cạnh nhất trong đồ thị không trọng số; điều này khác DFS trên cây, nơi đường đi đơn vốn duy nhất.

### 12.3. Liên hệ với các cấu trúc khác

- **Stack:** DFS dùng LIFO để đi sâu và quay lui.
- **Queue:** BFS dùng FIFO để duyệt theo mức và tìm đường ít cạnh nhất trong đồ thị không trọng số.
- **Bảng băm:** lưu `visited`, `parent`, ID → nút để tra cứu nhanh theo khóa.
- **Mảng:** nếu nút được đánh số `0..n-1`, mảng parent/depth thường gọn và truy cập O(1).
- **Danh sách liên kết:** có thể dùng `parent` pointer nhưng cần cập nhật khi chuyển nút giữa các cha.
- **Heap:** nếu cạnh có trọng số không âm và cần đường ngắn nhất theo tổng trọng số, Dijkstra thường dùng priority queue/heap; BFS đơn thuần không đủ.
- **Cây tìm kiếm:** BST cung cấp hướng đi theo thứ tự khóa, nhưng LCA tổng quát không thể dựa vào phép so sánh nếu cây không thỏa invariant BST.

## 13. Các lỗi và trường hợp biên

### 13.1. Một trong hai nút không thuộc cây

API cần xác định hành vi. Trong bài, các hàm LCA trả `None` nếu một hoặc cả hai nút không thuộc cây. Điều này tránh trả nhầm nút còn lại như thể nó là LCA của cả hai.

Nếu API đảm bảo từ trước rằng `p` và `q` đều thuộc cây, có thể dùng phiên bản rút gọn không cần cờ hiện diện. Nhưng tiền điều kiện phải được nói rõ.

### 13.2. Hai nút giống nhau

Nếu `p is q` và nút có trong cây, LCA là chính nó; đường đi giữa chúng chỉ có một nút, độ dài theo cạnh bằng 0. Nếu chỉ so sánh giá trị và hai nút khác nhau cùng giá trị, kết quả có thể sai.

### 13.3. Một nút là tổ tiên của nút còn lại

Ví dụ `p=E`, `q=H`. LCA là `E`. Không được yêu cầu hai nút phải nằm ở hai nhánh khác nhau; một nút có thể là tổ tiên của nút kia.

### 13.4. Cây rỗng hoặc một nút

- Root rỗng: không có đường tới bất kỳ target nào; LCA là `None`.
- Cây một nút `A`: `LCA(A,A)=A`; target khác không thuộc cây thì kết quả `None`.

### 13.5. Nút có giá trị trùng

Dùng identity hoặc ID duy nhất. Nếu API nhận giá trị, cần đặc tả rõ có thể trả **nút đầu tiên gặp** hay phải tìm **mọi nút có giá trị đó**. Không được ngầm giả định giá trị duy nhất nếu dữ liệu không bảo đảm.

### 13.6. Cây thay đổi trong lúc truy vấn

Nếu một luồng khác sửa `left/right` hoặc `parent` giữa lúc tìm đường, các đường được ghi có thể không còn thuộc cùng một snapshot. Cần khóa, snapshot hoặc giao thức đồng bộ; ví dụ tuần tự trong bài không bảo đảm an toàn đồng thời.

### 13.7. Cây rất lệch và giới hạn đệ quy

Cây có thể suy biến thành một chuỗi dài `n` nút. Các hàm đệ quy có độ sâu O(n) và Python có thể phát sinh `RecursionError`. Dùng phiên bản iterative hoặc tăng giới hạn đệ quy chỉ sau khi hiểu rủi ro stack; tăng giới hạn không làm giảm bộ nhớ O(n).

### 13.8. Parent pointer sai

Nếu `child.parent` không trỏ lại đúng cha hoặc một nút có liên kết cha tạo chu trình, phép lần ngược có thể trả kết quả sai hoặc lặp vô hạn. Mọi thao tác gắn, tháo, di chuyển nút phải duy trì invariant hai chiều.

## 14. Bảng chi phí tổng hợp

Gọi `n` là số nút, `h` là chiều cao, `Q` là số truy vấn LCA và `k` là số nút trên đường kết quả.

| Công việc | Thời gian | Bộ nhớ phụ trợ | Ghi chú |
|---|---:|---:|---|
| Tìm đường root → target bằng DFS đệ quy | O(n) | O(h) | Trả danh sách tối đa h nút. |
| Tìm đường root → target bằng stack + parent map | O(n) | O(n) | Tránh recursion limit, giữ cha của các nút đã phát hiện. |
| LCA bằng hai đường | O(n) | O(h) | Hai DFS, so sánh tiền tố chung. |
| LCA đệ quy một lượt | O(n) | O(h) | Trả candidate và hai cờ hiện diện. |
| LCA với parent pointer + set | O(h_p+h_q) kỳ vọng | O(h_p) | Không cần root. |
| LCA trong BST | O(h) | O(1) bản lặp | Cần invariant BST và khóa tồn tại. |
| LCA trong BST cân bằng | O(log n) | O(1) bản lặp | Chiều cao được bảo đảm logarithmic. |
| Binary lifting: tiền xử lý | O(n log n) | O(n log n) | Phù hợp nhiều truy vấn trên cây tĩnh. |
| Binary lifting: một truy vấn | O(log n) | O(1) | Bảng `up` đã có. |
| Dựng đường p → q từ hai đường root | O(n) để tìm hai đường, O(h) để ghép | O(h) | Đường kết quả có tối đa 2h-1 nút. |

Các cận trên giả định so sánh identity, truy cập liên kết và thao tác bảng băm có chi phí phù hợp. Nếu so sánh khóa dài, hash tốn theo kích thước khóa hoặc tạo bản sao payload, cần cộng thêm chi phí đó.

## 15. Quy trình chọn cách giải

Khi gặp bài toán “tìm đường hoặc tổ tiên chung”, hãy lần lượt hỏi:

1. **Cấu trúc có thật sự là cây không?** Có chu trình hoặc con dùng chung không? Nếu là đồ thị, cần visited và thuật toán graph.
2. **Có root không?** Nếu có, DFS từ root có thể tìm đường; nếu chỉ có hai nút và parent pointer, có thể lần ngược cha.
3. **Đích được nhận diện bằng gì?** Object identity, ID duy nhất hay giá trị có bảo đảm duy nhất?
4. **Có cần đường đi đầy đủ hay chỉ LCA?** Nếu cần path, lưu hai đường root-to-node tiện hơn; nếu chỉ cần LCA, một lượt đệ quy giảm lưu trữ.
5. **Cây có invariant BST không?** Nếu có, dùng so sánh khóa để đi theo một nhánh; nếu không, phải xét cả hai cây con.
6. **Cây có parent pointer không?** Nếu có, dùng chuỗi cha; nếu không, đừng giả định có thể lần ngược.
7. **Một truy vấn hay nhiều truy vấn?** Một vài truy vấn dùng DFS O(n); nhiều truy vấn trên cây tĩnh có thể tiền xử lý binary lifting.
8. **Cây có thể rất sâu không?** Nếu có, cân nhắc thuật toán iterative để tránh giới hạn đệ quy.
9. **Cây có thể thay đổi trong lúc truy vấn không?** Nếu có, cần quy tắc snapshot/đồng bộ và cập nhật metadata cha đúng.

## 16. Tự kiểm tra

**Câu 1.** Với cây mẫu, đường từ root `A` tới `H` là gì?

**Đáp án:** `A → B → E → H`. Mỗi bước đi theo một cạnh từ cha xuống con.

**Câu 2.** Tổ tiên chung thấp nhất của `D` và `H` là nút nào?

**Đáp án:** `B`. Hai đường root tương ứng là `A → B → D` và `A → B → E → H`; tiền tố chung cuối cùng là `A → B`.

**Câu 3.** Tổ tiên chung thấp nhất của `H` và `G` là nút nào?

**Đáp án:** `A`. Hai nút nằm trong hai cây con khác nhau của root.

**Câu 4.** Nếu `p=E` và `q=H`, LCA là gì? Có bắt buộc hai nút ở hai nhánh khác nhau không?

**Đáp án:** LCA là `E` vì `E` là tổ tiên của `H` và được tính là tổ tiên của chính nó. Hai nút không cần nằm ở hai nhánh khác nhau.

**Câu 5.** Vì sao hàm tìm đường phải gọi `path.pop()` khi một nhánh không chứa target?

**Đáp án:** Để khôi phục đường tới cha trước khi thử nhánh khác. Nếu không bỏ nút của nhánh thất bại, đường trả về có thể chứa các nút không nằm trên đường root → target.

**Câu 6.** Tại sao nên so sánh `node is target` thay vì `node.value == target.value` trong ví dụ?

**Đáp án:** Hai nút khác nhau có thể mang cùng giá trị. Identity xác định đúng đối tượng nút cần tìm, tránh nhầm vị trí.

**Câu 7.** Nếu một trong hai nút không nằm trong cây, hàm LCA nên trả gì trong API của bài?

**Đáp án:** `None`. Phiên bản một lượt giữ hai cờ `found_p` và `found_q`, chỉ trả candidate khi cả hai đều đúng.

**Câu 8.** Vì sao LCA trong cây nhị phân tổng quát có thể cần O(n), trong khi LCA trong BST có thể O(h)?

**Đáp án:** Cây tổng quát không có invariant thứ tự khóa, nên có thể phải tìm ở cả hai cây con. BST cho biết cả hai khóa nằm cùng bên nào bằng so sánh, nên chỉ đi theo một đường cao tối đa h.

**Câu 9.** Parent pointer giúp tìm LCA như thế nào?

**Đáp án:** Lưu tất cả tổ tiên của `p` vào set, rồi lần từ `q` lên cha. Nút đầu tiên gặp trong set là tổ tiên chung thấp nhất.

**Câu 10.** Cây lệch có n nút ảnh hưởng gì đến bản đệ quy?

**Đáp án:** Chiều cao có thể O(n), nên stack lời gọi cũng O(n); Python có thể gặp `RecursionError`. Bản iterative tránh giới hạn đệ quy nhưng vẫn cần bộ nhớ cho stack/bảng cha.

**Câu 11.** Vì sao chỉ lưu preorder hoặc giá trị nút không đủ để xác định đường giữa hai nút?

**Đáp án:** Cần biết quan hệ cha–con và vị trí nhánh. Một dãy giá trị duyệt không tự mô tả đầy đủ hình dạng cây nếu thiếu marker hoặc thông tin liên kết.

**Câu 12.** Khi nào binary lifting đáng dùng?

**Đáp án:** Khi cây ít thay đổi và có rất nhiều truy vấn LCA. Tiền xử lý O(n log n), sau đó mỗi truy vấn O(log n), thay vì duyệt O(n) cho từng truy vấn.

**Câu 13.** Trong đồ thị tổng quát, vì sao cần visited khi tìm đường?

**Đáp án:** Đồ thị có thể chứa chu trình và nhiều đường tới cùng đỉnh. Visited tránh lặp vô hạn và tránh đưa một đỉnh vào cấu trúc chờ nhiều lần.

**Câu 14.** Công thức khoảng cách theo depth và LCA là gì?

**Đáp án:** `dist(p,q)=depth(p)+depth(q)-2*depth(LCA(p,q))`, với mỗi cạnh có trọng số 1. Đoạn root → LCA được trừ đi hai lần vì đã bị tính trong cả hai depth.

## Ghi nhớ

- **Đường root → target** là dãy nút bắt đầu ở root và kết thúc ở target; trong cây hợp lệ, đường này duy nhất. DFS có thể tìm đường bằng danh sách path và backtracking.
- **LCA** là tổ tiên chung sâu nhất; có thể tìm bằng cách so sánh tiền tố của hai đường root-to-node, duyệt đệ quy một lượt hoặc lần theo parent pointer.
- **Nhận diện đúng nút rất quan trọng:** hai nút có thể cùng giá trị. Dùng identity hoặc ID duy nhất nếu giá trị không được bảo đảm duy nhất.
- **BST có lợi thế thứ tự:** nếu invariant BST đúng và khóa tồn tại, LCA có thể tìm trong O(h); cây cân bằng cho O(log n), cây lệch có thể O(n).
- Với một vài truy vấn, DFS O(n) thường đơn giản; với nhiều truy vấn trên cây tĩnh, **binary lifting** đổi tiền xử lý O(n log n) lấy truy vấn O(log n).
- Khi cấu trúc có chu trình hoặc chia sẻ nút, đó có thể là **đồ thị**, không còn là cây đơn giản; cần visited và quy tắc duyệt phù hợp. Luôn duy trì invariant liên kết và phân tích cả thời gian lẫn bộ nhớ.
