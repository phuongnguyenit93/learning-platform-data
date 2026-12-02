# Phát hiện cấu trúc không còn là cây do chu trình hoặc nhiều cha

Một cấu trúc ban đầu được thiết kế như **cây** có thể dần mất tính chất cây sau một phép nối nhầm, một lần tái sử dụng nút hoặc một phép biến đổi con trỏ không đầy đủ. Hai lỗi quan trọng là **chu trình** (*cycle*) và **nút có nhiều cha** (*multiple parents*). Chu trình có thể làm duyệt DFS/BFS lặp mãi; nhiều cha có thể khiến một nút xuất hiện trong nhiều nhánh, làm các thuật toán giả định mỗi nút có đúng một đường từ gốc cho kết quả sai.

Bài thuộc chương **Duyệt và biến đổi cây** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Ta mô hình hóa liên kết con như một đồ thị có hướng, phân biệt cây với DAG và đồ thị tổng quát, phát hiện chu trình bằng DFS có màu và ngăn xếp tường minh, đếm số liên kết đi vào để tìm nhiều cha, chứng minh bất biến, rồi xây dựng quy trình kiểm tra và kiểm thử an toàn. Nội dung kết nối trực tiếp với **stack, queue, bảng băm/set, đồ thị và các phép biến đổi cây**: khi cấu trúc không còn là cây, thuật toán cần được chọn theo cấu trúc thực tế thay vì tên biến hay ý định ban đầu.

## 1. Cây có gốc cần giữ những điều kiện nào?

Trong bài này, ta xét **cây có gốc** (*rooted tree*) được biểu diễn bằng các liên kết từ cha tới con. Với cây nhị phân, mỗi nút có tối đa hai liên kết **left** và **right**.

Một cây hợp lệ có các đặc điểm:

1. Có một **gốc (root)**.
2. Gốc **không có cha**.
3. Mỗi nút khác gốc có **đúng một liên kết cha–con đi vào**.
4. Mọi nút thuộc cây đều **đi tới được từ root** theo các liên kết con.
5. Không có **chu trình** theo hướng từ cha xuống con.

~~~text
Cây hợp lệ:

             A
            / \
           B   C
          / \   \
         D   E   F

root = A
Mỗi nút B, C, D, E, F có đúng một cha.
Không có đường đi theo liên kết con quay trở lại nút đã đi qua.
~~~

Các điều kiện này tạo ra một đường duy nhất từ gốc tới mỗi nút. Đó là nền tảng để định nghĩa cha, cây con, độ sâu, chiều cao và các thứ tự duyệt.

**Lưu ý về cạnh:** ta chỉ tính các liên kết **cha → con**. Nếu lớp nút còn có thuộc tính parent trỏ ngược lên cha để tiện đi lên, liên kết ngược đó là metadata điều hướng; không đưa nó vào đồ thị con khi kiểm tra chu trình, nếu không mọi cạnh cha–con sẽ tạo thành chu trình hai chiều giả.

## 2. Khi nào cấu trúc không còn là cây?

Hai dạng hỏng thường gặp:

### Chu trình theo liên kết con

~~~text
        A
       / \
      B   C
       \ /
        D
        |
        └────► B

Một đường đi có thể quay lại nút đã gặp.
~~~

Ví dụ nhỏ hơn: **A.left = B** và **B.right = A**. Khi đi theo liên kết con, ta có đường **A → B → A**. Một DFS không có kiểm tra chu trình có thể tiếp tục đi mãi.

### Một nút có nhiều cha

~~~text
          A
         / \
        B   C
         \ /
          D

D được tham chiếu bởi cả B và C.
~~~

Trường hợp này **không có chu trình**, nhưng D có hai cha. Cấu trúc là một **DAG** (*directed acyclic graph*, đồ thị có hướng không chu trình) nếu không có đường quay lại. Nó có thể là một DAG hợp lệ về mặt ứng dụng, nhưng **không phải cây có gốc** theo định nghĩa đang dùng.

Hai vấn đề có thể xuất hiện đồng thời. Ví dụ một nút vừa được hai cha tham chiếu, vừa có đường liên kết quay lại tổ tiên. Vì vậy bộ kiểm tra nên báo cáo **chu trình** và **nhiều cha** thành hai kết quả riêng.

## 3. Mô hình hóa liên kết con thành đồ thị có hướng

Ta xem mỗi đối tượng nút là một **đỉnh**, còn mỗi liên kết left hoặc right khác None là một **cạnh có hướng** từ cha đến con.

~~~python
class TreeNode:
    def __init__(self, value, left=None, right=None):
        self.value = value
        self.left = left
        self.right = right
~~~

Ví dụ cây hợp lệ:

~~~python
d = TreeNode("D")
e = TreeNode("E")
b = TreeNode("B", d, e)
c = TreeNode("C")
root = TreeNode("A", b, c)
~~~

Đồ thị liên kết con có:

~~~text
A -> B
A -> C
B -> D
B -> E
~~~

Ta dùng hai khái niệm:

- **Bậc vào (indegree):** số cạnh đi vào một nút từ các nút cha.
- **Tập cha (parent set):** tập các nút khác nhau có liên kết con trỏ tới nút đó.

