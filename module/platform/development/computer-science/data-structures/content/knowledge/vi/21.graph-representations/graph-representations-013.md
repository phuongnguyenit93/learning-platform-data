# Ảnh hưởng của biểu diễn đến BFS, DFS và duyệt láng giềng

**BFS** (*Breadth-First Search*) và **DFS** (*Depth-First Search*) là hai thuật toán duyệt đồ thị quen thuộc. Cả hai đều cần lặp qua các đỉnh kề của đỉnh hiện tại, nhưng chi phí của bước này phụ thuộc trực tiếp vào **cách đồ thị được lưu**. Với danh sách kề, ta chỉ đi qua những cạnh thực sự tồn tại; với ma trận kề, ta phải quét cả hàng gồm V ô; với danh sách cạnh, nếu không có chỉ mục phụ, ta có thể phải quét toàn bộ E cạnh mỗi lần cần tìm láng giềng.

Bài thuộc chương **Biểu diễn đồ thị** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Ta sẽ dùng cùng một đồ thị để so sánh danh sách kề, ma trận kề, danh sách cạnh và CSR; phân tích chi phí duyệt láng giềng, BFS, DFS theo V, E và phần đồ thị thực sự được thăm; cài đặt các phiên bản Python; rồi xem cách thứ tự lưu hàng xóm, hướng cạnh, cạnh trùng và mật độ đồ thị ảnh hưởng đến kết quả và hiệu năng. Trọng tâm là hiểu rằng **BFS/DFS không đổi mục tiêu, nhưng số ô hoặc cạnh phải kiểm tra có thể thay đổi rất nhiều theo biểu diễn**.

## 1. Đồ thị và các ký hiệu dùng trong phân tích

Một đồ thị được mô tả bởi:

\[
G=(V,E)
\]

- V: số đỉnh (*vertices*).
- E: số cạnh (*edges*).
- deg(u): số láng giềng của u trong đồ thị vô hướng; với đồ thị có hướng cần phân biệt bậc vào và bậc ra.
- V_r: số đỉnh được thăm từ đỉnh bắt đầu r.
- E_r: số cạnh được xét trong phần đồ thị mà phép duyệt chạm tới.

Khi nói BFS/DFS có thời gian O(V + E), ta thường xét việc duyệt toàn bộ đồ thị hoặc một thành phần liên thông, với biểu diễn cho phép liệt kê láng giềng theo số cạnh. Nếu chỉ bắt đầu từ một đỉnh, ta có thể dùng V_r và E_r để mô tả phần thực sự được thăm.

Ví dụ:

~~~text
0 ----- 1 ----- 3
|       |
|       |
2 ----- 4       5

V = {0, 1, 2, 3, 4, 5}
E = {(0,1), (0,2), (1,3), (1,4), (2,4)}
~~~

Đỉnh 5 cô lập. Nếu BFS bắt đầu tại 0, thuật toán chỉ thăm các đỉnh 0, 1, 2, 3, 4; đỉnh 5 không thể đến được từ 0.

## 2. Bước chung của BFS và DFS: duyệt láng giềng

Trong cả BFS lẫn DFS, sau khi lấy một đỉnh u ra khỏi queue hoặc stack, thuật toán cần tìm các đỉnh v có cạnh đi từ u tới v (hoặc cạnh u—v trong đồ thị vô hướng).

~~~text
             xử lý đỉnh u
                   |
                   v
          tìm các láng giềng của u
                   |
          +--------+--------+
          |                 |
      v đã thăm?         v chưa thăm
          |                 |
        bỏ qua          đánh dấu / thêm
                            |
                     queue hoặc stack
~~~

Vì vậy, câu hỏi quan trọng của một biểu diễn đồ thị là:

**Khi đã biết u, cần bao nhiêu công việc để lấy ra tất cả láng giềng của u?**

- Danh sách kề: O(deg(u)).
- Ma trận kề: O(V), vì phải quét toàn bộ hàng u.
- Danh sách cạnh thuần: O(E), vì phải kiểm tra mọi cạnh để tìm cạnh chạm u.
- CSR: O(deg(u)), vì các láng giềng của u nằm liên tiếp trong một vùng mảng.

