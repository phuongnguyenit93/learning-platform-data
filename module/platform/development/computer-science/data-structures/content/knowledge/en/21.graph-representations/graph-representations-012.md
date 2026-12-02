# Thông tin đánh dấu, cha và khoảng cách khi duyệt đồ thị

Khi duyệt đồ thị bằng **BFS** (*Breadth-First Search*) hoặc **DFS** (*Depth-First Search*), thuật toán không chỉ cần biết đỉnh nào đã được thăm. Ta thường lưu thêm **cha** (*parent*), **khoảng cách** (*distance*), **thời điểm khám phá** (*discovery time*) và **thời điểm kết thúc** (*finish time*) để mô tả quá trình duyệt, dựng cây duyệt, khôi phục đường đi và phân tích cấu trúc đồ thị.

Các trường này trả lời những câu hỏi khác nhau:

- **visited/color**: đỉnh đã được phát hiện hay đang được xử lý ở trạng thái nào?
- **parent**: đỉnh nào đã phát hiện đỉnh này lần đầu trong cây duyệt?
- **distance**: cần ít nhất bao nhiêu cạnh để đi từ nguồn tới đỉnh này trong đồ thị không trọng số?
- **discovery/finish time**: DFS đi vào và rời khỏi một đỉnh ở thời điểm nào?

Không nên gộp các ý nghĩa này thành một trường duy nhất. Đặc biệt, **parent của BFS tạo một cây đường đi ngắn nhất theo số cạnh**, còn **parent của DFS chỉ mô tả cây duyệt**; độ sâu DFS không phải khoảng cách ngắn nhất.

Bài thuộc chương **Biểu diễn đồ thị** của học phần cấu trúc dữ liệu. Ta sẽ xây dựng các metadata, bất biến khi cập nhật chúng, cài đặt BFS/DFS bằng Python, khôi phục đường đi và phân biệt kết quả trên đồ thị liên thông, không liên thông, có hướng và có trọng số.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vai trò của visited và màu trắng/xám/đen trong duyệt đồ thị.
- Xây dựng mảng parent để biểu diễn cây BFS hoặc rừng DFS.
- Tính distance theo số cạnh bằng BFS và hiểu điều kiện để kết quả là ngắn nhất.
- Phân biệt distance của BFS với depth của DFS.
- Giải thích discovery time và finish time trong DFS.
- Khôi phục một đường đi từ nguồn tới đích bằng mảng parent.
- Mở rộng duyệt từ một nguồn thành duyệt toàn bộ đồ thị bằng rừng duyệt.
- Phân biệt cây DFS, thành phần liên thông và thành phần liên thông mạnh.
- Phân tích thời gian O(V+E) và bộ nhớ O(V) của metadata duyệt.
- Chọn thuật toán khác khi đồ thị có trọng số.

## 1. Vì sao cần metadata khi duyệt đồ thị?

Một đồ thị có thể có chu trình, nhiều đường đi tới cùng một đỉnh và nhiều thành phần không kết nối với nhau. Nếu thuật toán chỉ đi theo cạnh mà không ghi nhận trạng thái, nó có thể lặp vô hạn hoặc xử lý một đỉnh nhiều lần.

Ví dụ đồ thị vô hướng:

~~~text
    0
   / \
  1---2
   \ /
    3 --- 4

    5
~~~

Từ đỉnh 0 có nhiều đường tới 3: 0–1–3 và 0–2–3. Đỉnh 5 tách biệt khỏi phần còn lại.

Khi duyệt, ta cần biết:

- Đỉnh nào đã được phát hiện để không đưa vào hàng đợi/ngăn xếp lặp lại.
- Đỉnh nào đã được dùng để phát hiện một đỉnh khác.
- Đường đi nào thuật toán chọn để tới đích.
- Đỉnh nào không thể tới được từ nguồn.
- Với DFS, một nhánh đã được xử lý xong hay vẫn đang nằm trên ngăn xếp đệ quy.

### Các trường dữ liệu thường gặp

| Trường | Ý nghĩa | Thường dùng trong |
|---|---|---|
| visited hoặc color | Trạng thái phát hiện/xử lý | BFS, DFS |
| parent[v] | Cha của v trong cây duyệt | BFS, DFS |
| dist[v] | Số cạnh ngắn nhất từ nguồn tới v | BFS trên đồ thị không trọng số |
| tin[v] | Thời điểm DFS khám phá v | DFS |
| tout[v] | Thời điểm DFS kết thúc v | DFS |
| component[v] | Mã cây duyệt/thành phần được gán | Duyệt toàn đồ thị |

