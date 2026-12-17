# Thực hành tìm đường, giải mê cung và bài toán chuyển trạng thái

Một bài toán tìm kiếm (search problem) không bắt đầu từ việc chọn ngay một thuật toán. Trước hết, cần trả lời: **Ta đang ở trạng thái nào, được phép làm gì, khi nào đạt mục tiêu và chi phí của một lời giải là bao nhiêu?** Từ cách biểu diễn này, ta có thể dùng cùng một tư duy để tìm đường trên bản đồ, giải mê cung hoặc tìm chuỗi thao tác biến đổi trạng thái.

Trong chương **Tìm kiếm cơ bản** của mô-đun **AI_MACHINE_LEARNING**, nội dung này rèn luyện bước chuyển bài toán thực tế thành mô hình tìm kiếm. Đây là một trong ba hướng giải được học trong mô-đun bên cạnh suy luận và học máy. Những kỹ năng mô hình hóa, kiểm tra giả định và so sánh thuật toán cũng hữu ích trước khi chuyển sang chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện mô hình học máy cổ điển và phân tích sai số, khả năng khái quát hóa.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả một bài toán bằng **trạng thái đầu, tập trạng thái, hành động, quy tắc chuyển, điều kiện đích và chi phí**.
2. Dùng **BFS** để tìm đường ít bước nhất trong mê cung có chi phí mỗi bước như nhau.
3. Dùng **Dijkstra** để tìm đường có **tổng trọng số nhỏ nhất**, và lý giải vì sao BFS có thể sai khi chi phí các cạnh khác nhau.
4. Dùng **A\*** với một heuristic thích hợp để tìm đường trên lưới.
5. Biểu diễn bài toán **hai bình nước** thành không gian trạng thái, sinh hành động hợp lệ và tìm chuỗi thao tác bằng BFS.
6. Kiểm tra tính hợp lệ, chi phí, khả năng tìm được lời giải và những giới hạn của từng cách làm.

Các ví dụ sử dụng Python 3 và chỉ cần thư viện chuẩn (`collections`, `heapq`). Mọi bản đồ, chi phí và tình huống đều là **dữ liệu giả định dành cho học tập**.

## 1. Từ yêu cầu đời thực đến bài toán tìm kiếm

Xét ba yêu cầu:

| Tình huống | Trạng thái | Hành động | Đích | Chi phí |
| --- | --- | --- | --- | --- |
| Tìm đường trong mạng tuyến | Đỉnh hiện tại | Di chuyển theo một cạnh hợp lệ | Tới đỉnh G | Tổng thời gian/quãng đường trên các cạnh |
| Giải mê cung | Ô đang đứng `(hàng, cột)` | Đi lên, xuống, trái, phải vào ô trống | Tới ô G | Mỗi bước bằng 1 nếu mọi ô ngang nhau |
| Hai bình nước | Lượng nước trong hai bình `(a, b)` | Đổ đầy, đổ bỏ, rót giữa hai bình | Bình 5 lít chứa đúng 4 lít | Mỗi thao tác bằng 1 |

Một mô hình tìm kiếm có thể phát biểu theo sáu thành phần:

- **Không gian trạng thái** `S`: tập những cấu hình mà hệ thống có thể đạt tới.
- **Trạng thái bắt đầu** `s₀`: nơi xuất phát.
- **Tập hành động hợp lệ** `A(s)`: những gì được làm ở trạng thái `s`.
- **Hàm chuyển trạng thái** `T(s, a)`: kết quả khi thực hiện hành động `a` từ `s`.
- **Kiểm tra đích** `goal(s)`: xác định đã đạt yêu cầu hay chưa.
- **Chi phí bước** `c(s, a, s')`: giá của phép chuyển; chi phí đường đi là tổng các chi phí bước.

Không phải trạng thái nào cũng là một bản ghi có sẵn. Với mê cung, đồ thị có thể được sinh từ ma trận; với hai bình nước, các trạng thái tiếp theo được **tính ra từ quy tắc rót**. Đây thường được gọi là đồ thị trạng thái **ẩn (implicit graph)**: không cần liệt kê toàn bộ cạnh trước khi bắt đầu.

### 1.1. Một lời giải hợp lệ chưa chắc tối ưu

Nếu yêu cầu là “đến đích”, mọi chuỗi hành động hợp lệ đến đích đều là lời giải. Nếu yêu cầu là “ít bước nhất”, cần so **số hành động**. Nếu yêu cầu là “ít thời gian nhất”, cần tối ưu **tổng thời gian**. Hai mục tiêu này có thể cho hai đường đi khác nhau.

Để đánh giá giải thuật, hãy phân biệt:

- **Tính đầy đủ (completeness):** nếu có lời giải thì thuật toán có bảo đảm tìm được không, trong những giả định nào?
- **Tính tối ưu (optimality):** lời giải được tìm có chi phí thấp nhất theo hàm chi phí đã chọn không?
- **Thời gian và bộ nhớ:** số trạng thái được duyệt, kích thước biên tìm kiếm và mức sử dụng tài nguyên.
- **Độ đúng của mô hình:** đường đi có vi phạm chướng ngại, quy tắc hay giới hạn thực tế không?

Một thuật toán chạy chính xác trên đồ thị sai vẫn có thể đưa ra kết quả không sử dụng được ngoài thực tế.

## 2. Chuẩn bị: BFS, DFS, Dijkstra và A*

| Thuật toán | Cách ưu tiên mở rộng | Phù hợp nhất khi | Bảo đảm đáng chú ý |
| --- | --- | --- | --- |
| **BFS** (Breadth-First Search) | Trạng thái gần điểm đầu nhất theo **số cạnh** | Mỗi hành động có cùng chi phí | Tìm đường ít cạnh nhất trên đồ thị hữu hạn khi đánh dấu đã thăm đúng cách |
| **DFS** (Depth-First Search) | Đi sâu theo một nhánh trước | Cần khám phá/kiểm tra tồn tại; bộ nhớ hạn chế | Không bảo đảm đường ít bước nhất; cần kiểm soát chu trình |
| **Dijkstra** (Uniform-Cost Search với chi phí không âm) | Trạng thái có **chi phí đi từ đầu thấp nhất** | Cạnh có trọng số không âm | Tìm đường có tổng chi phí tối thiểu |
| **A\*** | Trạng thái có `f(n)=g(n)+h(n)` nhỏ nhất | Có ước lượng chi phí còn lại `h` phù hợp | Có thể tìm đường tối ưu khi điều kiện của heuristic và cách quản lý trạng thái được đáp ứng |

Ở đây `g(n)` là chi phí từ đầu tới `n` đã biết, `h(n)` là ước lượng chi phí từ `n` tới đích. **Heuristic** giúp ưu tiên những hướng triển vọng; không phải phép đo chắc chắn chi phí còn lại.

### 2.1. Hình dung cách mở rộng

~~~mermaid
flowchart LR
    S["Bắt đầu S"] --> A["A"]
    S --> B["B"]
    A --> C["C"]
    A --> D["D"]
    B --> E["E"]
    B --> F["F"]
~~~

Nếu thứ tự sinh con là trái trước rồi phải:

- **BFS:** duyệt theo tầng: `S, A, B, C, D, E, F` (khi không có cạnh bổ sung).
- **DFS:** có thể đi `S, A, C` trước khi quay lại xét `D`, tùy cách lưu và lấy phần tử.

**BFS dùng hàng đợi FIFO**, **DFS dùng ngăn xếp LIFO/đệ quy**, còn **Dijkstra và A\*** thường dùng hàng đợi ưu tiên (priority queue). Việc đánh dấu trạng thái đã thăm giúp tránh duyệt đi duyệt lại khi đồ thị có vòng.

## 3. Thực hành 1: giải mê cung bằng BFS

### 3.1. Mô hình hóa

Ta có mê cung hình chữ nhật sau:

~~~text
#########
#S..#...#
#.#.#.#G#
#.#...#.#
#...#...#
#########
~~~

Ký hiệu: `#` là tường; `.` là ô được đi; `S` là điểm bắt đầu; `G` là đích. Giả định được đi **bốn hướng**, không đi chéo, mỗi bước có chi phí bằng 1. Tọa độ `(r, c)` dùng chỉ số bắt đầu từ 0, hàng tăng khi đi xuống, cột tăng khi đi sang phải.

Theo đó:

- `s₀ = (1, 1)`, vì `S` ở hàng 1, cột 1.
- `goal(s)` đúng khi `s = (2, 7)`.
- Trạng thái là ô trống hoặc ô `S`/`G`.
- Từ `(r, c)`, có thể tạo tối đa bốn trạng thái kế tiếp `(r-1,c)`, `(r+1,c)`, `(r,c-1)`, `(r,c+1)` nếu vẫn trong lưới và không gặp tường.

BFS phù hợp vì **mọi bước đi đều có cùng chi phí**. Một đường gồm 11 lần di chuyển sẽ rẻ hơn đường 13 lần di chuyển.

### 3.2. Cài đặt đầy đủ

~~~python
from collections import deque

maze = [
    "#########",
    "#S..#...#",
    "#.#.#.#G#",
    "#.#...#.#",
    "#...#...#",
    "#########",
]


def find_symbol(grid, symbol):
    positions = [
        (r, c)
        for r, line in enumerate(grid)
        for c, value in enumerate(line)
        if value == symbol
    ]
    if len(positions) != 1:
        raise ValueError(f"Phải có đúng một ký hiệu {symbol}")
    return positions[0]