Chính chi phí này quyết định tổng chi phí BFS/DFS.

## 3. Danh sách kề: chỉ lưu các cạnh đang tồn tại

**Danh sách kề** (*adjacency list*) lưu một danh sách láng giềng cho mỗi đỉnh:

~~~text
0: [1, 2]
1: [0, 3, 4]
2: [0, 4]
3: [1]
4: [1, 2]
5: []
~~~

Đồ thị vô hướng lưu mỗi cạnh ở hai danh sách: cạnh 0—1 xuất hiện trong danh sách của 0 và của 1. Đồ thị có hướng chỉ lưu đích trong danh sách của nguồn: cạnh u → v được ghi ở `adj[u]`.

Danh sách kề lưu tổng cộng O(V + E) phần tử (đồ thị vô hướng lưu khoảng 2E mục láng giềng). Khi duyệt láng giềng của u, ta lặp trực tiếp qua danh sách `adj[u]`, nên chi phí O(deg(u)).

Đây là biểu diễn phổ biến cho đồ thị thưa và cho các thuật toán thường xuyên duyệt cạnh.

## 4. Ma trận kề: quét toàn bộ hàng

**Ma trận kề** có V hàng và V cột. Ô A[u][v] cho biết có cạnh u → v hay không:

~~~text
       0  1  2  3  4  5
0      0  1  1  0  0  0
1      1  0  0  1  1  0
2      1  0  0  0  1  0
3      0  1  0  0  0  0
4      0  1  1  0  0  0
5      0  0  0  0  0  0
~~~

Khi xử lý đỉnh u, ta phải kiểm tra:

~~~python
for v in range(V):
    if matrix[u][v]:
        # v là láng giềng của u
        ...
~~~

Ngay cả khi u chỉ có một láng giềng, vòng lặp vẫn xét V ô. Vì vậy:

\[
T_{\text{neighbors}}(u)=O(V).
\]

Đổi lại, kiểm tra một cạnh cụ thể `matrix[u][v]` chỉ cần truy cập một ô, tức O(1). Ma trận phù hợp khi đồ thị dày hoặc chương trình thường xuyên kiểm tra sự tồn tại của một cạnh cụ thể.

## 5. Danh sách cạnh: gọn nhưng tìm láng giềng phải quét

**Danh sách cạnh** (*edge list*) chỉ lưu các cặp đầu mút:

~~~text
[(0, 1), (0, 2), (1, 3), (1, 4), (2, 4)]
~~~

Ưu điểm là biểu diễn đơn giản và cần O(E) bộ nhớ cho các cạnh (cộng O(V) nếu còn lưu tập đỉnh). Danh sách cạnh hữu ích khi thuật toán xử lý từng cạnh, ví dụ Kruskal.

Nhưng nếu cần tìm tất cả láng giềng của u, ta phải quét danh sách:

~~~python
def neighbors_from_edge_list(edges, u, directed=False):
    result = []
    for a, b in edges:
        if a == u:
            result.append(b)
        elif not directed and b == u:
            result.append(a)
    return result
~~~

Mỗi lần gọi phải kiểm tra tối đa E cạnh, nên chi phí O(E). Nếu BFS/DFS gọi hàm này cho mỗi đỉnh được thăm, tổng chi phí có thể lên tới O(V_r · E), và trong trường hợp duyệt toàn đồ thị là O(VE).

Danh sách cạnh vẫn có thể là đầu vào tốt. Ta thường chuyển nó thành danh sách kề một lần trong O(V + E), rồi chạy BFS/DFS trên cấu trúc mới.

## 6. CSR: danh sách kề nén trong các mảng liên tục

**Compressed Sparse Row (CSR)** là cách lưu danh sách kề bằng hai mảng chính:

- `offset`: có V + 1 phần tử; láng giềng của u nằm trong đoạn `neighbors[offset[u]:offset[u+1]]`.
- `neighbors`: chứa nối tiếp các chỉ số đỉnh kề.

Ví dụ:

~~~text
adjacency list:
0: [1, 2]
1: [0, 3, 4]
2: [0, 4]
3: [1]
4: [1, 2]
5: []

offset    = [0, 2, 5, 7, 8, 10, 10]
neighbors = [1, 2, 0, 3, 4, 0, 4, 1, 1, 2]

Láng giềng của đỉnh 1:
neighbors[offset[1]:offset[2]]
= neighbors[2:5]
= [0, 3, 4]
~~~

CSR vẫn duyệt láng giềng trong O(deg(u)) và BFS/DFS trong O(V + E). Khác biệt thực tế là dữ liệu nằm trong các mảng liên tục, giảm số object và pointer riêng lẻ, thường cải thiện cache locality và tiết kiệm bộ nhớ.

CSR phù hợp với đồ thị lớn, thưa và ít thay đổi. Chèn/xóa cạnh động khó hơn danh sách kề thông thường vì có thể phải dịch hoặc xây lại các vùng mảng.

## 7. So sánh chi phí duyệt láng giềng

Với một đỉnh u:

| Biểu diễn | Cách tìm láng giềng | Thời gian |
| --- | --- | --- |
| Danh sách kề | Duyệt các phần tử trong `adj[u]` | O(deg(u)) |
| Ma trận kề | Quét mọi cột trong hàng u | O(V) |
| Danh sách cạnh | Quét mọi cạnh, lọc cạnh chạm u | O(E) |
| CSR | Duyệt đoạn mảng từ `offset[u]` tới `offset[u+1]` | O(deg(u)) |

Điểm khác biệt không nằm ở việc thuật toán BFS/DFS có biết hàng xóm là gì hay không; nó nằm ở **số mục phải kiểm tra để tìm ra những hàng xóm đó**.

## 8. BFS hoạt động như thế nào?

BFS duyệt theo từng lớp khoảng cách từ đỉnh bắt đầu. Nó dùng **queue FIFO**:

1. Đưa đỉnh bắt đầu vào queue và đánh dấu đã thăm.
2. Lấy đỉnh đầu queue ra xử lý.
3. Duyệt mọi láng giềng chưa thăm.
4. Đánh dấu láng giềng ngay khi đưa vào queue.
5. Lặp cho đến khi queue rỗng.

~~~text
Bắt đầu tại 0:

        0
       / \
      1   2
     / \   \
    3   4   ...

Các lớp BFS:
Lớp 0: [0]
Lớp 1: [1, 2]
Lớp 2: [3, 4]
~~~

Đánh dấu ngay lúc enqueue ngăn một đỉnh được thêm vào queue nhiều lần từ các cha khác nhau. Với đồ thị vô hướng, điều này cũng ngăn đi ngược qua cạnh vừa đi.

## 9. BFS bằng danh sách kề

~~~python
from collections import deque


def bfs_adjacency_list(adj, start):
    visited = {start}
    order = []
    queue = deque([start])

    while queue:
        u = queue.popleft()
        order.append(u)

        for v in adj[u]:
            if v not in visited:
                visited.add(v)       # Đánh dấu lúc enqueue.
                queue.append(v)

    return order


adj = [
    [1, 2],       # 0
    [0, 3, 4],    # 1
    [0, 4],       # 2
    [1],          # 3
    [1, 2],       # 4
    [],           # 5
]

assert bfs_adjacency_list(adj, 0) == [0, 1, 2, 3, 4]
~~~

Với visited là set, mỗi đỉnh được thêm vào queue tối đa một lần. Mỗi danh sách láng giềng của một đỉnh được thăm được quét đúng một lần. Vì vậy thời gian trên phần reachable là O(V_r + E_r), với giả định tra cứu set có chi phí kỳ vọng O(1).

Nếu dùng mảng `visited = [False] * V`, việc khởi tạo mảng tốn O(V), nên tổng thời gian cho một nguồn là O(V + E_r). Khi duyệt toàn bộ đồ thị bằng BFS forest, ta chạy BFS từ từng đỉnh chưa thăm và tổng chi phí là O(V + E).

## 10. BFS bằng ma trận kề

Thuật toán BFS không đổi queue hay quy tắc visited; chỉ thay cách lấy láng giềng:

~~~python
from collections import deque


def bfs_adjacency_matrix(matrix, start):
    n = len(matrix)
    visited = [False] * n
    visited[start] = True
    order = []
    queue = deque([start])

    while queue:
        u = queue.popleft()
        order.append(u)

        for v in range(n):
            if matrix[u][v] and not visited[v]:
                visited[v] = True
                queue.append(v)

    return order


matrix = [
    [0, 1, 1, 0, 0, 0],
    [1, 0, 0, 1, 1, 0],
    [1, 0, 0, 0, 1, 0],
    [0, 1, 0, 0, 0, 0],
    [0, 1, 1, 0, 0, 0],
    [0, 0, 0, 0, 0, 0],
]

assert bfs_adjacency_matrix(matrix, 0) == [0, 1, 2, 3, 4]
~~~

Với mỗi đỉnh được lấy ra, vòng lặp quét n = V cột. Nếu BFS thăm V_r đỉnh, thời gian là O(V · V_r), cộng O(V) khởi tạo visited. Trong trường hợp xấu nhất V_r = V, ta có O(V²).

Ngay cả đỉnh cô lập cũng khiến thuật toán quét cả hàng V ô trước khi biết nó không có láng giềng.

## 11. DFS hoạt động như thế nào?

DFS đi sâu theo một nhánh trước khi quay lui. Nó có thể được cài đặt bằng đệ quy (call stack) hoặc stack tường minh.

~~~text
Một cách đi DFS từ 0:

0 -> 1 -> 3
     |
     +-> 4 -> 2

Khi một nhánh hết đường, quay lui để thử nhánh còn lại.
~~~

DFS và BFS có thể thăm cùng tập đỉnh reachable nhưng thứ tự thăm khác nhau. DFS hữu ích cho:

- Tìm thành phần liên thông.
- Kiểm tra chu trình.
- Tìm thứ tự topo trên DAG.
- Phân tích thời điểm vào/ra và cấu trúc cạnh trong đồ thị.
- Tìm đường đi bất kỳ.

Thứ tự cụ thể phụ thuộc thứ tự láng giềng mà biểu diễn trả về.

## 12. DFS đệ quy bằng danh sách kề

~~~python
def dfs_recursive(adj, start):
    visited = set()
    order = []

    def visit(u):
        visited.add(u)
        order.append(u)

        for v in adj[u]:
            if v not in visited:
                visit(v)

    visit(start)
    return order


assert dfs_recursive(adj, 0) == [0, 1, 3, 4, 2]
~~~

Mỗi đỉnh chỉ được gọi `visit` một lần. Mỗi danh sách láng giềng được quét một lần, nên thời gian O(V_r + E_r). Call stack có thể sâu O(V_r); với đồ thị dạng đường rất dài, giới hạn đệ quy của ngôn ngữ có thể trở thành vấn đề.

## 13. DFS lặp với stack frame

Một cách DFS lặp đơn giản là đẩy tất cả láng giềng vào stack. Tuy nhiên, nếu đánh dấu visited khi push tất cả hàng xóm, thứ tự cây DFS có thể khác phiên bản đệ quy khi có cạnh chéo. Để mô phỏng sát DFS đệ quy và chỉ giữ một bản ghi cho mỗi đỉnh đang trên đường đi, ta lưu **frame gồm đỉnh hiện tại và iterator láng giềng**:

~~~python
def dfs_iterative(adj, start):
    visited = {start}
    order = [start]
    stack = [(start, iter(adj[start]))]

    while stack:
        u, neighbors = stack[-1]

        try:
            v = next(neighbors)
        except StopIteration:
            stack.pop()
            continue

        if v in visited:
            continue

        visited.add(v)
        order.append(v)
        stack.append((v, iter(adj[v])))

    return order


assert dfs_iterative(adj, 0) == dfs_recursive(adj, 0)
~~~

Frame chỉ tiếp tục sang hàng xóm kế tiếp sau khi cây con của hàng xóm trước đã hoàn tất. Vì thế thứ tự thăm giống DFS đệ quy với cùng thứ tự danh sách kề. Stack chứa tối đa O(V_r) frame; mỗi cạnh được xét một lần theo danh sách kề.