Không phải thuật toán nào cũng cần mọi trường. BFS thường cần visited, parent và distance; DFS thường cần color, parent và thời gian vào/ra.

## 2. visited: đánh dấu đỉnh đã phát hiện

Cách đơn giản nhất là mảng Boolean:

~~~python
visited = [False] * n
~~~

Ban đầu mọi đỉnh đều chưa được phát hiện. Khi thuật toán lần đầu nhìn thấy đỉnh v, đặt:

~~~python
visited[v] = True
~~~

Từ đó, những lần gặp lại v qua cạnh khác sẽ không thêm v vào hàng đợi hoặc ngăn xếp như một đỉnh mới.

### Đánh dấu lúc nào?

Với BFS, nên đánh dấu **ngay khi enqueue** (đưa vào hàng đợi), không đợi tới khi dequeue. Điều này bảo đảm mỗi đỉnh chỉ được đưa vào hàng đợi tối đa một lần.

Nếu chỉ đánh dấu khi lấy ra, nhiều đỉnh cha có thể cùng enqueue một đỉnh chưa được đánh dấu; hàng đợi sẽ có bản sao và parent/distance có thể bị ghi đè.

~~~text
Không nên:
u thấy v -> enqueue(v)
x cũng thấy v -> enqueue(v)
v có thể nằm trong queue hai lần

Nên:
u thấy v -> visited[v] = True -> enqueue(v)
x thấy v -> thấy visited[v] đã True -> bỏ qua
~~~

Với DFS đệ quy, đánh dấu v ngay khi vào hàm visit(v), trước khi duyệt các cạnh đi ra.

## 3. Ba màu trong DFS: trắng, xám, đen

DFS thường dùng ba trạng thái để mô tả tiến trình:

- **Trắng (WHITE)**: chưa được phát hiện.
- **Xám (GRAY)**: đã được phát hiện và vẫn đang được xử lý; lời gọi DFS của đỉnh còn trên ngăn xếp.
- **Đen (BLACK)**: đã xử lý xong tất cả cạnh đi ra.

~~~text
WHITE --discover--> GRAY --finish--> BLACK
~~~

Ba màu chi tiết hơn một mảng visited Boolean. Nếu chỉ cần tránh thăm lại, Boolean là đủ; nếu cần phát hiện cạnh ngược hoặc phân loại cạnh DFS, trạng thái xám/đen rất hữu ích.

### Bất biến màu

- Một đỉnh chuyển từ trắng sang xám đúng một lần.
- Một đỉnh chuyển từ xám sang đen đúng một lần.
- Đỉnh đen không quay lại xám hoặc trắng.
- Khi đang xử lý u, mọi đỉnh xám khác nằm trên đường tổ tiên hiện tại trong DFS đệ quy.

Trạng thái xám cho phép nhận ra cạnh đi từ một đỉnh đang xử lý tới một tổ tiên đang hoạt động. Trong đồ thị có hướng, đó là dấu hiệu của cạnh ngược và chu trình có hướng.

## 4. parent: cây duyệt và rừng duyệt

Khi một đỉnh v được phát hiện lần đầu từ u, ta lưu:

\[
parent[v]=u.
\]

Điều này nói rằng thuật toán đã đi từ u tới v để phát hiện v. Các cạnh parent tạo thành một **cây duyệt** nếu chỉ chạy từ một nguồn trong phần có thể tới được.

Nguồn gốc không có cha:

\[
parent[source]=None.
\]

Với các đỉnh không thể tới được từ nguồn, parent cũng thường là None. Cần dùng thêm visited hoặc distance để phân biệt nguồn với đỉnh chưa tới được.

Ví dụ một cây BFS:

~~~text
        0
      /   \
     1     2
     |     |
     3     4

parent[0] = None
parent[1] = 0
parent[2] = 0
parent[3] = 1
parent[4] = 2
~~~

### Parent không nhất thiết duy nhất

Nếu có nhiều đường ngắn nhất tới cùng một đỉnh, BFS chọn cha tùy theo thứ tự duyệt láng giềng trong adjacency list. Các cây parent khác nhau vẫn có thể hợp lệ và cùng cho khoảng cách tối ưu.

Parent lưu **một** đường đi được thuật toán chọn, không lưu tất cả đường đi có thể có.

### Parent không phải danh sách cha trong dữ liệu nghiệp vụ

Parent ở đây là quan hệ tạm thời được tạo bởi một lần chạy traversal. Nó không có nghĩa u là cha thật của v trong mô hình nghiệp vụ, cũng không nhất thiết là cạnh có trọng số nhỏ nhất.

## 5. distance trong BFS: số cạnh ngắn nhất từ nguồn