def maze_neighbors(grid, state):
    rows, cols = len(grid), len(grid[0])
    r, c = state
    # Thứ tự cố định để việc kiểm tra kết quả có thể lặp lại.
    for dr, dc in [(-1, 0), (0, 1), (1, 0), (0, -1)]:
        nr, nc = r + dr, c + dc
        if 0 <= nr < rows and 0 <= nc < cols:
            if grid[nr][nc] != "#":
                yield nr, nc


def build_path(parent, last):
    path = [last]
    while parent[path[-1]] is not None:
        path.append(parent[path[-1]])
    path.reverse()
    return path


def bfs_maze(grid, start, goal):
    queue = deque([start])
    parent = {start: None}  # Đồng thời lưu tập đã phát hiện

    while queue:
        current = queue.popleft()
        if current == goal:
            return build_path(parent, current), len(parent)

        for nxt in maze_neighbors(grid, current):
            if nxt not in parent:
                parent[nxt] = current
                queue.append(nxt)

    return None, len(parent)  # Không có đường đi


if not maze or any(len(row) != len(maze[0]) for row in maze):
    raise ValueError("Mê cung phải là hình chữ nhật không rỗng")

start = find_symbol(maze, "S")
goal = find_symbol(maze, "G")
path, discovered = bfs_maze(maze, start, goal)

if path is None:
    print("Không có đường từ S đến G")
else:
    print("Đường đi:", path)
    print("Số bước:", len(path) - 1)
    print("Số trạng thái được phát hiện:", discovered)

    drawing = [list(row) for row in maze]
    for r, c in path[1:-1]:
        drawing[r][c] = "*"
    print("\n".join("".join(row) for row in drawing))
~~~

Với mê cung này, BFS tìm được đường đi **11 bước**. Một đường đi tối ưu theo thứ tự sinh hàng xóm đã chọn là:

~~~text
(1,1) → (1,2) → (1,3) → (2,3) → (3,3) → (3,4)
      → (3,5) → (2,5) → (1,5) → (1,6) → (1,7) → (2,7)
~~~

Đường tìm được được đánh dấu `*`:

~~~text
#########
#S**#***#
#.#*#*#G#
#.#***#.#
#...#...#
#########
~~~

**Vì sao dùng `len(path) - 1`?** Danh sách `path` chứa cả trạng thái đầu và đích. Nếu có 12 trạng thái trên đường đi, chỉ có 11 phép chuyển giữa các trạng thái.

### 3.3. Hiểu chính xác cơ chế BFS

1. Đưa `S` vào hàng đợi và đánh dấu đã phát hiện.
2. Lấy phần tử **đầu hàng đợi** ra kiểm tra.
3. Nếu là `G`, lần ngược quan hệ `parent` để khôi phục đường đi.
4. Nếu chưa đến `G`, đưa các ô kế tiếp **chưa được phát hiện** vào cuối hàng đợi, đồng thời ghi `parent[nxt] = current`.
5. Lặp đến khi tìm được `G` hoặc hàng đợi rỗng.

Nhờ hàng đợi FIFO, các trạng thái cách `S` một bước được xét trước trạng thái cách hai bước, rồi ba bước, v.v. Trong đồ thị hữu hạn, nếu mỗi bước có cùng chi phí, đường đích đầu tiên được lấy ra bảo đảm ít bước nhất.

Lưu `parent` thay vì sao chép nguyên đường đi vào từng phần tử hàng đợi giúp giảm chi phí lưu trữ. Tập khóa của `parent` cũng đóng vai trò tập `visited`; đánh dấu **khi đưa vào hàng đợi** tránh thêm một ô nhiều lần từ các đường khác nhau.

### 3.4. Một thay đổi nhỏ làm đổi bài toán

Nếu bổ sung quy tắc “một số ô là bùn và mất 5 phút để đi, ô thường mất 1 phút”, mục tiêu **ít bước nhất** khác với **ít phút nhất**. BFS vẫn tìm ít bước, nhưng không nhất thiết tìm tổng thời gian nhỏ nhất. Khi trọng số không âm, chuyển sang Dijkstra hoặc A* với heuristic phù hợp.

Nếu đóng ô `(3,4)` trong mê cung này, đường nối phần bên trái sang phần bên phải bị chặn; thuật toán cần trả về **không có đường đi**, thay vì trả về một đường xuyên tường.

## 4. Thực hành 2: tìm đường trên đồ thị có trọng số

Để quan sát sự khác biệt giữa ít cạnh và ít chi phí, xét đồ thị **có hướng** với chi phí di chuyển không âm:

| Cạnh | Chi phí giả định (phút) |
| --- | ---: |
| S → A | 1 |
| S → B | 4 |
| A → B | 2 |
| A → G | 10 |
| B → G | 3 |

~~~mermaid
flowchart LR
    S((S)) -->|"1"| A((A))
    S -->|"4"| B((B))
    A -->|"2"| B
    A -->|"10"| G((G))
    B -->|"3"| G