## 14. DFS bằng ma trận kề

Với ma trận, mỗi đỉnh vẫn cần quét toàn bộ V cột. Có thể dùng frame `(u, next_column)` để mô phỏng thứ tự DFS đệ quy mà không tạo iterator riêng:

~~~python
def dfs_adjacency_matrix(matrix, start):
    n = len(matrix)
    visited = [False] * n
    visited[start] = True
    order = [start]
    stack = [(start, 0)]

    while stack:
        u, column = stack[-1]

        while column < n and (
            not matrix[u][column] or visited[column]
        ):
            column += 1

        if column == n:
            stack.pop()
            continue

        # Lưu cột kế tiếp trước khi đi sâu vào đỉnh mới.
        stack[-1] = (u, column + 1)
        visited[column] = True
        order.append(column)
        stack.append((column, 0))

    return order


assert dfs_adjacency_matrix(matrix, 0) == [0, 1, 3, 4, 2]
~~~

Mỗi frame có thể kiểm tra tối đa V cột; tối đa V_r frame được mở. Do đó thời gian là O(V · V_r), worst-case O(V²), và stack/visited dùng O(V) bộ nhớ phụ.

## 15. So sánh BFS và DFS theo biểu diễn

Với một nguồn bắt đầu, dùng V_r và E_r để mô tả phần được thăm:

| Biểu diễn | Duyệt láng giềng của u | BFS | DFS |
| --- | --- | --- | --- |
| Danh sách kề | O(deg(u)) | O(V_r + E_r) | O(V_r + E_r) |
| Ma trận kề | O(V) | O(V · V_r), worst O(V²) | O(V · V_r), worst O(V²) |
| Danh sách cạnh thuần | O(E) | O(V_r · E), worst O(VE) | O(V_r · E), worst O(VE) |
| CSR | O(deg(u)) | O(V_r + E_r) | O(V_r + E_r) |

Các công thức giả định:

- Danh sách kề/CSR chỉ quét cạnh thực sự gắn với đỉnh đang xử lý.
- Ma trận quét toàn bộ hàng.
- Danh sách cạnh không có chỉ mục phụ nên phải lọc cả danh sách cho mỗi đỉnh.
- Dùng set/mảng visited phù hợp để tránh xử lý một đỉnh nhiều lần.

Nếu duyệt toàn bộ đồ thị bằng một rừng BFS/DFS, danh sách kề và CSR có chi phí O(V + E), ma trận O(V²), còn danh sách cạnh thuần có thể O(VE).

## 16. Cùng một thuật toán, kết quả thăm có thể khác thứ tự

BFS/DFS xác định tập đỉnh reachable và các quan hệ khám phá, nhưng thứ tự giữa những láng giềng cùng mức hoặc giữa các nhánh DFS phụ thuộc thứ tự lưu:

- Danh sách kề: thứ tự phần tử trong `adj[u]`.
- Ma trận kề: thứ tự quét cột, thường từ 0 tới V − 1.
- Danh sách cạnh: thứ tự cạnh xuất hiện trong tệp/danh sách.
- CSR: thứ tự trong đoạn mảng của đỉnh u.

Ví dụ nếu `adj[0] = [2, 1]`, BFS có thể thăm 2 trước 1. Nếu ma trận quét chỉ số tăng dần, nó sẽ xét 1 trước 2.

Khoảng cách BFS trong đồ thị không trọng số không phụ thuộc thứ tự láng giềng, nhưng thứ tự thăm và cây BFS được tạo ra có thể khác. Nếu cần kết quả xác định, hãy sắp xếp danh sách láng giềng hoặc xây dựng biểu diễn theo một thứ tự cố định; việc sắp xếp có chi phí tiền xử lý.

## 17. Đồ thị có hướng, vô hướng và cạnh song song

### Đồ thị vô hướng

Mỗi cạnh u—v thường xuất hiện hai lần trong danh sách kề: v nằm trong `adj[u]` và u nằm trong `adj[v]`. Khi BFS/DFS, visited ngăn đi qua lại vô hạn.