Với cây hợp lệ, **indegree(root) = 0** và mọi nút khác có **indegree = 1**. Nếu một nút có indegree lớn hơn 1 thì nó có nhiều **liên kết đi vào**; nếu các liên kết đó đến từ nhiều đối tượng cha khác nhau, nó có nhiều cha theo nghĩa thông thường.

Ta cũng cần phát hiện trường hợp một cha vô tình gán **cùng một nút vào cả left lẫn right**. Khi ấy có hai liên kết đi vào từ cùng một cha, dù tập cha phân biệt chỉ có một phần tử. Đây vẫn không phải cây nhị phân hợp lệ vì hai nhánh không độc lập.

## 4. Ba khái niệm phải phân biệt: cycle, multiple parents và shared node

| Hiện tượng | Đặc điểm | Có chu trình? | Có phải cây? |
| --- | --- | --- | --- |
| **Cây hợp lệ** | Gốc không cha; mỗi nút khác gốc có đúng một cha | Không | Có |
| **DAG chia sẻ nút** | Hai đường từ gốc cùng tới một nút | Không nhất thiết | Không |
| **Đồ thị có chu trình** | Có đường đi theo cạnh con quay lại nút đang trên đường đi | Có | Không |
| **Một cha trỏ cùng nút ở hai slot** | Ví dụ left và right cùng tham chiếu một đối tượng | Không nhất thiết | Không phải cây nhị phân đúng nghĩa |
| **Gốc có liên kết đi vào** | Một nút khác đi tới root | Có chu trình nếu nút đó reachable từ root | Không |

**Nhiều đường đi tới một nút** là dấu hiệu cấu trúc chia sẻ. **Một chu trình** là dấu hiệu có đường đi quay lại. Đừng dùng một kiểm tra duy nhất để suy ra cả hai.

Một DAG có nhiều cha có thể là **thiết kế có chủ đích**, ví dụ hai biểu thức cùng tham chiếu một nút con đã tính toán. Nếu ứng dụng cần chia sẻ dữ liệu, hãy gọi nó là DAG/đồ thị có hướng và dùng thuật toán phù hợp; không nhất thiết phải sửa nó thành cây.

## 5. Phát hiện chu trình bằng DFS màu

Một cách chuẩn để phát hiện chu trình trong **đồ thị có hướng** là DFS với ba màu:

- **WHITE (trắng):** chưa được khám phá.
- **GRAY (xám):** đã vào DFS nhưng chưa hoàn tất; nút còn nằm trên đường DFS hiện hành.
- **BLACK (đen):** đã xử lý xong tất cả cạnh đi ra.

Khi xét cạnh **u → v**:

| Màu của v | Ý nghĩa | Hành động |
| --- | --- | --- |
| WHITE | Chưa thăm | Đi sâu vào v |
| GRAY | Đang nằm trên đường DFS hiện hành | Phát hiện **cạnh ngược**, do đó có chu trình |
| BLACK | Đã hoàn tất | Không phải bằng chứng chu trình; tiếp tục xét cạnh khác |

~~~text
DFS đang ở đường:

    A (GRAY)
    |
    v
    B (GRAY)
    |
    v
    C (GRAY)

Có cạnh C -> A:

    C (GRAY) ─────► A (GRAY)

Đây là cạnh quay về một tổ tiên đang hoạt động => có chu trình.
~~~

Vì sao cạnh tới BLACK không đủ để kết luận có chu trình? Trong DAG, hai nhánh có thể cùng hướng tới một nút đã được nhánh trước xử lý xong. Đó là cạnh chia sẻ/cross edge, không phải đường quay về một tổ tiên đang hoạt động.

## 6. Vì sao phải dùng ngăn xếp tường minh?

DFS đệ quy có thể phát hiện chu trình bằng màu, nhưng một cấu trúc sâu hàng trăm nghìn nút có thể vượt giới hạn call stack. Ta có thể mô phỏng DFS bằng stack chứa **(node, next_child_index)**:

1. Đưa nút vào stack và tô GRAY.
2. Xét từng cạnh đi ra của nút ở đỉnh stack.
3. Nếu con WHITE, tô GRAY rồi push khung của con.
4. Nếu con GRAY, ghi nhận chu trình.
5. Nếu con BLACK, bỏ qua cạnh đó.
6. Khi đã xét hết con, tô nút BLACK và pop khung.

Mỗi khung lưu **chỉ số cạnh tiếp theo cần xét**, nên khi quay lại cha, ta tiếp tục đúng vị trí còn dang dở. Đây chính là thông tin mà vòng lặp đệ quy thường giữ trong call frame.

### Mã giả

~~~text
for mỗi đỉnh start chưa thăm:
    color[start] = GRAY
    stack = [(start, 0)]

    while stack không rỗng:
        (u, next_index) = stack.top

        nếu u đã xét hết các cạnh:
            color[u] = BLACK
            stack.pop()
            tiếp tục

        v = cạnh tiếp theo của u
        tăng next_index trong khung u

        nếu color[v] == WHITE:
            color[v] = GRAY
            stack.push((v, 0))
        nếu color[v] == GRAY:
            báo chu trình
        nếu color[v] == BLACK:
            tiếp tục
~~~