Với BFS trên đồ thị không trọng số, đặt:

\[
dist[source]=0.
\]

Khi từ u phát hiện một đỉnh v chưa được thăm:

\[
dist[v]=dist[u]+1.
\]

Nếu v chưa được phát hiện thì ta gán parent và distance cùng lúc:

~~~python
parent[v] = u
dist[v] = dist[u] + 1
visited[v] = True
queue.append(v)
~~~

BFS xử lý các đỉnh theo lớp khoảng cách tăng dần:

- Lớp 0: nguồn.
- Lớp 1: các đỉnh cách nguồn một cạnh.
- Lớp 2: các đỉnh cách nguồn hai cạnh.
- ...

Vì hàng đợi FIFO, mọi đỉnh ở lớp k được xử lý trước khi các đỉnh ở lớp k+1 được lấy ra. Do đó, lần đầu phát hiện v đã cho một đường đi có số cạnh nhỏ nhất.

### Ví dụ

~~~text
       1
      / \
     0---2
      \ /
       3 --- 4

Nguồn: 0

dist[0] = 0
dist[1] = 1
dist[2] = 1
dist[3] = 1
dist[4] = 2
~~~

Nếu adjacency list của 0 xét 1, 2, 3, thì parent của cả ba có thể là 0. Đỉnh 4 được phát hiện từ 3 nên parent[4]=3. Nếu đồ thị có một cạnh khác nối 1 tới 4, thứ tự láng giềng có thể làm parent[4] khác đi, nhưng dist[4] vẫn là 2.

### Đỉnh không thể tới được

Có thể khởi tạo:

~~~python
dist = [None] * n
~~~

None biểu thị chưa có đường đi từ nguồn. Sau BFS, dist[v] vẫn None nếu v không thể tới được từ nguồn theo chiều cạnh.

Nếu dùng số nguyên, có thể khởi tạo bằng vô cực (infinity), nhưng cần giữ nhất quán khi cộng và so sánh.

## 6. Bất biến của BFS

Khi BFS bắt đầu từ nguồn s, các điều kiện sau phải luôn đúng:

1. Nếu v đã được phát hiện, visited[v] là True.
2. Nếu v=s, dist[v]=0 và parent[v]=None.
3. Với mọi đỉnh v khác s đã phát hiện, parent[v] là một đỉnh kề có cạnh parent[v] → v (hoặc cạnh vô hướng tương ứng).
4. Với mọi đỉnh v đã phát hiện khác s, dist[v]=dist[parent[v]]+1.
5. Mỗi đỉnh được enqueue tối đa một lần nếu đánh dấu lúc enqueue.
6. Các đỉnh trong queue xuất hiện theo thứ tự distance không giảm.

Bất biến 3 và 4 cho thấy parent tạo một đường từ s tới v có đúng dist[v] cạnh. Tính chất lớp của BFS bảo đảm không có đường nào ít cạnh hơn.

### Vì sao phải gán parent cùng lúc phát hiện?

Nếu đợi tới khi dequeue mới gán parent, một đỉnh có thể đã được nhiều đỉnh khác enqueue. Ta phải quyết định cha nào thắng và có nguy cơ ghi đè một đường ngắn hơn. Gán parent cùng lúc visited chuyển sang True giúp mỗi đỉnh có một cha ổn định trong cây BFS.

## 7. Khôi phục đường đi bằng parent

Sau BFS, nếu đích t có thể tới được, ta có thể lần ngược parent từ t về nguồn s:

1. Bắt đầu với t.
2. Thêm đỉnh hiện tại vào danh sách.
3. Chuyển sang parent của nó.
4. Dừng khi gặp None.
5. Đảo ngược danh sách.

~~~python
def reconstruct_path(parent, dist, target):
    if dist[target] is None:
        return None

    path = []
    current = target

    while current is not None:
        path.append(current)
        current = parent[current]

    path.reverse()
    return path
~~~

Ví dụ:

~~~text
parent[4] = 3
parent[3] = 0
parent[0] = None

Lần ngược: 4 <- 3 <- 0
Đảo lại:   0 -> 3 -> 4
~~~

Độ phức tạp khôi phục là O(L_path), với L_path là số cạnh của đường đi. Đây là chi phí cần thiết để xuất toàn bộ đường đi.

Nếu chỉ cần khoảng cách, đọc dist[t] là O(1) sau khi BFS kết thúc.

## 8. Cài đặt BFS lưu visited, parent và distance

Ví dụ dùng adjacency list, đỉnh đánh số từ 0 tới n−1:

~~~python
from collections import deque