### Đồ thị có hướng

Danh sách `adj[u]` chỉ chứa các đỉnh v có cạnh u → v. BFS/DFS từ u đi theo các cạnh đi ra; kết quả là các đỉnh reachable theo hướng cạnh, không phải các đỉnh có thể đi tới u.

Nếu muốn duyệt theo cạnh đi vào, cần lưu thêm danh sách kề ngược hoặc dùng biểu diễn hỗ trợ truy vấn incoming neighbors.

### Cạnh song song và khuyên

Danh sách kề có thể chứa cùng một hàng xóm nhiều lần nếu đồ thị có cạnh song song. Ma trận Boolean gộp các cạnh đó thành một ô; ma trận đếm hoặc ma trận danh sách mới giữ được số lượng/ID từng cạnh.

Khuyên u → u hoặc u—u khiến u là láng giềng của chính nó. Vì u đã được đánh dấu visited, BFS/DFS bỏ qua lần gặp lại đó. Cạnh vẫn tồn tại trong dữ liệu và có thể cần được xét riêng nếu thuật toán quan tâm loại cạnh hoặc bậc.

## 18. Duyệt thành phần liên thông và đồ thị không liên thông

BFS/DFS từ một nguồn chỉ thăm thành phần reachable. Muốn duyệt mọi đỉnh, kể cả đỉnh cô lập, ta tạo một **traversal forest**:

~~~python
from collections import deque


def connected_components_by_bfs(adj):
    visited = set()
    components = []

    for start in range(len(adj)):
        if start in visited:
            continue

        component = []
        queue = deque([start])
        visited.add(start)

        while queue:
            u = queue.popleft()
            component.append(u)

            for v in adj[u]:
                if v not in visited:
                    visited.add(v)
                    queue.append(v)

        components.append(component)

    return components


assert connected_components_by_bfs(adj) == [
    [0, 1, 2, 3, 4], [5]
]
~~~

Với đồ thị vô hướng, kết quả là các thành phần liên thông. Với đồ thị có hướng, cùng đoạn mã chỉ tìm các tập reachable theo thứ tự quét bắt đầu, **không** tìm strongly connected components; SCC cần thuật toán riêng như Kosaraju hoặc Tarjan.

Với danh sách kề, toàn bộ vòng ngoài xét V đỉnh và mỗi cạnh được quét số lần hằng số, nên tổng thời gian O(V + E). Với ma trận, dù có nhiều đỉnh cô lập, mỗi hàng vẫn phải quét V cột nên tổng là O(V²).

## 19. Khi nào chọn biểu diễn nào?

| Tình huống | Biểu diễn thường phù hợp | Lý do |
| --- | --- | --- |
| Đồ thị thưa, BFS/DFS thường xuyên | Danh sách kề | Duyệt đúng các cạnh tồn tại |
| Đồ thị rất lớn, tĩnh, thưa | CSR | Mảng liên tục, tiết kiệm overhead, locality tốt |
| Đồ thị dày, cần kiểm tra cạnh liên tục | Ma trận kề | Kiểm tra cạnh O(1), quét hàng không quá lãng phí |
| Dữ liệu đầu vào là danh sách các cạnh, xử lý từng cạnh | Danh sách cạnh | Lưu/duyệt cạnh đơn giản |
| Cần BFS/DFS sau khi nhận edge list | Chuyển sang danh sách kề/CSR | Tránh quét E cạnh cho mỗi đỉnh |
| Số đỉnh thay đổi liên tục | Danh sách kề thường linh hoạt hơn | Không cần mở rộng cả ma trận V × V |
| Cần giữ nhiều cạnh song song | Danh sách kề hoặc cấu trúc đa cạnh | Ma trận Boolean làm mất thông tin cạnh trùng |

### Mật độ đồ thị

Với đồ thị vô hướng đơn không có khuyên:

\[
E_{\max}=\frac{V(V-1)}2.
\]

Độ dày thường được tính là \(\rho=E/E_{\max}\). Khi E nhỏ hơn nhiều so với V², danh sách kề/CSR tránh quét các ô trống. Khi E gần E_max, ma trận có thể là lựa chọn tốt, đặc biệt nếu cần truy vấn cạnh O(1).