Với cấu trúc chỉ reachable từ một root, có thể bắt đầu từ root. Với một đồ thị tổng quát có nhiều thành phần, cần khởi chạy DFS từ **mọi đỉnh còn WHITE**.

## 7. Thu thập đồ thị con và đếm liên kết đi vào

Trước khi kiểm tra chu trình và số cha, ta cần liệt kê các nút **reachable từ root** và các cạnh con. Với cây nhị phân, mỗi nút có tối đa hai cạnh đi ra nên việc thu thập rất đơn giản.

~~~python
def collect_binary_graph(root):
    """Thu thập các nút reachable và cạnh left/right.

    Dùng id(node) để không yêu cầu TreeNode phải hashable.
    Chỉ xét liên kết con, không xét thuộc tính parent nếu có.
    """
    if root is None:
        return {}, {}, {}

    nodes = {id(root): root}
    children = {}
    incoming = {}
    pending = [root]

    while pending:
        node = pending.pop()
        node_id = id(node)
        if node_id in children:
            continue

        child_ids = []
        for child in (node.left, node.right):
            if child is None:
                continue

            child_id = id(child)
            nodes[child_id] = child
            child_ids.append(child_id)
            incoming.setdefault(child_id, []).append(node_id)

            if child_id not in children:
                pending.append(child)

        children[node_id] = child_ids

    return nodes, children, incoming
~~~

**Vì sao dùng id(node)?** Một lớp nút có thể định nghĩa equality nhưng không định nghĩa hash, khiến đối tượng không dùng được làm khóa dict/set. id cho một định danh trong vòng đời đối tượng. Dictionary nodes đồng thời giữ tham chiếu tới các nút, tránh việc đối tượng bị thu hồi trong khi ta còn dùng ID của nó.

incoming[child_id] lưu **mỗi liên kết đi vào**, kể cả khi cùng một cha tham chiếu con ở cả hai slot. Nhờ vậy ta phân biệt được:

- **Số liên kết đi vào** của một nút.
- **Số cha phân biệt** của nút.
- **Liên kết lặp từ cùng một cha**.

Hàm chỉ kiểm tra phần cấu trúc **đi tới được từ root**. Nó không thể phát hiện một đối tượng nút rời rạc nằm đâu đó trong bộ nhớ nhưng không được nối vào root, vì đối tượng đó không thuộc đồ thị reachable mà API nhận vào.

## 8. Cài đặt DFS màu không đệ quy và lấy đường chu trình

Để giải thích lỗi rõ hơn, ngoài cờ has_cycle, ta có thể ghi lại **một hoặc nhiều đường chu trình**. Khi gặp cạnh tới nút GRAY, nút đó đang nằm trong stack. Phần stack từ nút ấy đến đỉnh, rồi quay về nút ấy, tạo thành một chu trình.

~~~python
def find_directed_cycles(children):
    """Trả các đường chu trình phát hiện bằng DFS màu.

    children: dict[node_id] -> list[node_id]
    """
    WHITE, GRAY, BLACK = 0, 1, 2
    color = {node_id: WHITE for node_id in children}
    cycles = []

    for start in children:
        if color[start] != WHITE:
            continue

        color[start] = GRAY
        frames = [(start, 0)]
        position = {start: 0}

        while frames:
            node_id, next_index = frames[-1]

            if next_index >= len(children[node_id]):
                color[node_id] = BLACK
                frames.pop()
                position.pop(node_id)
                continue

            child_id = children[node_id][next_index]
            frames[-1] = (node_id, next_index + 1)

            if color[child_id] == WHITE:
                color[child_id] = GRAY
                position[child_id] = len(frames)
                frames.append((child_id, 0))
            elif color[child_id] == GRAY:
                begin = position[child_id]
                cycle_ids = [
                    frame[0] for frame in frames[begin:]
                ] + [child_id]
                cycles.append(cycle_ids)
            # BLACK: cạnh tới nút đã hoàn tất, không tạo chu trình.

    return cycles
~~~

**Bất biến màu:** mọi nút trong frames đều GRAY; mỗi nút GRAY có đúng một vị trí trong position; mọi nút đã pop khỏi frames được tô BLACK. Vì vậy nếu gặp GRAY, đích của cạnh chắc chắn là một nút trên đường DFS hiện hành.

Một cạnh GRAY có thể phát hiện một chu trình. Nếu đồ thị có nhiều chu trình, danh sách kết quả có thể chứa các chu trình được phát hiện qua những cạnh ngược; nó **không nhất thiết liệt kê mọi chu trình đơn giản có thể tồn tại**. Liệt kê toàn bộ chu trình là một bài toán khác, có thể có số lượng kết quả rất lớn.

## 9. Phát hiện nhiều cha và liên kết con bị lặp

Sau khi thu thập incoming, ta có thể phân loại các nút:

- **Nhiều cha phân biệt:** số ID cha khác nhau lớn hơn 1.
- **Liên kết lặp từ một cha:** cùng một parent ID xuất hiện nhiều lần trong danh sách incoming của child.
- **Nút không phải root có indegree khác 1:** vi phạm cấu trúc cây, thường do 0 hoặc lớn hơn 1 liên kết đi vào.
- **Root có indegree lớn hơn 0:** root được một nút reachable khác tham chiếu; trong một đồ thị hữu hạn reachable từ root, điều này đồng thời tạo chu trình.