def bfs_metadata(adj, source):
    n = len(adj)
    if not 0 <= source < n:
        raise IndexError("source out of range")

    visited = [False] * n
    parent = [None] * n
    dist = [None] * n
    order = []

    queue = deque([source])
    visited[source] = True
    dist[source] = 0

    while queue:
        u = queue.popleft()
        order.append(u)

        for v in adj[u]:
            if not visited[v]:
                visited[v] = True
                parent[v] = u
                dist[v] = dist[u] + 1
                queue.append(v)

    return {
        "visited": visited,
        "parent": parent,
        "dist": dist,
        "order": order,
    }


adj = [
    [1, 2, 3],  # 0
    [0, 4],     # 1
    [0, 4],     # 2
    [0, 4],     # 3
    [1, 2, 3],  # 4
    [],         # 5: isolated
]

result = bfs_metadata(adj, 0)

assert result["dist"] == [0, 1, 1, 1, 2, None]
assert result["parent"][0] is None
assert result["parent"][4] in (1, 2, 3)
assert result["visited"][5] is False
assert reconstruct_path(
    result["parent"], result["dist"], 4
)[0] == 0
~~~

Hàm trả cả `order`, tức thứ tự các đỉnh được dequeue. Thứ tự này có thể thay đổi khi thứ tự láng giềng trong adjacency list thay đổi; các khoảng cách ngắn nhất vẫn đúng.

### BFS nhiều nguồn

Nếu có nhiều nguồn cùng lúc, đặt distance của tất cả nguồn bằng 0 và enqueue tất cả trước khi chạy vòng lặp. Khi đó dist[v] là khoảng cách ngắn nhất tới **nguồn gần nhất** trong tập nguồn. Parent của một đỉnh sẽ dẫn tới một nguồn đã phát hiện nó.

## 9. DFS: parent và độ sâu của cây DFS

DFS đi sâu theo một nhánh trước khi quay lui. Khi từ u phát hiện v lần đầu, ta lưu parent[v]=u như BFS. Các parent tạo thành cây DFS.

Tuy nhiên, **độ sâu DFS không phải khoảng cách ngắn nhất**. DFS có thể chọn một đường vòng dài trước khi khám phá một đường ngắn hơn.

Ví dụ:

~~~text
0 --- 1 --- 2 --- 3
|               /
+---------------+

Có đường 0 -> 3 dài 1 cạnh.
DFS có thể đi 0 -> 1 -> 2 -> 3 trước,
nên depth_DFS[3] = 3.
Khoảng cách ngắn nhất từ 0 tới 3 vẫn là 1.
~~~

Parent DFS hữu ích để:

- Khôi phục đường đi trong cây DFS.
- Phân tích cấu trúc duyệt và phát hiện chu trình.
- Tạo rừng DFS cho đồ thị không liên thông.
- Xác định quan hệ tổ tiên/hậu duệ trong cây DFS.

Không dùng depth DFS thay cho dist BFS khi đề bài hỏi số cạnh ít nhất.

## 10. Discovery time và finish time

Trong DFS, mỗi đỉnh có hai mốc thời gian:

- **tin[v]** (*discovery/entry time*): thời điểm lần đầu đi vào v.
- **tout[v]** (*finish/exit time*): thời điểm đã duyệt xong mọi cạnh đi ra của v và chuẩn bị rời khỏi v.

Có thể dùng một bộ đếm tăng dần mỗi lần ghi nhận sự kiện:

~~~text
visit(u):
    tin[u] = ++timer
    xử lý các cạnh và đệ quy vào con
    tout[u] = ++timer
~~~

Với mỗi đỉnh được thăm:

\[
tin[v] < tout[v].
\]

Các khoảng thời gian lồng nhau phản ánh quan hệ tổ tiên trong cây DFS. Nếu u là tổ tiên thực sự của v trong cây DFS, ta có:

\[
tin[u] < tin[v] < tout[v] < tout[u].
\]

Nếu hai khoảng không lồng nhau, hai đỉnh thuộc các nhánh DFS đã kết thúc độc lập trong cây duyệt hoặc trong rừng.

### Ví dụ trực giác

~~~text
DFS vào A       tin[A] = 1
  DFS vào B     tin[B] = 2
    DFS vào D   tin[D] = 3
    rời D       tout[D] = 4
  rời B         tout[B] = 5
  DFS vào C     tin[C] = 6
  rời C         tout[C] = 7
rời A           tout[A] = 8

Khoảng của B nằm trọn trong khoảng của A.
~~~

Thời điểm là nhãn thứ tự sự kiện, không phải thời gian thực hoặc số cạnh từ nguồn.

## 11. Cài đặt DFS với parent, màu và thời gian