Không có ngưỡng density duy nhất đúng cho mọi ứng dụng. Cần tính cả kiểu dữ liệu, cache, số lần cập nhật, số lần truy vấn cạnh và chi phí bộ nhớ thực tế.

## 20. Quy trình lựa chọn và câu hỏi tự kiểm tra

Khi một bài toán yêu cầu BFS, DFS hoặc duyệt láng giềng:

1. **Xác định V và E:** đồ thị thưa hay dày; có bao nhiêu đỉnh cô lập?
2. **Xác định hướng cạnh:** traversal theo cạnh đi ra hay cần truy vấn cạnh đi vào?
3. **Xác định thao tác thường xuyên:** liệt kê hàng xóm, kiểm tra một cạnh, thêm/xóa cạnh hay quét toàn bộ cạnh?
4. **Chọn biểu diễn:** danh sách kề/CSR cho duyệt cạnh thưa; ma trận cho đồ thị dày và truy vấn cạnh; edge list cho xử lý cạnh hoặc làm định dạng đầu vào.
5. **Chọn thuật toán:** BFS dùng queue; DFS dùng đệ quy hoặc stack/frame.
6. **Đặt visited đúng lúc:** BFS đánh dấu khi enqueue; DFS đánh dấu khi khám phá để tránh lặp.
7. **Quy định thứ tự hàng xóm:** quyết định có cần thứ tự thăm xác định hay không.
8. **Phân tích đúng chi phí:** dùng O(V_r + E_r), O(V · V_r) hoặc O(V_r · E) theo cách lấy láng giềng.
9. **Kiểm tra đồ thị biên:** rỗng, đỉnh cô lập, nhiều thành phần, khuyên, cạnh song song và hướng cạnh.

### Câu hỏi tự kiểm tra

1. Vì sao BFS/DFS luôn cần một cách liệt kê láng giềng của đỉnh hiện tại?
2. Danh sách kề duyệt láng giềng của u trong O(deg(u)) bằng cách nào?
3. Vì sao ma trận kề phải quét V ô dù u chỉ có một láng giềng?
4. Nếu dùng edge list thuần, vì sao một lần tìm láng giềng tốn O(E)?
5. CSR lưu đoạn láng giềng của u bằng `offset` như thế nào?
6. BFS với danh sách kề có thời gian O(V + E) nhờ bất biến visited nào?
7. BFS ma trận kề có worst-case O(V²) vì sao?
8. Vì sao DFS dùng frame iterator có thể giữ thứ tự giống DFS đệ quy?
9. Thứ tự láng giềng ảnh hưởng BFS/DFS ra sao và điều gì vẫn không đổi?
10. Vì sao BFS từ một đỉnh không thăm được đỉnh cô lập ở thành phần khác?
11. Làm thế nào duyệt mọi thành phần bằng BFS forest?
12. Với đồ thị có hướng, danh sách kề lưu cạnh ở danh sách của đỉnh nào?
13. Vì sao ma trận Boolean không giữ được thông tin về cạnh song song?
14. Khi nào nên chuyển edge list sang adjacency list trước khi chạy BFS/DFS?
15. Vì sao CSR phù hợp với đồ thị lớn, tĩnh và thưa?

**Ghi nhớ:** chi phí BFS/DFS phụ thuộc vào **chi phí liệt kê láng giềng**. Danh sách kề và CSR duyệt O(deg(u)) nên toàn bộ traversal tốn **O(V + E)**; ma trận kề quét O(V) ô cho mỗi đỉnh được thăm nên tốn **O(V · V_r)**, worst-case **O(V²)**; edge list thuần phải quét O(E) cho mỗi đỉnh nên có thể tốn **O(VE)**. BFS dùng queue, DFS dùng stack/đệ quy; cả hai giữ nguyên ý nghĩa dù thứ tự thăm có thể thay đổi theo thứ tự hàng xóm. Chọn biểu diễn theo mật độ đồ thị, kiểu truy vấn và cách dữ liệu thay đổi.