~~~python
def inspect_parent_links(nodes, incoming, root):
    root_id = id(root) if root is not None else None
    multiple_parents = []
    duplicate_links = []
    invalid_indegree = []

    for node_id, node in nodes.items():
        parents = incoming.get(node_id, [])
        distinct_parents = list(dict.fromkeys(parents))

        if len(distinct_parents) > 1:
            multiple_parents.append({
                "node": node,
                "parents": [nodes[parent_id]
                            for parent_id in distinct_parents],
            })

        counts = {}
        for parent_id in parents:
            counts[parent_id] = counts.get(parent_id, 0) + 1
        for parent_id, count in counts.items():
            if count > 1:
                duplicate_links.append({
                    "parent": nodes[parent_id],
                    "child": node,
                    "link_count": count,
                })

        expected = 0 if node_id == root_id else 1
        if len(parents) != expected:
            invalid_indegree.append({
                "node": node,
                "actual": len(parents),
                "expected": expected,
            })

    return {
        "root_has_parent": bool(
            root_id is not None and incoming.get(root_id)
        ),
        "multiple_parents": multiple_parents,
        "duplicate_child_links": duplicate_links,
        "invalid_indegree": invalid_indegree,
    }
~~~

**Vì sao không chỉ kiểm tra số cha phân biệt?** Vì trường hợp A.left is A.right có hai liên kết đi vào từ cùng một cha. Tập cha phân biệt chỉ có A, nhưng cây nhị phân vẫn sai: hai slot con không phải hai cây con độc lập. Do đó cần đếm **số cạnh** và **số cha phân biệt** riêng.

## 10. Bộ kiểm tra tổng hợp: cây, DAG chia sẻ hay có chu trình?

Ta ghép hai nhóm kiểm tra: DFS màu tìm chu trình, và thống kê incoming tìm nhiều cha/liên kết lặp.

~~~python
def inspect_binary_structure(root):
    if root is None:
        return {
            "is_tree": True,
            "reachable_count": 0,
            "cycle_paths": [],
            "root_has_parent": False,
            "multiple_parents": [],
            "duplicate_child_links": [],
            "invalid_indegree": [],
        }

    nodes, children, incoming = collect_binary_graph(root)
    cycle_ids = find_directed_cycles(children)
    parent_report = inspect_parent_links(nodes, incoming, root)

    is_tree = (
        not cycle_ids
        and not parent_report["root_has_parent"]
        and not parent_report["multiple_parents"]
        and not parent_report["duplicate_child_links"]
        and not parent_report["invalid_indegree"]
    )

    cycle_paths = [
        [nodes[node_id] for node_id in path]
        for path in cycle_ids
    ]

    return {
        "is_tree": is_tree,
        "reachable_count": len(nodes),
        "cycle_paths": cycle_paths,
        **parent_report,
    }
~~~

Kết quả không chỉ là True/False. Một báo cáo có cấu trúc giúp chương trình gọi quyết định **từ chối dữ liệu, ghi log, sửa quan hệ hoặc chuyển sang thuật toán đồ thị**.

Ví dụ:

~~~python
valid = TreeNode(
    "A",
    TreeNode("B", TreeNode("D"), TreeNode("E")),
    TreeNode("C"),
)
report = inspect_binary_structure(valid)
assert report["is_tree"]
assert report["cycle_paths"] == []
assert report["multiple_parents"] == []
~~~

**Giả định:** đây là kiểm tra cây nhị phân theo các liên kết left/right, xét mọi nút reachable từ root. Nếu lớp nút dùng các trường con khác hoặc cây nhiều nhánh, thay phần lấy con trong collect_binary_graph bằng bộ cung cấp danh sách con tương ứng; các nguyên tắc DFS màu và indegree vẫn giữ nguyên.

## 11. Ví dụ 1: chu trình quay về tổ tiên

Ta tạo hai nút rồi nối một cạnh ngược:

~~~python
a = TreeNode("A")
b = TreeNode("B")
a.left = b
b.right = a

report = inspect_binary_structure(a)

assert not report["is_tree"]
assert len(report["cycle_paths"]) >= 1
cycle_values = [
    node.value for node in report["cycle_paths"][0]
]
assert cycle_values == ["A", "B", "A"]
assert report["root_has_parent"]
~~~

Đường chu trình là **A → B → A**. Root A có một liên kết đi vào từ B. Trong đồ thị hữu hạn reachable từ A, một cạnh đi vào root chứng minh tồn tại một đường từ root quay lại root, tức có chu trình.

Nếu gọi một hàm preorder thông thường mà không có visited, hàm sẽ tiếp tục thêm A rồi B vào stack mãi. Bộ kiểm tra phải chạy **trước** khi dùng các thuật toán chỉ dành cho cây, hoặc thuật toán duyệt phải có cơ chế xử lý chu trình phù hợp.

## 12. Ví dụ 2: DAG có hai cha nhưng không có chu trình

~~~python
shared = TreeNode("D")
b = TreeNode("B", left=shared)
c = TreeNode("C", left=shared)
root = TreeNode("A", left=b, right=c)

report = inspect_binary_structure(root)