~~~

Các phương án đáng chú ý:

- `S → A → G`: **2 cạnh**, tổng **1 + 10 = 11 phút**.
- `S → B → G`: **2 cạnh**, tổng **4 + 3 = 7 phút**.
- `S → A → B → G`: **3 cạnh**, tổng **1 + 2 + 3 = 6 phút**.

Nếu BFS xét hàng xóm `A` trước `B`, BFS có thể trả về `S → A → G` với **2 cạnh, 11 phút**. Đây là kết quả đúng cho **ít cạnh nhất**, nhưng không đúng cho **ít thời gian nhất**. Với chi phí là thời gian, đáp án tối ưu là **6 phút**.

### 4.1. Cài đặt Dijkstra bằng hàng đợi ưu tiên

~~~python
from heapq import heappop, heappush

graph = {
    "S": {"A": 1, "B": 4},
    "A": {"B": 2, "G": 10},
    "B": {"G": 3},
    "G": {},
}


def dijkstra(graph, start, goal):
    for edges in graph.values():
        if any(weight < 0 for weight in edges.values()):
            raise ValueError("Dijkstra yêu cầu trọng số không âm")

    best_cost = {start: 0}
    parent = {start: None}
    priority_queue = [(0, start)]

    while priority_queue:
        cost, current = heappop(priority_queue)

        # Bỏ bản ghi cũ có chi phí lớn hơn đường tốt nhất hiện biết.
        if cost != best_cost[current]:
            continue

        if current == goal:
            return build_path(parent, goal), cost

        for nxt, weight in graph.get(current, {}).items():
            next_cost = cost + weight
            if next_cost < best_cost.get(nxt, float("inf")):
                best_cost[nxt] = next_cost
                parent[nxt] = current
                heappush(priority_queue, (next_cost, nxt))

    return None, float("inf")


route, minutes = dijkstra(graph, "S", "G")
print("Lộ trình:", route)
print("Thời gian:", minutes)
# Lộ trình: ['S', 'A', 'B', 'G']
# Thời gian: 6
~~~

Khối mã này dùng lại hàm `build_path` đã giới thiệu ở mục 3. Nếu chạy riêng, hãy sao chép thêm hàm đó hoặc dùng phiên bản sau:

~~~python
def build_path(parent, last):
    result = [last]
    while parent[result[-1]] is not None:
        result.append(parent[result[-1]])
    return result[::-1]
~~~

Dijkstra ưu tiên tổng chi phí đã đi `g(n)`, không ưu tiên số cạnh. Khi một đỉnh được lấy khỏi hàng đợi ưu tiên với chi phí tốt nhất và mọi trọng số không âm, khoảng cách đó đã tối ưu. Nếu có **cạnh âm**, cách cài đặt này không còn bảo đảm đúng; cần xem lại mô hình và chọn thuật toán phù hợp.

**Chú ý:** trọng số có thể là phút, km hoặc tiền, nhưng phải cùng ý nghĩa và đơn vị trên mọi cạnh. Với đường đi thực tế, việc cộng thời gian có thể phụ thuộc thời điểm xuất phát; khi chi phí thay đổi theo thời gian, mô hình cần phản ánh thời điểm hoặc sử dụng thuật toán thích hợp cho mạng thời gian.

### 4.2. So sánh tính đầy đủ và độ phức tạp

Với đồ thị hữu hạn gồm `V` đỉnh và `E` cạnh, biểu diễn danh sách kề:

| Thuật toán | Chi phí thời gian điển hình | Bộ nhớ điển hình | Ghi chú |
| --- | --- | --- | --- |
| BFS | `O(V + E)` | `O(V)` | Tối ưu **số cạnh** với chi phí mỗi bước bằng nhau |
| DFS | `O(V + E)` nếu đánh dấu đã thăm | `O(V)` trong trường hợp xấu nhất | Không bảo đảm tối ưu |
| Dijkstra với hàng đợi ưu tiên nhị phân | `O((V + E)\log V)`, theo cài đặt thông dụng | `O(V + E)` gồm danh sách kề và hàng đợi | Trọng số không âm |

Đây là các ước lượng cho đồ thị hữu hạn đã biểu diễn/duyệt được. Với không gian trạng thái ngầm rất lớn, giới hạn thực tế thường là **số trạng thái phát sinh**, số lần cấp phát bộ nhớ hoặc thời gian phản hồi; cần đo trên dữ liệu tương ứng.

## 5. Thực hành 3: tăng tốc tìm đường mê cung bằng A*

Trong mê cung, ta thường biết vị trí đích và có thể ước lượng khoảng cách đến đó. **A\*** dùng:

\[
f(n) = g(n) + h(n)
\]

- `g(n)`: số bước đã đi từ `S` đến `n` theo đường tốt nhất hiện biết.
- `h(n)`: ước lượng số bước còn lại từ `n` đến `G`.
- `f(n)`: tổng chi phí đã đi và chi phí còn lại ước tính.