Cài đặt đệ quy sau tạo một **DFS forest** cho mọi đỉnh, kể cả khi đồ thị không liên thông:

~~~python
def dfs_metadata(adj):
    n = len(adj)
    WHITE, GRAY, BLACK = 0, 1, 2

    color = [WHITE] * n
    parent = [None] * n
    tin = [None] * n
    tout = [None] * n
    component = [None] * n
    order = []
    timer = 0
    component_id = 0

    def visit(u, cid):
        nonlocal timer

        color[u] = GRAY
        timer += 1
        tin[u] = timer
        component[u] = cid
        order.append(u)

        for v in adj[u]:
            if color[v] == WHITE:
                parent[v] = u
                visit(v, cid)

        color[u] = BLACK
        timer += 1
        tout[u] = timer

    for root in range(n):
        if color[root] == WHITE:
            visit(root, component_id)
            component_id += 1

    return {
        "color": color,
        "parent": parent,
        "tin": tin,
        "tout": tout,
        "component": component,
        "order": order,
        "component_count": component_id,
    }
~~~

### Ý nghĩa component trong kết quả DFS

Với đồ thị vô hướng, mỗi cây của DFS forest tương ứng đúng một thành phần liên thông.

Với đồ thị có hướng, `component` trong đoạn mã chỉ là mã cây DFS theo thứ tự bắt đầu; nó **không** phải thành phần liên thông mạnh (*strongly connected component*). Muốn tìm SCC cần thuật toán riêng như Kosaraju hoặc Tarjan.

### Giới hạn đệ quy

DFS đệ quy dễ diễn đạt nhưng một đồ thị dạng chuỗi có thể tạo độ sâu đệ quy O(V). Với đồ thị rất lớn, có thể vượt giới hạn recursion của Python. Khi đó dùng DFS lặp với stack tường minh; nếu cần chính xác tin/tout như DFS đệ quy, stack phải lưu cả vị trí cạnh kế tiếp của từng đỉnh.

## 12. DFS lặp và stack frame

Một cách DFS lặp đơn giản có thể lưu visited và parent:

~~~python
def dfs_iterative(adj, source):
    n = len(adj)
    if not 0 <= source < n:
        raise IndexError("source out of range")

    visited = [False] * n
    parent = [None] * n
    order = []

    stack = [source]
    visited[source] = True

    while stack:
        u = stack.pop()
        order.append(u)
        for v in reversed(adj[u]):
            if not visited[v]:
                visited[v] = True
                parent[v] = u
                stack.append(v)

    return visited, parent, order
~~~

Cách này tránh đưa cùng một đỉnh vào stack nhiều lần bằng cách đánh dấu ngay khi push. Nếu nhiều nhánh cùng push một đỉnh trước khi nó được pop, parent có thể khác với cây DFS đệ quy. Khi cần mô phỏng chính xác discovery/finish time, dùng stack frame lưu đỉnh và vị trí láng giềng kế tiếp.

Đoạn mã sau mô phỏng sát DFS đệ quy: mỗi frame nhớ chỉ số láng giềng tiếp theo, nên một đỉnh con được xử lý xong trước khi cha chuyển sang cạnh kế tiếp. Nó tạo parent, màu và cả tin/tout mà không dùng call stack Python:

~~~python
def dfs_iterative_metadata(adj):
    n = len(adj)
    WHITE, GRAY, BLACK = 0, 1, 2
    color = [WHITE] * n
    parent = [None] * n
    tin = [None] * n
    tout = [None] * n
    component = [None] * n
    order = []
    timer = 0
    component_id = 0

    for root in range(n):
        if color[root] != WHITE:
            continue

        color[root] = GRAY
        timer += 1
        tin[root] = timer
        component[root] = component_id
        order.append(root)
        stack = [(root, 0)]

        while stack:
            u, next_index = stack[-1]

            if next_index < len(adj[u]):
                v = adj[u][next_index]
                stack[-1] = (u, next_index + 1)

                if color[v] == WHITE:
                    parent[v] = u
                    color[v] = GRAY
                    timer += 1
                    tin[v] = timer
                    component[v] = component_id
                    order.append(v)
                    stack.append((v, 0))
            else:
                stack.pop()
                color[u] = BLACK
                timer += 1
                tout[u] = timer

        component_id += 1

    return parent, color, tin, tout, component, order
~~~

Với cùng thứ tự adjacency list, phiên bản stack frame và phiên bản đệ quy tạo cùng thứ tự khám phá, parent và tin/tout. Bộ nhớ stack tường minh tối đa O(V).

## 13. Phân loại cạnh bằng màu và thời gian DFS