assert not report["is_tree"]
assert report["cycle_paths"] == []
assert len(report["multiple_parents"]) == 1
assert report["multiple_parents"][0]["node"] is shared
assert len(report["multiple_parents"][0]["parents"]) == 2
~~~

Không có cạnh quay về tổ tiên nên DFS màu không tìm thấy chu trình. Nhưng D có hai cha phân biệt B và C. Cấu trúc là **DAG chia sẻ nút**, không phải cây.

Nếu duyệt preorder đơn giản mà không có visited, D có thể xuất hiện hai lần trong kết quả: một lần qua B và một lần qua C. Điều đó có thể đúng nếu ứng dụng muốn liệt kê **mọi đường đi tới nút**, nhưng sai nếu yêu cầu là **thăm mỗi đối tượng đúng một lần**.

## 13. Ví dụ 3: một cha trỏ cùng nút ở cả hai nhánh

~~~python
child = TreeNode("X")
root = TreeNode("A", left=child, right=child)

report = inspect_binary_structure(root)

assert not report["is_tree"]
assert report["cycle_paths"] == []
assert report["multiple_parents"] == []
assert len(report["duplicate_child_links"]) == 1
assert report["duplicate_child_links"][0]["link_count"] == 2
~~~

Đây không phải chu trình và cũng không có hai **đối tượng cha** khác nhau. Tuy nhiên, A đã dùng cùng một nút X cho cả hai slot left và right. Trong một cây nhị phân chuẩn, mỗi vị trí con biểu diễn một cây con; hai vị trí cùng trỏ một đối tượng là **chia sẻ nút** và phá cấu trúc cây.

Ví dụ này cho thấy báo cáo chỉ có hai cờ has_cycle và has_multiple_parents vẫn có thể bỏ sót một loại lỗi. Cần kiểm tra **số liên kết đi vào**, không chỉ số cha phân biệt.

## 14. Vì sao chỉ dùng visited không đủ để xác nhận đây là cây?

Một DFS có visited có thể bảo đảm chương trình **không xử lý cùng một đối tượng lặp lại**:

~~~python
def preorder_unique(root):
    if root is None:
        return []

    result = []
    visited = set()
    stack = [root]

    while stack:
        node = stack.pop()
        node_id = id(node)
        if node_id in visited:
            continue

        visited.add(node_id)
        result.append(node.value)

        if node.right is not None:
            stack.append(node.right)
        if node.left is not None:
            stack.append(node.left)

    return result
~~~

Với chu trình, visited giúp thuật toán kết thúc. Với DAG có chia sẻ nút, visited giúp không xử lý D hai lần. Nhưng **visited không nói vì sao nút xuất hiện lần thứ hai**:

- Lần thứ hai có thể đến từ **một chu trình**.
- Có thể đến từ **cha thứ hai**.
- Có thể đến từ **cùng cha tham chiếu cả hai slot**.

Nếu mục tiêu chỉ là duyệt tất cả **đỉnh reachable một lần**, visited là đủ. Nếu mục tiêu là **xác minh cấu trúc cây**, cần thêm DFS màu và kiểm tra indegree.

**Không được tự động dùng visited để sửa dữ liệu.** Bỏ qua lần gặp thứ hai chỉ che hiện tượng chia sẻ/chu trình; nó không quyết định ứng dụng có nên giữ hay tách nút.

## 15. Bất biến của bộ kiểm tra

Một bộ kiểm tra đáng tin cậy cần duy trì các điều kiện:

### Khi thu thập đồ thị

1. nodes[id] giữ đúng đối tượng nút tương ứng với ID.
2. children[id] chứa đúng các cạnh con khác None, kể cả cạnh trùng slot.
3. incoming[child_id] có một mục cho **mỗi cạnh** đi vào child, không chỉ một mục cho mỗi cha phân biệt.
4. Mọi đỉnh trong nodes đều reachable từ root.

### Khi DFS màu

1. WHITE là chưa bắt đầu DFS.
2. GRAY đúng với các nút còn trong stack hiện hành.
3. BLACK là đã xét hết các cạnh đi ra.
4. Một cạnh tới GRAY là cạnh quay về đường hiện hành, nên tạo chu trình.
5. Cạnh tới BLACK không được tự động xem là chu trình.

### Khi xác nhận cây

Với root r và tập nút reachable V:

\[
\operatorname{indegree}(r)=0
\]

\[
\forall v\in V,\ v\ne r:\quad
\operatorname{indegree}(v)=1.
\]

Đồng thời, đồ thị không có chu trình và không có cạnh lặp làm hai slot con cùng trỏ một nút. Trong mô hình reachable từ một root, nếu các điều kiện này đúng thì mỗi nút khác root có đúng một cha và có đúng một đường từ root tới nó.

**Không cần kiểm tra mọi đối tượng trong bộ nhớ:** chỉ những nút thuộc đồ thị được cung cấp/reachable từ root mới là phạm vi của phép xác minh này.

## 16. Khi nút có thuộc tính parent

Nhiều cấu trúc cây lưu cả hai hướng:

~~~python
class ParentNode:
    def __init__(self, value):
        self.value = value
        self.parent = None
        self.left = None
        self.right = None
~~~

Khi nối A làm cha của B:

~~~python
a = ParentNode("A")
b = ParentNode("B")
a.left = b
b.parent = a
~~~