Với lưới chỉ cho đi **bốn hướng**, chi phí mỗi bước bằng 1 và không có phép nhảy/đường tắt, có thể dùng **khoảng cách Manhattan**:

\[
h((r,c)) = |r-r_G| + |c-c_G|.
\]

Chướng ngại có thể khiến đường thực tế **dài hơn** khoảng cách Manhattan, nhưng không thể khiến đường bốn hướng ngắn hơn số bước tối thiểu nếu không có tường. Vì thế, `h` này **không đánh giá quá cao** chi phí thật (admissible); trên lưới chi phí đơn vị nó cũng **nhất quán** (consistent).

### 5.1. Mã A* trên cùng mê cung

~~~python
from heapq import heappop, heappush


def manhattan(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def astar_maze(grid, start, goal):
    # Mỗi mục: (điểm ưu tiên f, chi phí đã đi g, trạng thái)
    queue = [(manhattan(start, goal), 0, start)]
    best_g = {start: 0}
    parent = {start: None}

    while queue:
        _, g, current = heappop(queue)
        if g != best_g[current]:
            continue  # Bản ghi cũ của cùng trạng thái

        if current == goal:
            return build_path(parent, current), g

        for nxt in maze_neighbors(grid, current):
            next_g = g + 1
            if next_g < best_g.get(nxt, float("inf")):
                best_g[nxt] = next_g
                parent[nxt] = current
                next_f = next_g + manhattan(nxt, goal)
                heappush(queue, (next_f, next_g, nxt))

    return None, float("inf")


astar_path, astar_steps = astar_maze(maze, start, goal)
print("Số bước A*:", astar_steps)
print("A* có tối ưu theo số bước không?", astar_steps == len(path) - 1)
# Số bước A*: 11
# A* có tối ưu theo số bước không? True
~~~

Khối mã sử dụng lại `maze`, `start`, `goal`, `maze_neighbors` và `build_path` ở mục 3. **A\*** có thể trả một tuyến khác BFS khi tồn tại nhiều tuyến đồng chi phí; so **tổng chi phí** mới là cách kiểm chứng tối ưu thích hợp.

### 5.2. Khi nào A* không còn giữ bảo đảm đó?

- Nếu dùng heuristic **đánh giá quá cao** chi phí còn lại, A* có thể tìm đường chưa tối ưu.
- Nếu có bước di chuyển chéo, đường tắt hoặc chi phí cạnh không đồng nhất, công thức Manhattan **phải được xem xét lại**; không mặc nhiên dùng cùng hệ số.
- Nếu không quản lý đường tốt nhất tới mỗi trạng thái, A* có thể dùng nhiều tài nguyên hoặc trả kết quả sai trong một số cách cài đặt.
- Nếu đặt `h(n)=0` cho mọi trạng thái, A* trở thành cơ chế ưu tiên theo `g(n)` giống Dijkstra.

A* không bảo đảm luôn ít tốn bộ nhớ hơn BFS; trong không gian lớn, cả hai đều có thể phải lưu nhiều trạng thái. Cần đo hiệu năng thực tế, bao gồm số trạng thái mở rộng và bộ nhớ.

## 6. Thực hành 4: bài toán hai bình nước — tìm kiếm chuyển trạng thái

Bài toán này cho thấy tìm kiếm không chỉ dùng cho bản đồ. Bạn có:

- Một **bình 3 lít** và một **bình 5 lít**, ban đầu đều rỗng.
- Nguồn nước đủ để đổ đầy và nơi để đổ bỏ nước.
- Không có vạch chia, chỉ biết dung tích tối đa của mỗi bình.
- Các thao tác hợp lệ: **đổ đầy một bình**, **đổ bỏ toàn bộ nước trong một bình**, hoặc **rót từ bình này sang bình kia cho tới khi bình nguồn rỗng hoặc bình đích đầy**.
- Mục tiêu: bình 5 lít chứa **chính xác 4 lít**. Mỗi thao tác tính chi phí bằng 1.

### 6.1. Biểu diễn trạng thái và quy tắc chuyển

Đặt `(a,b)` là lượng nước hiện tại trong bình 3 lít và bình 5 lít. Mọi trạng thái phải thỏa:

\[
0 \le a \le 3,\qquad 0 \le b \le 5.
\]

Trạng thái đầu `(0,0)`; điều kiện đích `b=4`. Vì lượng nước bắt đầu nguyên lít và chỉ dùng thao tác đổ đầy/rót hết giới hạn, có thể biểu diễn trạng thái bằng **cặp số nguyên**. Không gian trạng thái hữu hạn có tối đa `(3+1)\times(5+1)=24` cặp, mặc dù không phải mọi cặp đều có thể đạt tới từ đầu.

Đặc biệt, khi rót từ bình 3 lít sang bình 5 lít:

\[
t = \min(a,\;5-b),
\quad
(a,b) \longrightarrow (a-t,\;b+t).
\]

Với chiều rót ngược lại:

\[
t = \min(b,\;3-a),
\quad
(a,b) \longrightarrow (a+t,\;b-t).
\]

Đó là **hàm chuyển trạng thái**. Không cần vẽ sẵn tất cả 24 trạng thái và tất cả cạnh: ta sinh các trạng thái kế tiếp khi BFS thăm từng trạng thái.

### 6.2. Cài đặt các hành động và BFS

~~~python
from collections import deque

CAP_A, CAP_B = 3, 5


def next_jug_states(state):
    a, b = state
    move_a_to_b = min(a, CAP_B - b)
    move_b_to_a = min(b, CAP_A - a)

    candidates = [
        ("Đổ đầy bình 3 lít", (CAP_A, b)),
        ("Đổ đầy bình 5 lít", (a, CAP_B)),
        ("Đổ bỏ bình 3 lít", (0, b)),
        ("Đổ bỏ bình 5 lít", (a, 0)),
        (
            "Rót từ bình 3 sang bình 5",
            (a - move_a_to_b, b + move_a_to_b),
        ),
        (
            "Rót từ bình 5 sang bình 3",
            (a + move_b_to_a, b - move_b_to_a),
        ),
    ]
    # Bỏ hành động không làm thay đổi lượng nước.
    return [(action, nxt) for action, nxt in candidates if nxt != state]


def solve_jugs():
    start = (0, 0)
    queue = deque([start])
    # prev[state] = (trạng thái trước, tên hành động)
    prev = {start: (None, None)}

    while queue:
        current = queue.popleft()
        if current[1] == 4:
            steps = []
            while current is not None:
                parent, action = prev[current]
                steps.append((action or "Bắt đầu", current))
                current = parent
            steps.reverse()
            return steps

        for action, nxt in next_jug_states(current):
            if nxt not in prev:
                prev[nxt] = (current, action)
                queue.append(nxt)

    return None


solution = solve_jugs()
if solution is None:
    print("Không có cách đong nước phù hợp")
else:
    for index, (action, state) in enumerate(solution):
        print(index, action, state)
    print("Số thao tác:", len(solution) - 1)
~~~

### 6.3. Một lời giải tối ưu

BFS tìm được lời giải với **6 thao tác**:

| Bước | Hành động | Trạng thái `(a,b)` sau hành động |
| ---: | --- | --- |
| 0 | Ban đầu | `(0,0)` |
| 1 | Đổ đầy bình 5 lít | `(0,5)` |
| 2 | Rót từ bình 5 sang bình 3 | `(3,2)` |
| 3 | Đổ bỏ nước bình 3 | `(0,2)` |
| 4 | Rót từ bình 5 sang bình 3 | `(2,0)` |
| 5 | Đổ đầy bình 5 | `(2,5)` |
| 6 | Rót từ bình 5 sang bình 3 | `(3,4)` |

Kiểm tra từng bước: không có lượng nước âm, không bình nào vượt sức chứa. Trạng thái cuối `(3,4)` thỏa điều kiện `b=4`. Vì mọi thao tác cùng chi phí 1, BFS bảo đảm số thao tác là **ít nhất** trong mô hình đã nêu.

### 6.4. Tư duy kiểm thử mô hình

Thêm các bất biến sau để phát hiện lỗi khi viết hàm sinh trạng thái:

~~~python
for a in range(CAP_A + 1):
    for b in range(CAP_B + 1):
        current = (a, b)
        for action, nxt in next_jug_states(current):
            na, nb = nxt
            assert 0 <= na <= CAP_A
            assert 0 <= nb <= CAP_B
            assert nxt != current

assert solution is not None
assert solution[0][1] == (0, 0)
assert solution[-1][1][1] == 4
assert len(solution) - 1 == 6
~~~

Đây là các phép kiểm thử **trên miền nhỏ và dữ liệu ví dụ**. Trong hệ thống thực tế, cần thêm ràng buộc về thao tác, trạng thái nguy hiểm, sức chứa, khả năng đo lường và những điều kiện ngoại cảnh khác.

### 6.5. Khi bài toán không có lời giải

Giả sử thay hai bình bằng bình **2 lít** và **4 lít**, vẫn chỉ cho phép đổ đầy, đổ hết hoặc rót tới khi một bình rỗng/bình kia đầy, và muốn có đúng **3 lít**. Mọi lượng nước đạt được đều là bội số của `gcd(2,4)=2`; vì vậy không thể tạo ra đúng 3 lít bằng các thao tác này. Thuật toán cần nhận ra tập trạng thái đã xét hết và trả về **không có lời giải**.

Điểm quan trọng là **không có lời giải** khác với **thuật toán chưa chạy đủ lâu**. Với đồ thị trạng thái hữu hạn và đánh dấu đã thăm, BFS có thể kết luận không tìm thấy đích sau khi đã duyệt hết những trạng thái có thể đạt.

## 7. Một khung thiết kế chung cho ba dạng bài

Qua ba bài thực hành, có thể nhận thấy cùng một quy trình:

~~~mermaid
flowchart TD
    A["Yêu cầu thực tế"] --> B["Chọn biểu diễn trạng thái"]
    B --> C["Xác định hành động và ràng buộc"]
    C --> D["Định nghĩa đích và chi phí"]
    D --> E{"Các bước có cùng chi phí?"}
    E -->|"Có, cần ít bước nhất"| F["BFS"]
    E -->|"Không, trọng số không âm"| G{"Có heuristic phù hợp?"}
    G -->|"Không"| H["Dijkstra"]
    G -->|"Có"| I["A*"]
    F --> J["Khôi phục chuỗi trạng thái/hành động"]
    H --> J
    I --> J
    J --> K["Kiểm tra hợp lệ, chi phí và hiệu năng"]
~~~

Sơ đồ là **gợi ý chọn thuật toán** theo các giả định đã học, không phải danh sách đầy đủ mọi phương pháp. DFS phù hợp cho một số nhiệm vụ duyệt và kiểm tra tồn tại, nhưng không được chọn để bảo đảm tối ưu theo số bước trong đồ thị tổng quát.

### 7.1. Những câu hỏi cần kiểm tra trước khi chạy

| Câu hỏi | Ví dụ trong mê cung | Ví dụ trong bình nước |
| --- | --- | --- |
| Một trạng thái được biểu diễn thế nào? | Tọa độ `(r,c)` | Cặp lượng nước `(a,b)` |
| Có thể lưu và so sánh trạng thái để tránh trùng không? | Tuple số nguyên | Tuple số nguyên |
| Hành động hợp lệ là gì? | Đi 4 hướng, không vào tường | Đổ đầy, đổ bỏ, rót đúng quy tắc |
| Khi nào là đích? | Tới tọa độ `G` | `b=4` |
| Chi phí được tính thế nào? | Mỗi bước bằng 1 | Mỗi thao tác bằng 1 |
| Dữ liệu đầu vào có mâu thuẫn không? | Có đúng một S và một G? Lưới có đều? | Dung tích có dương? Mục tiêu có vượt sức chứa? |
| Có thể không có lời giải không? | Hai vùng bị tường ngăn cách | Dung tích/ràng buộc không thể tạo được lượng cần |

Đối với đường đi thực tế, nếu còn tải trọng, giờ mở cửa, nhiên liệu hoặc quy định đường cấm, trạng thái có thể cần thêm **thời gian, năng lượng hoặc thông tin đã ghé qua**. Khi đó không gian trạng thái có thể tăng rất nhanh. Đơn giản hóa mô hình là cần thiết, nhưng phải nêu rõ giả định để biết lúc nào lời giải không còn phù hợp.

### 7.2. Lỗi phổ biến và cách tránh

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Dùng BFS để tối thiểu thời gian trên đường có trọng số khác nhau | Đường ít cạnh nhưng tốn thời gian hơn | Dijkstra/A* với trọng số đúng |
| Không đánh dấu trạng thái đã phát hiện | Duyệt lặp vô hạn hoặc rất nhiều lần trên đồ thị có chu trình | Dùng `visited` hoặc `parent`/`best_cost` |
| Đánh dấu visited nhưng không lưu đường trước đó | Biết đã đến đích nhưng không truy ra các bước | Lưu `parent` và hành động khi cần |
| Cho phép đi xuyên tường hoặc rót vượt sức chứa | Lời giải không hợp lệ | Kiểm tra ràng buộc ngay trong hàm sinh trạng thái |
| Hiểu `len(path)` là số bước | Đếm thừa 1 khi đường chứa cả đầu và cuối | Dùng `len(path)-1` |
| Dùng heuristic không phù hợp với chi phí | A* có thể không còn tối ưu | Kiểm tra tính không đánh giá quá cao, tính nhất quán và đơn vị |
| Chỉ in kết quả, không xác nhận chi phí | Có thể hiểu sai “tốt nhất” | Tính lại tổng trọng số/số bước và kiểm tra đường |
| Tối ưu trên mô hình dữ liệu lỗi thời | Đường tối ưu trên giấy nhưng không dùng được | Cập nhật đồ thị/trọng số, ghi thời điểm và giả định |

## 8. Bài tập tự luyện

Hãy giải các câu sau trước khi xem phần tự đối chiếu.

### Bài 1 — Kiểm tra mê cung

Với mê cung tại mục 3:

a. Điểm đầu và điểm đích có tọa độ nào?

b. Đường đi tối ưu mà bài đã tìm có bao nhiêu **trạng thái** và bao nhiêu **bước**?

c. Nếu đổi ô `(3,4)` thành tường, còn đường từ S đến G không? Giải thích theo các kết nối còn lại.

d. Nếu mọi ô bình thường có chi phí 1 nhưng một số ô có chi phí 5, BFS còn bảo đảm tối ưu tổng chi phí không? Nên dùng cách nào khi mọi chi phí không âm?

### Bài 2 — Thay đổi đồ thị

Trong đồ thị ở mục 4, thay trọng số cạnh `A → B` từ **2** thành **5 phút**; giữ nguyên các cạnh khác. Hãy tính tổng chi phí các đường đi `S → A → G`, `S → B → G` và `S → A → B → G`. Đường nào rẻ nhất? Vì sao đường ít cạnh nhất không nhất thiết có chi phí thấp nhất?

### Bài 3 — Bài toán chuyển trạng thái

a. Từ `(0,5)`, sau hành động rót từ bình 5 lít sang bình 3 lít, ta được trạng thái nào?

b. Từ `(2,5)`, khi rót từ bình 5 lít sang bình 3 lít, chỉ có bao nhiêu lít được chuyển? Trạng thái mới là gì?

c. Vì sao BFS trả lời “6 thao tác” mà không cần thử tất cả các chuỗi thao tác có độ dài tùy ý?

d. Giữ các thao tác đã nêu, dùng bình 2 lít và 4 lít để lấy đúng 3 lít có khả thi không? Giải thích.

### Bài 4 — Chọn thuật toán và mô hình

Một robot di chuyển trên sàn lưới có tường, mỗi bước trên ô thường tốn **1 giây**, bước trên ô trơn phải đi chậm tốn **4 giây**. Robot cần đến đích với **ít thời gian nhất**, và có thể biết vị trí đích:

1. Nên dùng BFS, Dijkstra hay A*? Nêu điều kiện cần.
2. Trạng thái có thể chỉ là tọa độ hay cần bổ sung yếu tố khác nếu chi phí thay đổi theo lượng pin?
3. Vì sao không thể tuyên bố mô hình đúng chỉ từ một trường hợp chạy ra đường đi?

### Gợi ý tự đối chiếu

**Bài 1.** a. `S=(1,1)`, `G=(2,7)`. b. **12 trạng thái**, **11 bước**. c. **Không còn đường**: ô `(3,4)` là cầu nối từ vùng bên trái tới vùng bên phải trong mê cung này. d. BFS chỉ tối ưu số bước; có thể dùng **Dijkstra** hoặc **A*** với heuristic phù hợp khi trọng số không âm.

**Bài 2.** `S → A → G`: `1+10=11` phút; `S → B → G`: `4+3=7` phút; `S → A → B → G`: `1+5+3=9` phút. Rẻ nhất là **`S → B → G`, 7 phút**. Có thể có nhiều đường hai cạnh với chi phí khác nhau; số cạnh không mô tả thời gian.

**Bài 3.** a. `(3,2)`. b. Chỉ chuyển **1 lít**, được `(3,4)` vì bình 3 lít đang có 2 lít. c. Không gian trạng thái hữu hạn; BFS xét theo số thao tác và ghi trạng thái đã phát hiện nên không phải lặp lại các chu trình. d. Không khả thi do lượng có thể đạt là bội số của `gcd(2,4)=2`, còn 3 không phải bội số của 2.

**Bài 4.** 1. **Dijkstra** khi trọng số không âm; **A*** nếu có heuristic không đánh giá quá cao chi phí còn lại và cài đặt tìm đường tối ưu đúng điều kiện. 2. Nếu lượng pin ảnh hưởng đến hành động hợp lệ hoặc chi phí tiếp theo, trạng thái cần bổ sung mức pin hoặc đại lượng tương ứng. 3. Phải kiểm tra nhiều ca: có/không có lời giải, đường bị chặn, chi phí khác nhau, ràng buộc pin, tính tối ưu và hiệu năng khi kích thước lưới tăng.

## Tổng kết

Tìm đường, giải mê cung và đong nước bằng hai bình là ba biểu hiện của **cùng một mô hình tìm kiếm**. Từ yêu cầu thực tế, hãy xác định trạng thái, hành động, điều kiện đích, chi phí và ràng buộc; sau đó chọn thuật toán phù hợp với mục tiêu. **BFS** tốt cho ít bước với chi phí đồng nhất; **Dijkstra** tối ưu tổng chi phí không âm; **A*** tận dụng heuristic phù hợp để hướng việc mở rộng về đích. Với bài toán chuyển trạng thái, điều cốt lõi là **sinh đúng các hành động hợp lệ** và tránh lặp trạng thái. Luôn kiểm tra lại đường đi, chi phí, trường hợp không có lời giải và các giả định của mô hình trước khi áp dụng kết quả vào hệ thống AI thực tế.