Trong đồ thị có hướng, DFS có thể phân loại cạnh:

- **Tree edge**: đi từ đỉnh xám hiện tại tới đỉnh trắng và phát hiện đỉnh đó.
- **Back edge**: đi tới một đỉnh xám đang là tổ tiên trong ngăn xếp DFS.
- **Forward edge**: đi tới một đỉnh đen là hậu duệ trong cây DFS nhưng không phải tree edge.
- **Cross edge**: đi giữa các nhánh không có quan hệ tổ tiên/hậu duệ.

u là tổ tiên của v trong DFS tree nếu thời điểm vào u nhỏ hơn thời điểm vào v, đồng thời thời điểm kết thúc v nhỏ hơn thời điểm kết thúc u.

Trong đồ thị có hướng, tồn tại back edge là dấu hiệu có chu trình có hướng. Ngược lại, nếu DFS không gặp back edge, đồ thị có hướng là DAG.

Với đồ thị vô hướng, do mỗi cạnh được lưu hai chiều, cạnh đi ngược về parent cần được bỏ qua khi phát hiện chu trình. Các loại forward/cross edge như trong directed graph không xuất hiện theo cùng cách phân loại DFS vô hướng chuẩn; cạnh không phải tree thường là back edge tới tổ tiên.

Nếu đồ thị vô hướng là multigraph, chỉ bỏ qua đúng **cạnh cây** đã dùng để đi từ parent tới child. Cần lưu edge ID trong stack/parent metadata; nếu chỉ bỏ mọi cạnh có đích là parent, một cạnh song song khác có thể bị bỏ nhầm và làm lọt chu trình độ dài 2. Self-loop cũng là một chu trình và được nhận ra khi cạnh quay về chính đỉnh đang xám.

## 14. Duyệt toàn bộ đồ thị và thành phần

Một lần BFS/DFS từ nguồn s chỉ thăm những đỉnh có thể tới được từ s. Nếu đồ thị không liên thông, các đỉnh khác vẫn chưa được thăm.

Để duyệt toàn bộ đồ thị, lặp qua tất cả đỉnh:

~~~python
def bfs_forest(adj):
    from collections import deque

    n = len(adj)
    visited = [False] * n
    parent = [None] * n
    dist = [None] * n
    component = [None] * n
    component_id = 0

    for root in range(n):
        if visited[root]:
            continue

        queue = deque([root])
        visited[root] = True
        dist[root] = 0
        component[root] = component_id

        while queue:
            u = queue.popleft()

            for v in adj[u]:
                if not visited[v]:
                    visited[v] = True
                    parent[v] = u
                    dist[v] = dist[u] + 1
                    component[v] = component_id
                    queue.append(v)

        component_id += 1

    return parent, dist, component, component_id
~~~

Với đồ thị vô hướng, mỗi component_id xác định một thành phần liên thông và dist đo khoảng cách từ root được chọn của thành phần đó. Root của mỗi cây có parent None và dist 0.

Với đồ thị có hướng, kết quả là một rừng theo quy tắc duyệt và thứ tự đỉnh bắt đầu; không được gọi nó là phân hoạch thành SCC. Reachability trong đồ thị có hướng không đối xứng.

## 15. Đồ thị có trọng số: distance không còn là số cạnh

BFS cho khoảng cách ngắn nhất theo **số cạnh**. Nếu các cạnh có trọng số khác nhau, đường ít cạnh nhất có thể không có tổng trọng số nhỏ nhất.

Ví dụ:

~~~text
A --2--> B --2--> D
A -------1-------> D

Đường A -> D: 1 cạnh, tổng trọng số 1
Đường A -> B -> D: 2 cạnh, tổng trọng số 4
~~~

Ở đây BFS tìm đường ít cạnh nhất; trong ví dụ này hai tiêu chí tình cờ cùng chọn A→D. Nhưng nếu cạnh trực tiếp có trọng số 10 và hai cạnh qua B có trọng số 4 mỗi cạnh, BFS vẫn ưu tiên đường một cạnh dù tổng chi phí 10 lớn hơn 8.

Với weighted graph:

- Dijkstra dùng dist là tổng trọng số tốt nhất đã biết, cập nhật bằng relaxation.
- Bellman–Ford phù hợp khi có cạnh âm và không có chu trình âm ảnh hưởng tới kết quả.
- Khi relaxation cải thiện dist[v], parent[v] cũng phải cập nhật theo cạnh làm giảm khoảng cách.
- Nếu có trọng số âm, BFS không giải quyết bài toán shortest weighted path.