Nếu đưa **cả left/right và parent** vào cùng đồ thị để tìm chu trình, ta sẽ thấy:

~~~text
A.left -> B
B.parent -> A
~~~

Đây là chu trình hai chiều do thiết kế, **không phải chu trình trong quan hệ cha–con**. Vì thế phải định nghĩa loại cạnh nào thuộc cấu trúc đang kiểm tra:

- Để kiểm tra cây theo hướng từ gốc xuống, chỉ duyệt **left/right/children**.
- Để kiểm tra tính nhất quán của con trỏ cha, kiểm tra riêng **child.parent is parent**.
- Không tính liên kết parent ngược như một cạnh con.

### Kiểm tra parent pointer có nhất quán không?

~~~python
def parent_pointer_mismatches(root):
    if root is None:
        return []

    mismatches = []
    seen = set()
    stack = [root]

    if root.parent is not None:
        mismatches.append({
            "node": root,
            "expected_parent": None,
            "actual_parent": root.parent,
        })

    while stack:
        node = stack.pop()
        node_id = id(node)
        if node_id in seen:
            continue
        seen.add(node_id)

        for child in (node.left, node.right):
            if child is None:
                continue
            if child.parent is not node:
                mismatches.append({
                    "node": child,
                    "expected_parent": node,
                    "actual_parent": child.parent,
                })
            stack.append(child)

    return mismatches
~~~

Nếu một nút có hai cha nhưng chỉ có một trường parent, ít nhất một cạnh cha–con sẽ không khớp với parent pointer được lưu. Kiểm tra này bổ sung cho **indegree**, không thay thế nó: một số lỗi nhiều cha có thể bị phát hiện qua cả hai báo cáo.

## 17. Khi nào nên phát hiện, từ chối hay chấp nhận cấu trúc chia sẻ?

Không phải mọi cấu trúc không còn là cây đều là dữ liệu hỏng. Cách xử lý phụ thuộc vào **ngữ nghĩa ứng dụng**:

| Trường hợp | Diễn giải | Hướng xử lý |
| --- | --- | --- |
| Cây có gốc đúng quy tắc | Mỗi nút một đường từ gốc, không chu trình | Dùng thuật toán cây thông thường |
| DAG chia sẻ nút có chủ đích | Nhiều cha cùng tham chiếu một nút bất biến/tái sử dụng | Dùng thuật toán DAG, topo hoặc memoization |
| Chu trình không được phép | Liên kết tạo vòng ngoài ý muốn | Từ chối, báo lỗi và truy vết cạnh gây chu trình |
| Cây bị nhiều cha do thao tác gắn nhầm | Chia sẻ ngoài ý muốn | Xác định cha sở hữu đúng; tách/copy hoặc gỡ liên kết sai |
| Cấu trúc có cả chu trình và chia sẻ | Đồ thị tổng quát hơn | Không chạy thuật toán cây trước khi có chính sách xử lý |

Nếu ứng dụng muốn biến DAG thành cây, có ít nhất hai lựa chọn khác nhau:

1. **Nhân bản nút dùng chung:** mỗi đường cha nhận một bản sao độc lập của nút và có thể cả cây con bên dưới. Cần quy tắc sao chép payload, ID và tham chiếu ngoài.
2. **Chọn một cha sở hữu:** giữ nút ở một nhánh, gỡ các liên kết từ những cha khác. Cần biết liên kết nào đúng theo nghiệp vụ.

Nếu có chu trình, cần xác định **cạnh nào là sai** trước khi cắt. Thuật toán phát hiện có thể chỉ ra một đường chu trình, nhưng không thể tự suy ra cạnh nào cần xóa nếu không có quy tắc nghiệp vụ.

## 18. Biến đổi cây an toàn: kiểm tra trước và sau

Một phép biến đổi như **gắn cây con**, **cắt nhánh**, **đổi con trái/phải** có thể vô tình tạo chu trình hoặc nhiều cha.

### Ví dụ: gắn một cây con vào một vị trí mới

Giả sử muốn gắn subtree làm con trái của parent. Trước khi thay đổi, cần xác định:

- subtree có đang được một cha khác sở hữu không?
- subtree có phải chính parent hoặc tổ tiên của parent không?
- Gắn nó vào đây có tạo đường đi từ subtree quay về parent không?
- Nếu node có parent pointer, cần cập nhật cả hai hướng như thế nào?

Một điều kiện cần để gắn cây con mà không tạo chu trình là **parent không nằm trong cây con gốc subtree**. Có thể kiểm tra bằng cách duyệt từ subtree và xem có gặp parent hay không. Đồng thời, nếu muốn duy trì cây không chia sẻ, subtree phải không có cha sở hữu khác hoặc phải được tách/copy theo hợp đồng.

### Mẫu kiểm tra trước khi gắn

~~~python
def reachable_by_children(start, target):
    if start is None:
        return False

    seen = set()
    stack = [start]
    while stack:
        node = stack.pop()
        if node is target:
            return True
        node_id = id(node)
        if node_id in seen:
            continue
        seen.add(node_id)

        if node.right is not None:
            stack.append(node.right)
        if node.left is not None:
            stack.append(node.left)
    return False


def can_attach_as_left_child(parent, subtree):
    if subtree is None:
        return True
    if subtree is parent:
        return False
    # Nếu parent nằm dưới subtree, gắn sẽ tạo chu trình.
    if reachable_by_children(subtree, parent):
        return False
    return True
~~~

Đây chỉ là **kiểm tra chu trình cơ bản** cho phép gắn một liên kết con. Để bảo đảm không có nhiều cha, còn cần biết subtree đang được cha nào tham chiếu và chính sách có cho phép chuyển quyền sở hữu hay không. Nếu subtree hiện nằm dưới một nhánh khác, gắn thêm nó mà không gỡ liên kết cũ sẽ tạo chia sẻ.

**Tránh kiểm tra rồi cập nhật rời rạc trong môi trường đồng thời:** giữa lúc xác minh và lúc gắn, cấu trúc có thể bị luồng khác thay đổi. Cần khóa hoặc giao dịch bao trùm cả **check + update**.

### Xác minh sau biến đổi

Sau một chuỗi cập nhật, chạy lại:

- Kiểm tra chu trình.
- Kiểm tra root không có cha.
- Kiểm tra mọi nút khác có đúng một cạnh đi vào.
- Kiểm tra parent pointer nếu có.
- Kiểm tra số nút reachable và các ràng buộc nghiệp vụ.

Nếu cấu trúc được cập nhật rất thường xuyên, chạy bộ xác minh toàn bộ O(V+E) sau **mọi** thay đổi có thể quá tốn. Khi đó cần thiết kế các điều kiện cục bộ đã được chứng minh, kiểm tra định kỳ hoặc dùng một cấu trúc dữ liệu duy trì quan hệ cha–con chặt chẽ.

## 19. Độ phức tạp, kiểm thử và lỗi thường gặp

Đặt **V** là số nút reachable và **E** là số liên kết con. Với cây nhị phân, E tối đa 2V; với cây nhiều nhánh, E có thể lớn hơn theo số con.

| Công việc | Thời gian | Bộ nhớ phụ |
| --- | --- | --- |
| Thu thập nút và cạnh | O(V + E) | O(V + E) để lưu đồ thị/quan hệ vào |
| DFS màu không đệ quy | O(V + E) | O(V) màu và tối đa O(V) stack |
| Đếm indegree/parent set | O(V + E) | O(V + E) trong trường hợp lưu mọi cha |
| Kiểm tra parent pointer | O(V + E) | O(V) visited/stack |
| Kiểm tra cây hoàn chỉnh | O(V + E) | O(V + E) nếu giữ báo cáo chi tiết |

Với cây nhị phân, mỗi nút có tối đa hai cạnh đi ra nên **E = O(V)**, toàn bộ kiểm tra là **O(V)** thời gian và **O(V)** bộ nhớ. Không thể chỉ dùng O(h) stack nếu cần thêm **màu, indegree và báo cáo tất cả cha**; các metadata này cần lưu theo số nút/cạnh.

### Các ca kiểm thử cần có

1. **Cây rỗng:** được chấp nhận theo hợp đồng root None.
2. **Một nút:** không cycle, indegree root bằng 0.
3. **Cây nhiều tầng hợp lệ:** mọi nút không gốc có indegree 1.
4. **Self-loop:** root.left = root, phải báo chu trình.
5. **Cycle hai nút:** A → B → A.
6. **Cycle dài:** A → B → C → D → B.
7. **DAG có hai cha:** cùng một nút được B và C tham chiếu, không cycle nhưng multiple parents.
8. **Cùng cha, hai slot:** A.left is A.right, duplicate child link.
9. **Nút gốc bị tham chiếu lại:** root có incoming edge và cycle.
10. **Giá trị nút trùng nhau:** không được nhầm equality của value với identity của nút.
11. **Độ sâu lớn:** phát hiện không đệ quy phải hoàn tất mà không phụ thuộc call stack.
12. **Parent pointer:** liên kết con và thuộc tính parent không nhất quán phải được báo riêng.

### Bảng lỗi thường gặp

| Lỗi | Vì sao không đủ? | Cách làm đúng |
| --- | --- | --- |
| Duyệt DFS thông thường và cho rằng cấu trúc là cây | Có thể lặp vô hạn khi có cycle | Xác minh hoặc dùng visited đúng mục tiêu |
| Chỉ dùng visited | Không phân biệt cycle với shared child | DFS màu + indegree |
| Xem mọi cạnh tới nút đã thăm là cycle | Cạnh tới BLACK trong DAG không tạo cycle | Chỉ cạnh tới GRAY là back edge trong DFS có hướng |
| Chỉ đếm số cha phân biệt | Bỏ sót cùng cha trỏ vào cả hai slot | Đếm cả số cạnh và số cha phân biệt |
| Dùng node.value làm định danh | Hai nút khác nhau có thể cùng giá trị | Dùng object identity hoặc ID ổn định |
| Đưa cả parent backlink vào DFS con | Cạnh cha–con tự tạo chu trình hai chiều giả | Chỉ xét cạnh cha → con khi kiểm tra cây |
| Chỉ kiểm tra root có parent hay không | Cycle có thể nằm trong một nhánh không quay về root | DFS màu trên toàn bộ phần reachable |
| Sửa liên kết ngay khi phát hiện vấn đề | Có thể cắt nhầm cạnh nghiệp vụ đúng | Báo cáo đường/cạnh rồi áp dụng chính sách sửa rõ ràng |
| Cho rằng DAG nhiều cha là dữ liệu hỏng | Có ứng dụng cố ý chia sẻ nút | Phân biệt vi phạm cây với lỗi nghiệp vụ |
| Kiểm tra rồi cập nhật không nguyên tử | Luồng khác có thể tạo cycle giữa hai bước | Đồng bộ toàn bộ check + update |