Do đó, tên trường dist không tự nói lên ý nghĩa. Phải ghi rõ đó là số cạnh hay tổng trọng số.

## 16. Độ phức tạp thời gian và bộ nhớ

Với adjacency list, BFS và DFS đều duyệt mỗi đỉnh và cạnh một số lần hằng số:

| Thao tác | Thời gian | Bộ nhớ phụ trợ |
|---|---:|---:|
| BFS từ một nguồn | O(V+E) | O(V) cho queue và metadata |
| DFS từ một nguồn | O(V+E) | O(V) cho stack/recursion và metadata |
| BFS/DFS toàn rừng | O(V+E) | O(V) |
| Khôi phục đường đi | O(L_path) | O(L_path) |
| Tạo mảng visited/parent/dist | O(V) | O(V) |
| Lưu tin/tout/color/component | O(V) | O(V) |

Với adjacency matrix, duyệt láng giềng của một đỉnh cần quét V ô; BFS/DFS thường tốn O(V²) thời gian, kể cả khi đồ thị thưa.

Nếu lưu cả visited, parent, dist, tin, tout và component, mỗi mảng có O(V) phần tử; tổng metadata vẫn là O(V), chỉ tăng hằng số bộ nhớ.

## 17. Các lỗi thường gặp

1. **Đánh dấu visited quá muộn trong BFS:** có thể enqueue cùng một đỉnh nhiều lần.
2. **Gán parent sau khi dequeue:** nhiều đỉnh có thể tranh làm cha và ghi đè kết quả.
3. **Quên parent của nguồn:** gốc cây duyệt thường có parent None.
4. **Nhầm parent với quan hệ cha thật:** parent chỉ thuộc một lần chạy traversal.
5. **Coi parent là duy nhất:** nhiều đường đi hợp lệ có thể tạo các cây BFS khác nhau.
6. **Dùng depth DFS làm shortest distance:** DFS không bảo đảm đường ít cạnh nhất.
7. **Dùng BFS cho weighted shortest path tùy ý:** BFS tối ưu số cạnh, không tối ưu tổng trọng số khác nhau.
8. **Không kiểm tra dist None:** đỉnh chưa tới được không có đường để khôi phục.
9. **Quên terminal condition khi reconstruct:** phải dừng ở root có parent None.
10. **Nhầm tin với distance:** tin là thứ tự sự kiện DFS, không phải số cạnh từ nguồn.
11. **Gán tout ngay khi vừa vào DFS:** tout chỉ được ghi sau khi duyệt xong mọi cạnh đi ra.
12. **Nhầm màu xám với đen:** xám còn đang trên ngăn xếp; đen đã xử lý xong.
13. **Gọi cây DFS của đồ thị có hướng là SCC:** DFS forest không tự tính thành phần liên thông mạnh.
14. **Chỉ chạy từ một nguồn khi cần duyệt toàn đồ thị:** phải lặp qua các đỉnh chưa thăm.
15. **Cho rằng DFS lặp đơn giản luôn có tin/tout giống đệ quy:** cần stack frame để mô phỏng sự kiện vào/ra.
16. **Bỏ qua cạnh song song hoặc self-loop:** chúng có thể ảnh hưởng phát hiện chu trình và số cạnh duyệt.
17. **Không xét thứ tự adjacency list:** thứ tự parent và traversal order có thể thay đổi dù tính đúng đắn không đổi.
18. **Dùng ma trận kề nhưng vẫn ghi O(V+E) cho BFS/DFS:** quét hàng ma trận làm chi phí O(V²).

## 18. Bài tập tự kiểm tra

Dùng đồ thị vô hướng sau cho câu 1–6:

~~~text
Cạnh: 0-1, 0-2, 1-2, 1-3, 2-3, 3-4
Đỉnh 5 cô lập.
Nguồn BFS: 0
~~~

**Câu 1.** Giá trị dist của nguồn là bao nhiêu? Các đỉnh cách nguồn đúng một cạnh là những đỉnh nào?

**Câu 2.** Nếu 3 được phát hiện từ 1, parent[3] là gì và dist[3] là bao nhiêu?

**Câu 3.** Vì sao parent[3] có thể là 1 hoặc 2 tùy thứ tự adjacency list mà dist[3] vẫn đúng?

**Câu 4.** dist[5] sau BFS từ 0 nên biểu diễn thế nào? Vì sao?

**Câu 5.** Nếu parent của 4 là 3 và parent của 3 là 1, hãy khôi phục đường đi từ 0 tới 4 khi parent[1]=0.

**Câu 6.** Nếu DFS đi theo 0→1→3→4 trước khi quay lui, depth DFS của 4 là bao nhiêu? Điều đó có chứng minh distance ngắn nhất là 3 không?