### Kiểm thử thuộc tính

Ngoài so dãy kết quả, các thuộc tính sau giúp phát hiện lỗi:

1. **Đúng số nút:** mỗi kiểu duyệt toàn cây trả đúng n mục (nếu tree hợp lệ).
2. **Bảo toàn giá trị:** các kiểu duyệt có cùng multiset giá trị dù thứ tự khác nhau.
3. **Đúng thứ tự tại lá:** với cây chỉ một nút, ba kết quả bằng nhau.
4. **Đảo gương hai lần:** mirror(mirror(tree)) khôi phục cấu trúc liên kết ban đầu.
5. **Kết quả tính bottom-up:** subtree_sizes(root) đúng n, mỗi lá có size = 1.
6. **Lặp và đệ quy tương đương:** với cây nhỏ đã xác thực, đối chiếu hai phương pháp độc lập.
7. **Thử độ sâu lớn:** dùng chuỗi trái hoặc phải dài hơn giới hạn đệ quy thông thường để kiểm tra thuật toán lặp không phụ thuộc call stack.

## 20. Quy trình xác minh và câu hỏi tự kiểm tra

Khi nhận một cấu trúc được cho là cây nhưng có dấu hiệu bất thường:

1. **Xác định loại cạnh:** chỉ xét các liên kết từ cha tới con; tách riêng parent pointer và metadata.
2. **Chốt phạm vi:** kiểm tra mọi nút reachable từ root hay một danh sách đỉnh đầu vào của đồ thị tổng quát?
3. **Thu thập nút/cạnh:** dùng stack, ghi nhận mỗi cạnh và mọi liên kết đi vào.
4. **Tìm chu trình:** DFS màu WHITE/GRAY/BLACK với khung trạng thái tường minh; cạnh tới GRAY là bằng chứng cycle.
5. **Tìm nhiều cha:** đếm indegree và tập cha phân biệt; báo riêng liên kết lặp từ cùng một cha.
6. **Kiểm tra điều kiện cây:** root indegree 0, mọi nút khác indegree 1, không cycle và không chia sẻ slot.
7. **Chọn cách xử lý:** từ chối, sửa liên kết, nhân bản nút hoặc chấp nhận DAG/đồ thị theo nghiệp vụ.
8. **Kiểm tra lại sau biến đổi:** chạy bộ xác minh trên cấu trúc mới và đối chiếu các bất biến liên quan.

### Câu hỏi tự kiểm tra

1. Một cây có gốc cần những điều kiện nào về root, indegree, khả năng reachable và chu trình?
2. Vì sao DAG có hai cha có thể không có chu trình nhưng vẫn không phải cây?
3. Trong DFS màu, cạnh tới WHITE, GRAY và BLACK có ý nghĩa gì?
4. Vì sao cạnh tới GRAY chứng minh có chu trình trong đồ thị có hướng?
5. Một nút được cùng cha gán vào cả left và right có bao nhiêu cha phân biệt, bao nhiêu cạnh đi vào? Cấu trúc có còn là cây không?
6. Vì sao phải đếm incoming edge thay vì chỉ lưu một parent pointer duy nhất?
7. Tại sao dùng id(node) có thể an toàn hơn dùng node.value để phát hiện nút đã gặp?
8. Vì sao không đưa thuộc tính parent vào danh sách cạnh khi tìm cycle theo liên kết con?
9. Visited toàn cục giúp DFS kết thúc trên DAG, nhưng có thể làm mất loại thông tin nào nếu ứng dụng muốn liệt kê mọi đường đi?
10. Nếu gắn một subtree làm con của một nút nằm bên trong chính subtree ấy, điều gì xảy ra?
11. Vì sao cần đồng bộ cả bước kiểm tra và bước cập nhật khi nhiều luồng cùng biến đổi cây?
12. Độ phức tạp của bộ kiểm tra toàn bộ cấu trúc theo V nút và E cạnh là bao nhiêu?

**Ghi nhớ:** một cây có gốc phải có **root không có cha**, mỗi nút khác có **đúng một cạnh cha–con đi vào**, mọi nút reachable từ root và **không có chu trình**. DFS màu dùng **WHITE/GRAY/BLACK** phát hiện chu trình qua cạnh tới GRAY; thống kê **indegree và cha phân biệt** phát hiện chia sẻ nút, nhiều cha và liên kết lặp. **Visited chỉ giúp tránh xử lý một nút nhiều lần, không chứng minh cấu trúc là cây.** Hãy xác minh đúng loại cạnh, phân biệt DAG có chủ đích với dữ liệu hỏng, và chỉ biến đổi sau khi đã có quy tắc rõ ràng để bảo toàn cấu trúc.