**Câu 7.** Phân biệt trạng thái WHITE, GRAY và BLACK.

**Câu 8.** Một đỉnh v có tin[v]=4 và tout[v]=11. Khoảng thời gian của một hậu duệ u phải thỏa quan hệ nào với hai mốc này?

**Câu 9.** Vì sao trong DFS đệ quy, cạnh từ đỉnh hiện tại tới một đỉnh GRAY có thể báo hiệu chu trình có hướng?

**Câu 10.** DFS forest trên đồ thị có hướng có tự động cho biết các strongly connected components không?

**Câu 11.** Khi dùng BFS trên đồ thị có trọng số 2, 5 và 9, dist tính được biểu diễn đại lượng nào?

**Câu 12.** Nếu Dijkstra tìm được đường tốt hơn tới v qua u, những metadata nào cần cập nhật?

**Câu 13.** Vì sao BFS/DFS dùng adjacency list có O(V+E), còn dùng adjacency matrix thường là O(V²)?

**Câu 14.** Khi nào cần dùng DFS lặp với stack frame thay cho stack chỉ chứa đỉnh?

### Gợi ý đáp án

1. dist[0]=0; các đỉnh 1 và 2 kề trực tiếp với 0 nên có dist=1.
2. parent[3]=1; đường 0→1→3 có hai cạnh nên dist[3]=2.
3. BFS có thể tìm một trong nhiều đường ngắn nhất; thứ tự láng giềng quyết định đường nào được phát hiện trước, không thay đổi số cạnh tối thiểu.
4. dist[5]=None (hoặc infinity theo quy ước) vì 5 không thể tới được từ 0.
5. Lần ngược 4←3←1←0, đảo lại được 0→1→3→4.
6. depth DFS của 4 là 3. Trong đồ thị đã cho, đường ngắn nhất tới 4 cũng có 3 cạnh; tuy nhiên, điều đó phải được xác nhận bằng BFS hoặc lập luận về đồ thị, không thể suy ra chỉ từ depth DFS. Một đồ thị khác có thể có đường ngắn hơn mà DFS không chọn trước.
7. WHITE chưa phát hiện; GRAY đã phát hiện và còn đang xử lý; BLACK đã xử lý xong mọi cạnh đi ra.
8. Nếu v là tổ tiên thực sự của u thì tin[v] < tin[u] < tout[u] < tout[v].
9. Đỉnh GRAY còn nằm trên đường đệ quy hiện tại; cạnh tới tổ tiên đang hoạt động tạo chu trình có hướng.
10. Không. Cần thuật toán SCC như Kosaraju hoặc Tarjan.
11. BFS tính số cạnh, coi mỗi cạnh là một bước; nó không tối ưu tổng trọng số khác nhau.
12. Cập nhật dist[v] và parent[v]=u khi relaxation thành công; nếu dùng priority queue thì cập nhật/đẩy trạng thái tương ứng.
13. Adjacency list chỉ duyệt cạnh tồn tại, tổng O(V+E); ma trận phải quét V ô cho mỗi đỉnh, nên O(V²).
14. Khi cần mô phỏng chính xác discovery/finish time và thứ tự quay lui của DFS đệ quy mà không dùng call stack; mỗi frame cần nhớ vị trí láng giềng kế tiếp.

## Ghi nhớ

Khi duyệt đồ thị, **visited/color** ngăn xử lý lặp; **parent** lưu đỉnh phát hiện một nút và tạo cây hoặc rừng duyệt. Trong BFS, đặt dist[source]=0 và khi phát hiện v từ u thì gán parent[v]=u, dist[v]=dist[u]+1, đánh dấu visited trước khi enqueue. Với đồ thị không trọng số, dist là số cạnh ngắn nhất; parent cho phép khôi phục một đường đi ngắn nhất.

Trong DFS, parent mô tả cây DFS, còn tin/tout ghi thời điểm vào và rời một đỉnh. WHITE là chưa thăm, GRAY là đang xử lý, BLACK là đã xong. Khoảng tin/tout lồng nhau biểu diễn quan hệ tổ tiên/hậu duệ; DFS depth không thay thế shortest distance. DFS forest trên đồ thị có hướng cũng không đồng nghĩa SCC.

BFS/DFS trên adjacency list có thời gian O(V+E) và metadata O(V). Nếu đồ thị có trọng số khác nhau, dùng thuật toán shortest path phù hợp và cập nhật dist/parent qua relaxation. Luôn phân biệt ý nghĩa từng trường, đánh dấu đúng thời điểm và xử lý riêng các đỉnh không thể tới được.
