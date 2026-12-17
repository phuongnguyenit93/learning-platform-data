# Mô hình hóa và giải bài toán tìm đường bằng nhiều chiến lược tìm kiếm

## Mục tiêu học tập

Trong chương **Dự án thực hành** của module **AI_MACHINE_LEARNING**, một yêu cầu như “tìm tuyến đường tốt nhất giữa hai địa điểm” cần được chuyển thành mô hình có trạng thái, hành động, chi phí và mục tiêu rõ ràng. Sau đó, ta chọn chiến lược tìm kiếm phù hợp với tiêu chí cần tối ưu.

Bài thực hành này xây dựng một mạng lưới giao thông nhỏ dưới dạng đồ thị có trọng số. Cùng một dữ liệu sẽ được giải bằng Breadth-First Search (BFS), Depth-First Search (DFS), Uniform Cost Search (UCS), Greedy Best-First Search và A*. Kết quả được so sánh theo đường đi, tổng thời gian di chuyển và số nút được mở rộng.

Sau bài học, bạn có thể:

1. Chuyển yêu cầu tìm đường thành bài toán tìm kiếm có trạng thái, hành động, trạng thái đầu, mục tiêu và chi phí.
2. Biểu diễn mạng lưới giao thông bằng đồ thị có trọng số.
3. Phân biệt chi phí cạnh với số cạnh và thứ tự ưu tiên mở rộng nút.
4. Triển khai BFS và DFS để tìm đường trong đồ thị.
5. Triển khai UCS để tìm đường có tổng chi phí nhỏ nhất.
6. Thiết kế heuristic từ tọa độ và giải thích điều kiện admissible, consistent.
7. Triển khai Greedy Best-First Search và A*.
8. Truy vết đường đi từ cấu trúc parent và tính lại chi phí đường đi.
9. So sánh thuật toán theo chất lượng nghiệm, số nút mở rộng và giả định đầu vào.
10. Nhận diện trường hợp không có đường đi, cạnh có chi phí không hợp lệ và ảnh hưởng của thứ tự láng giềng.
11. Mở rộng mô hình sang nhiều mục tiêu, điều kiện đường đi và chi phí thay đổi theo thời gian.
12. Viết báo cáo thực nghiệm có thể tái lập và nêu giới hạn của mô hình.

**Kết quả mong đợi:** Có một chương trình nhận điểm xuất phát và đích, chạy nhiều chiến lược tìm kiếm trên cùng đồ thị, trả về đường đi cùng chi phí, sau đó giải thích vì sao các thuật toán có thể chọn những tuyến khác nhau.

## 1. Bối cảnh dự án

### 1.1. Bài toán thực tế

Một đơn vị giao nhận có mạng lưới các điểm trung chuyển và tuyến đường nối giữa chúng. Khi nhận yêu cầu vận chuyển từ điểm xuất phát đến điểm giao hàng, hệ thống cần tìm tuyến phù hợp.

Trong phạm vi dự án, ta đơn giản hóa bài toán:

- Mỗi nút là một giao lộ hoặc điểm trung chuyển.
- Mỗi cạnh là một đoạn đường có thể đi qua.
- Trọng số cạnh là thời gian di chuyển ước tính, tính bằng phút.
- Mạng lưới là đồ thị vô hướng, tức mỗi đoạn đường có thể đi theo cả hai chiều với cùng chi phí.
- Thời gian trên mỗi cạnh không âm và cố định trong lần chạy.
- Chỉ có một điểm xuất phát và một điểm đích.
- Không xét tắc đường thay đổi theo thời gian, giới hạn tải trọng hoặc thời gian giao hàng trong phiên bản cơ sở.

Đây là mô hình học tập. Khi triển khai thực tế, cần kiểm tra hướng lưu thông, đường một chiều, giờ cấm, dữ liệu giao thông, phương tiện và các ràng buộc vận hành.

### 1.2. Mục tiêu cần tối ưu

Yêu cầu “tìm đường” có thể mang nhiều ý nghĩa:

- Ít đoạn đường nhất.
- Thời gian di chuyển nhỏ nhất.
- Quãng đường ngắn nhất.
- Chi phí nhiên liệu thấp nhất.
- Tuyến ít rủi ro hoặc ít điểm dừng nhất.

Trong dự án này, mục tiêu chính là **tối thiểu hóa tổng thời gian di chuyển**:

\[
C(P)=\sum_{(u,v)\in P} c(u,v),
\]

trong đó \(P\) là một đường đi và \(c(u,v)\) là thời gian đi từ nút \(u\) đến nút \(v\).

Không được nhầm “ít cạnh nhất” với “ít thời gian nhất”. Một tuyến có hai đoạn đường dài có thể mất nhiều thời gian hơn tuyến có ba đoạn ngắn.

### 1.3. Câu hỏi thực nghiệm

Ta sẽ trả lời các câu hỏi:

1. BFS có tìm được đường có tổng thời gian nhỏ nhất không?
2. DFS phụ thuộc thế nào vào thứ tự duyệt láng giềng?
3. UCS dùng chi phí tích lũy để chọn nút ra sao?
4. Greedy Best-First Search chọn nút gần đích theo heuristic có luôn tìm được đường tốt nhất không?
5. A* kết hợp chi phí đã đi và chi phí ước lượng còn lại như thế nào?
6. Heuristic nào giúp A* tối ưu mà không đánh giá quá thấp chi phí còn lại?
7. Khi mạng lưới lớn hơn, số nút mở rộng có thay đổi thế nào?

## 2. Mô hình hóa thành bài toán tìm kiếm

### 2.1. Trạng thái

Một trạng thái là vị trí hiện tại của phương tiện trong mạng lưới:

\[
s \in V,
\]

với \(V\) là tập các nút giao hoặc điểm trung chuyển.

Ví dụ, trạng thái A có nghĩa phương tiện đang ở nút A. Trong mô hình cơ sở, trạng thái chỉ cần lưu vị trí vì chi phí và hành động phụ thuộc vào nút hiện tại.

Nếu bài toán có thêm lượng nhiên liệu, thời gian, tải trọng hoặc số lần giao hàng, trạng thái phải mở rộng để chứa những biến đó. Hai lần đến cùng một nút nhưng với lượng nhiên liệu khác nhau có thể là hai trạng thái khác nhau.

### 2.2. Hành động

Tại nút \(u\), hành động là đi đến một nút \(v\) được nối với \(u\) bằng cạnh hợp lệ:

\[
A(u)=\{v \mid (u,v)\in E\}.
\]

### 2.3. Trạng thái đầu và trạng thái đích

Trong ví dụ:

- Trạng thái đầu: S.
- Trạng thái đích: G.

Điều kiện kết thúc là khi thuật toán lấy trạng thái đích ra khỏi frontier theo đúng quy tắc của thuật toán, hoặc xác nhận rằng không còn trạng thái nào có thể mở rộng.

### 2.4. Mô hình chuyển trạng thái

Hàm chuyển trạng thái trả về nút kế tiếp và chi phí đi qua cạnh:

\[
T(u,v)=c(u,v).
\]

Với đồ thị vô hướng, nếu có cạnh S-A thì có thể đi từ S đến A và từ A về S với cùng trọng số trong mô hình này.

### 2.5. Goal test

Goal test kiểm tra:

\[
Goal(u)=
\begin{cases}
True & \text{nếu } u=G,\\
False & \text{nếu ngược lại.}
\end{cases}
\]

### 2.6. Path cost

Chi phí đường đi là tổng trọng số các cạnh đã đi. Chi phí này khác với:

- Số nút đã thăm.
- Số nút được mở rộng.
- Độ sâu của nút.
- Giá trị heuristic.

Khi so sánh thuật toán tối ưu, phải tính tổng chi phí trên cùng một đồ thị và cùng đơn vị.

## 3. Dữ liệu mạng lưới giao thông

### 3.1. Danh sách nút và tọa độ

Ta dùng sáu nút minh họa:

| Nút | Tọa độ (km) | Vai trò |
| --- | ---: | --- |
| S | (0, 0) | Điểm xuất phát |
| A | (1, 0) | Giao lộ phía tây |
| B | (3, 2) | Giao lộ phía bắc |
| C | (4, 2) | Điểm trung chuyển |
| D | (3, 0) | Giao lộ phía nam |
| G | (6, 2) | Điểm đích |

Tọa độ chỉ phục vụ minh họa heuristic đường thẳng. Không xem đây là bản đồ địa lý thật.

### 3.2. Các cạnh và thời gian di chuyển

| Từ | Đến | Thời gian (phút) |
| --- | --- | ---: |
| S | A | 1 |
| S | B | 9 |
| S | D | 9 |
| A | C | 5 |
| B | C | 1 |
| C | G | 2 |
| D | G | 9 |

Mạng lưới có ba tuyến tiêu biểu:

- S → A → C → G: 3 cạnh, tổng 8 phút.
- S → B → C → G: 3 cạnh, tổng 12 phút.
- S → D → G: 2 cạnh, tổng 18 phút.

Tuyến có ít cạnh nhất là S → D → G, nhưng tuyến có thời gian nhỏ nhất là S → A → C → G.

### 3.3. Sơ đồ đồ thị

~~~text
                    B --------1-------- C --------2-------- G
                   /                    |                   /
                  9                     5                  9
                 /                      |                 /
                S --------1-------- A --+                D
                 \                                       /
                  \----------------9--------------------/
~~~

Các số trên cạnh là thời gian di chuyển tính bằng phút. Đồ thị trong code sẽ là nguồn dữ liệu chuẩn; sơ đồ chỉ giúp hình dung cấu trúc.

### 3.4. Giả định cho heuristic

Tọa độ tính bằng km. Ta giả định thời gian di chuyển trên đường không nhanh hơn mức 1 km/phút, tương đương 60 km/h. Khi đó, khoảng cách đường thẳng từ một nút đến đích chia cho 1 km/phút là một cận dưới của thời gian đi thực tế.

Heuristic:

\[
h(n)=
\frac{\sqrt{(x_n-x_G)^2+(y_n-y_G)^2}}
{1\text{ km/phút}}.
\]

Ví dụ:

\[
h(C)=\frac{\sqrt{(4-6)^2+(2-2)^2}}{1}=2
\text{ phút}.
\]

Vì mọi cạnh trong dữ liệu có thời gian ít nhất bằng khoảng cách thẳng giữa hai đầu mút theo giả định tốc độ trên, heuristic này không đánh giá cao hơn chi phí thực tế còn lại. Do đó, nó admissible.

Đồng thời, bất đẳng thức tam giác cho ta:

\[
h(u)\leq c(u,v)+h(v),
\]

nên heuristic này cũng consistent trên đồ thị đã định nghĩa.

Nếu thời gian cạnh thay đổi hoặc có đoạn đường cho phép tốc độ lớn hơn giả định, cần kiểm tra lại heuristic trước khi dùng A*.

## 4. Chuẩn bị dữ liệu và kiểm tra đầu vào

### 4.1. Biểu diễn bằng adjacency list

Adjacency list lưu các láng giềng của từng nút. Mỗi phần tử là một cặp neighbor và cost.

Cách biểu diễn này phù hợp với đồ thị thưa, nơi mỗi nút chỉ nối với một số ít nút khác.

~~~python
GRAPH = {
    "S": [("A", 1), ("B", 9), ("D", 9)],
    "A": [("S", 1), ("C", 5)],
    "B": [("S", 9), ("C", 1)],
    "C": [("A", 5), ("B", 1), ("G", 2)],
    "D": [("S", 9), ("G", 9)],
    "G": [("C", 2), ("D", 9)],
}

COORDINATES = {
    "S": (0.0, 0.0),
    "A": (1.0, 0.0),
    "B": (3.0, 2.0),
    "C": (4.0, 2.0),
    "D": (3.0, 0.0),
    "G": (6.0, 2.0),
}

START = "S"
GOAL = "G"
~~~

Thứ tự láng giềng được giữ cố định để kết quả BFS và DFS có thể tái lập. Thay thứ tự này có thể làm DFS tìm ra đường khác, dù đồ thị và chi phí không đổi.

### 4.2. Kiểm tra cấu trúc đồ thị

Một số lỗi dữ liệu cần phát hiện trước khi chạy:

- Nút được tham chiếu nhưng không tồn tại.
- Trọng số âm hoặc không phải số.
- Cạnh vô hướng chỉ được khai báo một chiều.
- Tọa độ bị thiếu.
- Tên nút trùng hoặc sai chính tả.
- Cạnh có chi phí không hữu hạn.

UCS và A* trong bài này giả định chi phí cạnh không âm. Nếu có cạnh âm, các thuật toán này không còn bảo đảm tính tối ưu theo cách triển khai thông thường.

~~~python
import math

def validate_graph(graph, coordinates):
    if not graph:
        raise ValueError("Graph must not be empty")

    if set(graph) != set(coordinates):
        raise ValueError("Every graph node needs one coordinate")

    for node, neighbors in graph.items():
        for neighbor, cost in neighbors:
            if neighbor not in graph:
                raise ValueError(
                    "Unknown neighbor {} from {}".format(neighbor, node)
                )

            if not isinstance(cost, (int, float)):
                raise TypeError("Edge cost must be numeric")

            if not math.isfinite(cost) or cost < 0:
                raise ValueError("Edge cost must be finite and non-negative")

            reverse_edges = dict(graph[neighbor])
            if node not in reverse_edges:
                raise ValueError(
                    "Missing reverse edge {} -> {}".format(neighbor, node)
                )

            if not math.isclose(
                float(reverse_edges[node]),
                float(cost),
            ):
                raise ValueError("Undirected edge costs must match")


validate_graph(GRAPH, COORDINATES)
~~~

Hàm kiểm tra trên phù hợp với đồ thị vô hướng đơn giản, không có nhiều cạnh song song giữa cùng hai nút. Nếu dùng đồ thị có hướng, bỏ kiểm tra cạnh ngược và mô tả rõ chiều đi.

## 5. Xây dựng hàm dùng chung

### 5.1. Tái dựng đường đi

Trong quá trình tìm kiếm, thuật toán lưu parent của mỗi nút. Khi tìm thấy đích, lần ngược từ đích về nút đầu để khôi phục đường đi.

~~~python
def reconstruct_path(parent, goal):
    if goal not in parent:
        return None

    path = []
    current = goal

    while current is not None:
        path.append(current)
        current = parent[current]

    path.reverse()
    return path


def calculate_path_cost(graph, path):
    if path is None:
        return math.inf

    total = 0.0

    for source, target in zip(path, path[1:]):
        edge_costs = dict(graph[source])

        if target not in edge_costs:
            raise ValueError(
                "Path contains a missing edge: {} -> {}".format(
                    source, target
                )
            )

        total += edge_costs[target]

    return total
~~~

Không nên chỉ tin vào biến cost nội bộ của thuật toán khi làm báo cáo. Tính lại chi phí từ đường đi cuối cùng là một cách kiểm tra độc lập để phát hiện lỗi truy vết parent.

### 5.2. Số nút được mở rộng

Trong dự án này, một nút được tính là expanded khi nó được lấy ra khỏi frontier và thuật toán kiểm tra mục tiêu rồi xét các láng giềng của nó. Nút đích cũng được tính là expanded nếu được lấy ra trước khi dừng.

Một nút chỉ được sinh hoặc đưa vào frontier nhưng chưa được lấy ra không tính là expanded.

Cần giữ định nghĩa này nhất quán khi so sánh các thuật toán.

## 6. Breadth-First Search (BFS)

### 6.1. Nguyên lý

BFS duyệt đồ thị theo từng lớp độ sâu:
- Đầu tiên là nút xuất phát.
- Sau đó là tất cả nút cách một cạnh.
- Tiếp theo là các nút cách hai cạnh.
- Tiếp tục cho đến khi gặp đích.

BFS dùng queue theo nguyên tắc FIFO: nút được đưa vào trước sẽ được lấy ra trước.

BFS phù hợp khi mọi cạnh có chi phí như nhau hoặc mục tiêu là tìm đường có ít cạnh nhất. Với trọng số khác nhau, BFS không bảo đảm tổng chi phí nhỏ nhất.

### 6.2. Cài đặt BFS

~~~python
from collections import deque

def breadth_first_search(graph, start, goal):
    frontier = deque([start])
    parent = {start: None}
    expanded = []

    while frontier:
        current = frontier.popleft()
        expanded.append(current)

        if current == goal:
            path = reconstruct_path(parent, goal)
            return {
                "path": path,
                "cost": calculate_path_cost(graph, path),
                "expanded": expanded,
            }

        for neighbor, _ in graph[current]:
            if neighbor not in parent:
                parent[neighbor] = current
                frontier.append(neighbor)

    return {
        "path": None,
        "cost": math.inf,
        "expanded": expanded,
    }
~~~

parent đồng thời đóng vai trò tập đã phát hiện. Ta đánh dấu nút ngay khi đưa vào queue để tránh thêm cùng một nút nhiều lần.

### 6.3. Kết quả dự kiến

Do BFS ưu tiên số cạnh, nó sẽ chọn tuyến hai cạnh:

S → D → G

Tổng thời gian là 18 phút. Tuyến này ít cạnh hơn nhưng tốn thời gian hơn tuyến ba cạnh S → A → C → G.

Đây không phải lỗi của BFS. Nó đang giải đúng mục tiêu “ít cạnh nhất”, trong khi dự án muốn tối thiểu hóa thời gian.

## 7. Depth-First Search (DFS)

### 7.1. Nguyên lý

DFS đi sâu theo một nhánh trước. Khi không thể đi tiếp, thuật toán quay lui để thử nhánh khác.

DFS dùng stack theo nguyên tắc LIFO: nút được đưa vào sau sẽ được lấy ra trước.

DFS có thể tìm thấy một đường đi nhanh mà không cần đánh giá chi phí toàn tuyến. Tuy nhiên, kết quả phụ thuộc thứ tự láng giềng và không bảo đảm đường đi ngắn nhất hoặc rẻ nhất.

### 7.2. Cài đặt DFS

~~~python
def depth_first_search(graph, start, goal):
    frontier = [start]
    parent = {start: None}
    expanded = []

    while frontier:
        current = frontier.pop()
        expanded.append(current)

        if current == goal:
            path = reconstruct_path(parent, goal)
            return {
                "path": path,
                "cost": calculate_path_cost(graph, path),
                "expanded": expanded,
            }

        # Reverse insertion preserves the listed order when popping.
        for neighbor, _ in reversed(graph[current]):
            if neighbor not in parent:
                parent[neighbor] = current
                frontier.append(neighbor)

    return {
        "path": None,
        "cost": math.inf,
        "expanded": expanded,
    }
~~~

Trong dữ liệu đã khai báo, DFS đi theo nhánh S → A → C → G và tình cờ tìm được tuyến có chi phí 8 phút.

Nếu đổi thứ tự láng giềng của S, DFS có thể đi sang D hoặc B trước và tìm một đường khác. Vì vậy, không được kết luận DFS luôn tìm ra tuyến 8 phút từ ví dụ này.

## 8. Uniform Cost Search (UCS)

### 8.1. Nguyên lý

UCS mở rộng nút có chi phí tích lũy nhỏ nhất từ điểm đầu:

\[
g(n)=\text{chi phí từ }S\text{ đến }n.
\]

UCS dùng priority queue. Nút có \(g(n)\) thấp nhất được lấy ra trước.

Với chi phí cạnh không âm, khi UCS lấy nút đích ra khỏi frontier, đường đi tìm được có tổng chi phí nhỏ nhất.

UCS là nền tảng để hiểu Dijkstra trên đồ thị có trọng số không âm. Trong bài toán tìm đường một cặp điểm, UCS không cần heuristic.

### 8.2. Cài đặt UCS

Ta dùng một hàm tìm kiếm weighted chung cho UCS, Greedy và A*. Cấu trúc chung quản lý:
- g_score: chi phí tốt nhất đã biết từ start.
- parent: nút trước trên đường đi tốt nhất đã biết.
- frontier: priority queue.
- closed: các nút đã mở rộng.
- expanded: thứ tự mở rộng để phân tích.

~~~python
from heapq import heappush, heappop
from itertools import count

def weighted_best_first_search(
    graph,
    start,
    goal,
    priority_mode,
    heuristic,
):
    tie_breaker = count()
    frontier = []

    g_score = {start: 0.0}
    parent = {start: None}
    closed = set()
    expanded = []

    def priority(node, path_cost):
        if priority_mode == "ucs":
            return path_cost
        if priority_mode == "greedy":
            return heuristic(node)
        if priority_mode == "astar":
            return path_cost + heuristic(node)
        raise ValueError("Unknown priority mode")

    heappush(
        frontier,
        (priority(start, 0.0), next(tie_breaker), start, 0.0),
    )

    while frontier:
        _, _, current, queued_g = heappop(frontier)

        # Ignore entries superseded by a better path.
        if queued_g != g_score.get(current):
            continue

        if current in closed:
            continue

        closed.add(current)
        expanded.append(current)

        if current == goal:
            path = reconstruct_path(parent, goal)
            return {
                "path": path,
                "cost": calculate_path_cost(graph, path),
                "expanded": expanded,
            }

        for neighbor, edge_cost in graph[current]:
            candidate_g = queued_g + edge_cost

            if candidate_g < g_score.get(neighbor, math.inf):
                g_score[neighbor] = candidate_g
                parent[neighbor] = current

                # Reopen a node if a better path is found.
                closed.discard(neighbor)

                heappush(
                    frontier,
                    (
                        priority(neighbor, candidate_g),
                        next(tie_breaker),
                        neighbor,
                        candidate_g,
                    ),
                )

    return {
        "path": None,
        "cost": math.inf,
        "expanded": expanded,
    }


def uniform_cost_search(graph, start, goal):
    return weighted_best_first_search(
        graph,
        start,
        goal,
        priority_mode="ucs",
        heuristic=lambda node: 0.0,
    )
~~~

Việc bỏ qua một entry cũ trong priority queue là cần thiết: cùng một nút có thể được đưa vào queue nhiều lần khi tìm thấy đường đi tốt hơn. queued_g giúp nhận biết entry nào đã lỗi thời.

### 8.3. Kết quả dự kiến

UCS ưu tiên chi phí đã đi. Nó tìm được:

S → A → C → G

Tổng thời gian: 8 phút.

UCS bảo đảm tối ưu với chi phí cạnh không âm. Nhược điểm là khi không có heuristic, nó có thể mở rộng nhiều nút ở các vùng không hướng về đích.

## 9. Heuristic cho tìm kiếm có thông tin

### 9.1. Heuristic là gì?

Heuristic \(h(n)\) ước lượng chi phí còn lại từ nút hiện tại đến đích. Nó giúp thuật toán ưu tiên các nút có vẻ gần mục tiêu hơn.

Heuristic không phải chi phí đã đi. Nó cũng không nhất thiết là chi phí thực tế còn lại.

Trong dự án này, ta dùng khoảng cách Euclid từ tọa độ nút đến tọa độ G, chia cho tốc độ tối đa giả định 1 km/phút.

~~~python
import math

MAX_SPEED_KM_PER_MIN = 1.0

def heuristic(node, goal=GOAL):
    x1, y1 = COORDINATES[node]
    x2, y2 = COORDINATES[goal]

    straight_line_km = math.hypot(x2 - x1, y2 - y1)

    return straight_line_km / MAX_SPEED_KM_PER_MIN
~~~

### 9.2. Admissible heuristic

Heuristic admissible nếu không bao giờ đánh giá cao hơn chi phí thực tế tối ưu còn lại:

\[
0\leq h(n)\leq h^*(n),
\]

với \(h^*(n)\) là chi phí nhỏ nhất thật sự từ \(n\) đến đích.

Vì khoảng cách đường thẳng không lớn hơn quãng đường di chuyển trên mạng lưới, và giả định tốc độ tối đa được dùng để đổi khoảng cách thành thời gian, heuristic trong ví dụ là cận dưới.

### 9.3. Consistent heuristic

Heuristic consistent nếu với mọi cạnh từ \(u\) đến \(v\):

\[
h(u)\leq c(u,v)+h(v).
\]

Điều kiện này bảo đảm giá trị ước lượng không giảm quá mức khi đi qua một cạnh. Với heuristic consistent, A* graph search có thể đóng nút mà không cần mở lại nó.

Code weighted search phía trên vẫn hỗ trợ reopen node nếu phát hiện đường đi tốt hơn. Điều đó hữu ích khi dùng heuristic admissible nhưng không consistent.

### 9.4. Kiểm tra heuristic trên đồ thị

~~~python
def validate_heuristic_consistency(graph, h):
    for source, neighbors in graph.items():
        for target, edge_cost in neighbors:
            if h(source) > edge_cost + h(target) + 1e-9:
                raise ValueError(
                    "Inconsistent heuristic on {} -> {}".format(
                        source, target
                    )
                )


validate_heuristic_consistency(
    GRAPH,
    lambda node: heuristic(node, GOAL),
)
~~~

Đây là kiểm tra trên các cạnh hiện có. Nó không chứng minh giả định heuristic đúng cho một mạng lưới khác hoặc cho dữ liệu giao thông thay đổi theo thời gian.

## 10. Greedy Best-First Search

### 10.1. Nguyên lý

Greedy Best-First Search ưu tiên nút có heuristic nhỏ nhất:

\[
f(n)=h(n).
\]

Nó chỉ quan tâm ước lượng còn lại, không xét chi phí đã đi \(g(n)\) khi quyết định thứ tự mở rộng.

Greedy có thể đến đích nhanh với ít nút mở rộng, nhưng không bảo đảm tìm đường có tổng chi phí nhỏ nhất. Một nút rất gần đích theo đường thẳng có thể được nối bằng một tuyến đường vòng hoặc đắt đỏ.

### 10.2. Cài đặt

~~~python
def greedy_best_first_search(graph, start, goal):
    return weighted_best_first_search(
        graph,
        start,
        goal,
        priority_mode="greedy",
        heuristic=lambda node: heuristic(node, goal),
    )
~~~

### 10.3. Kết quả dự kiến

Tại S:
- h(A) xấp xỉ 5,39 phút.
- h(B) bằng 3 phút.
- h(D) xấp xỉ 3,61 phút.

Greedy chọn B vì B có heuristic nhỏ nhất. Sau đó nó đi qua C và đến G:

S → B → C → G

Tổng thời gian: 12 phút.

Greedy mở rộng ít nút trong ví dụ này nhưng chi phí đường đi cao hơn UCS và A*. Đây là ví dụ rõ ràng về việc “đến gần đích theo heuristic” không đồng nghĩa với “tối ưu tổng chi phí”.

## 11. A* Search

### 11.1. Hàm đánh giá

A* kết hợp chi phí đã đi và chi phí ước lượng còn lại:

\[
f(n)=g(n)+h(n).
\]

Trong đó:
- g(n): chi phí thực tế từ điểm đầu đến nút n.
- h(n): chi phí ước lượng từ n đến đích.
- f(n): tổng chi phí ước lượng của một đường đi qua n.

A* chọn nút có f(n) nhỏ nhất.

### 11.2. Cài đặt

~~~python
def a_star_search(graph, start, goal):
    return weighted_best_first_search(
        graph,
        start,
        goal,
        priority_mode="astar",
        heuristic=lambda node: heuristic(node, goal),
    )
~~~

### 11.3. Diễn giải lượt mở rộng đầu tiên

Tại S, A* tính:

| Nút | \(g(n)\) | \(h(n)\) | \(f(n)=g+h\) |
| --- | ---: | ---: | ---: |
| A | 1.00 | 5.39 | 6.39 |
| B | 9.00 | 3.00 | 12.00 |
| D | 9.00 | 3.61 | 12.61 |

A* chọn A vì có f nhỏ nhất. Từ A, nó đến C với g(C)=6 và h(C)=2, nên f(C)=8. Sau đó, đường đến G có tổng chi phí 8 phút.

### 11.4. Điều kiện bảo đảm tối ưu

Với chi phí cạnh không âm và heuristic admissible, A* tree search có thể tìm nghiệm tối ưu. Với graph search, cần xử lý trạng thái đã đóng phù hợp; heuristic consistent là điều kiện quen thuộc để không cần reopen. Cài đặt trong bài có cơ chế reopen nếu tìm thấy đường đi tốt hơn.

Nếu dùng heuristic bằng 0:

\[
h(n)=0,
\]

A* trở thành UCS. Điều này cho thấy UCS là trường hợp đặc biệt của A* không dùng thông tin ước lượng.

## 12. Chạy tất cả chiến lược trên cùng dữ liệu

### 12.1. Hàm chạy thực nghiệm

~~~python
def run_all_searches(graph, start, goal):
    results = {
        "BFS": breadth_first_search(graph, start, goal),
        "DFS": depth_first_search(graph, start, goal),
        "UCS": uniform_cost_search(graph, start, goal),
        "Greedy": greedy_best_first_search(graph, start, goal),
        "A*": a_star_search(graph, start, goal),
    }

    for name, result in results.items():
        path = result["path"]
        path_text = " -> ".join(path) if path else "No path"

        print(
            "{} | path={} | cost={:.1f} min | expanded={}".format(
                name,
                path_text,
                result["cost"],
                len(result["expanded"]),
            )
        )

    return results


results = run_all_searches(GRAPH, START, GOAL)
~~~

### 12.2. Kết quả mong đợi

Với đúng thứ tự láng giềng trong dữ liệu đã khai báo, kết quả dự kiến:

| Thuật toán | Đường đi | Tổng thời gian | Nút mở rộng |
| --- | --- | ---: | ---: |
| BFS | S → D → G | 18 phút | 6 |
| DFS | S → A → C → G | 8 phút | 4 |
| UCS | S → A → C → G | 8 phút | 5 |
| Greedy | S → B → C → G | 12 phút | 4 |
| A* | S → A → C → G | 8 phút | 4 |

Số nút mở rộng phụ thuộc vào quy ước đếm và thứ tự láng giềng. Bảng dùng quy ước ở mục 5.2, tính cả nút đích khi được lấy ra khỏi frontier.

DFS tìm được đường tốt trong dữ liệu cụ thể do thứ tự láng giềng. Điều này không tạo ra bảo đảm tối ưu cho DFS.

### 12.3. Nhận xét

- BFS tìm tuyến ít cạnh nhất, không phải tuyến ít thời gian nhất.
- DFS tìm được một đường theo thứ tự duyệt; không có bảo đảm tối ưu.
- UCS tìm đường có tổng chi phí nhỏ nhất, nhưng không tận dụng heuristic.
- Greedy mở rộng ít nút trong ví dụ, nhưng chọn tuyến tốn thời gian hơn.
- A* tận dụng heuristic để hướng tìm kiếm và vẫn tìm được tuyến tối ưu trong các điều kiện đã nêu.

Không nên so sánh hiệu quả chỉ bằng số nút mở rộng. Cần xem đồng thời chất lượng nghiệm, thời gian chạy, bộ nhớ và yêu cầu bảo đảm tối ưu.

## 13. Kiểm tra kết quả và tính đúng đắn

### 13.1. Kiểm tra đường đi hợp lệ

Một đường đi hợp lệ phải:
- Bắt đầu tại start.
- Kết thúc tại goal.
- Mỗi cặp nút liên tiếp có cạnh trong graph.
- Tổng chi phí bằng tổng trọng số các cạnh.
- Không chứa nút ngoài graph.

~~~python
def validate_result(graph, start, goal, result):
    path = result["path"]

    if path is None:
        return result["cost"] == math.inf

    if not path or path[0] != start or path[-1] != goal:
        return False

    recalculated_cost = calculate_path_cost(graph, path)

    return math.isclose(
        recalculated_cost,
        result["cost"],
        rel_tol=1e-9,
        abs_tol=1e-9,
    )


for algorithm_name, result in results.items():
    assert validate_result(
        GRAPH,
        START,
        GOAL,
        result,
    ), "Invalid result from {}".format(algorithm_name)
~~~

### 13.2. Kiểm tra các thuật toán cần tối ưu

Trên đồ thị có chi phí không âm:
- UCS phải tìm được chi phí tối ưu.
- A* phải tìm được chi phí tối ưu khi heuristic thỏa điều kiện tương ứng.

Trong ví dụ, chi phí tối ưu là 8 phút. Ta có thể so sánh UCS và A* với nhau:

~~~python
optimal_cost = results["UCS"]["cost"]

assert math.isclose(
    results["A*"]["cost"],
    optimal_cost,
)

assert math.isclose(
    results["UCS"]["cost"],
    8.0,
)
~~~

Không dùng kết quả DFS hoặc Greedy làm đáp án chuẩn tối ưu. Chúng có thể tình cờ tìm được đường tốt trên một thứ tự dữ liệu cụ thể.

### 13.3. Kiểm tra trường hợp không có đường đi

Một thuật toán cần trả về path là None và cost là vô cực nếu không thể đến đích. Không được trả một đường đi dở dang như thể đã tìm thấy nghiệm.

Có thể kiểm tra bằng cách chạy trên một đồ thị chỉ có một thành phần không chứa goal. Trong hệ thống thực, nên phân biệt:
- Không có đường đi theo topology hiện tại.
- Dữ liệu bản đồ bị thiếu.
- Một đoạn đường đang bị khóa.
- Hệ thống tìm kiếm bị giới hạn ngân sách và chưa tìm thấy nghiệm.

“Chưa tìm thấy” không phải lúc nào cũng có nghĩa “không tồn tại”.

## 14. Thiết kế thí nghiệm so sánh

### 14.1. Biến cần giữ cố định

Để so sánh công bằng, giữ cố định:
- Đồ thị và trọng số.
- Điểm xuất phát và đích.
- Đơn vị chi phí.
- Thứ tự láng giềng.
- Quy tắc tính nút mở rộng.
- Điều kiện dừng.
- Phần cứng và môi trường chạy nếu đo thời gian thực.

Chỉ thay đổi chiến lược tìm kiếm.

### 14.2. Các metric nên ghi

| Metric | Ý nghĩa |
| --- | --- |
| Path | Chuỗi nút được chọn |
| Path cost | Tổng thời gian hoặc chi phí |
| Path length | Số cạnh trên đường đi |
| Expanded nodes | Số nút đã mở rộng |
| Generated nodes | Số nút được sinh hoặc đưa vào frontier |
| Runtime | Thời gian chạy |
| Peak memory | Bộ nhớ cực đại |
| Optimality gap | Chênh lệch so với chi phí tối ưu tham chiếu |

Optimality gap có thể tính:

\[
Gap=
\frac{C_{\text{found}}-C_{\text{optimal}}}
{C_{\text{optimal}}}\times100\%.
\]

Nếu chi phí tối ưu là 8 phút:
- Greedy có gap 50%.
- BFS có gap 125%.
- UCS và A* có gap 0%.

Đây là tỷ lệ so sánh chất lượng đường đi, không phải tỷ lệ giảm thời gian thực tế khi triển khai.

### 14.3. Phân biệt runtime và expanded nodes

Một thuật toán mở rộng ít nút chưa chắc chạy nhanh hơn trong mọi trường hợp. Runtime còn phụ thuộc:
- Chi phí tính heuristic.
- Chi phí thao tác priority queue.
- Cấu trúc dữ liệu.
- Kích thước graph.
- Cache và môi trường phần cứng.

Expanded nodes là metric giải thích hành vi tìm kiếm. Runtime là metric vận hành. Nên báo cáo cả hai khi có ý nghĩa.

### 14.4. Thực nghiệm trên nhiều cặp điểm

Một cặp start/goal có thể thiên lệch cho một thuật toán. Nên thử nhiều cặp:
- Cùng khu vực.
- Khác khu vực.
- Đích gần và đích xa.
- Nút có nhiều nhánh.
- Nút ở cụt đường.
- Trường hợp không có đường đi.

Với mỗi cặp, so sánh cost và số nút mở rộng. Nếu có nhiều trường hợp, báo cáo trung bình, trung vị và phân phối thay vì chỉ một kết quả đẹp.

## 15. Mở rộng dự án

### 15.1. Đường một chiều

Nếu có đường một chiều, dùng đồ thị có hướng. Không tự thêm cạnh ngược. Cần sửa validation để không yêu cầu cạnh hai chiều.

### 15.2. Đường bị đóng

Khi một cạnh bị đóng, loại cạnh đó khỏi graph hoặc đánh dấu không thể đi. Sau đó chạy tìm kiếm lại. Không nên dùng một chi phí tùy tiện cực lớn nếu trạng thái thực tế là không thể đi qua, trừ khi policy định nghĩa rõ.

### 15.3. Nhiều tiêu chí

Một tuyến có thể đồng thời có:
- Thời gian.
- Khoảng cách.
- Phí cầu đường.
- Mức tiêu thụ nhiên liệu.
- Rủi ro.

Có thể:
- Chọn một mục tiêu chính và chuyển mục tiêu khác thành constraint.
- Dùng weighted sum sau khi chuẩn hóa đơn vị.
- Tìm các nghiệm Pareto nếu cần phân tích đánh đổi.

Không cộng trực tiếp phút, km và tiền nếu chưa có quy tắc quy đổi có ý nghĩa.

### 15.4. Chi phí thay đổi theo thời gian

Nếu thời gian đi qua cạnh phụ thuộc thời điểm đến nút, trạng thái cần chứa thời gian hiện tại. Chi phí chuyển trạng thái khi đó phụ thuộc cả nút và thời gian:

\[
T((u,t),v)=(v,t+c(u,v,t)).
\]

Nếu có tắc đường, lịch xe hoặc giờ mở cổng, mô hình tĩnh của dự án cơ sở không còn đủ. Cần dữ liệu và thuật toán phù hợp với time-dependent routing.

### 15.5. Ràng buộc phương tiện

Nếu xe có giới hạn tải trọng hoặc nhiên liệu, trạng thái cần thêm các biến:
- Nút hiện tại.
- Tải còn lại.
- Nhiên liệu còn lại.
- Thời gian.
- Các điểm giao đã hoàn thành.

Không thể chỉ dùng node ID nếu hai lần đến cùng nút có điều kiện tài nguyên khác nhau.

### 15.6. Tối ưu heuristic

Heuristic tốt có thể giảm số nút mở rộng nhưng vẫn phải giữ điều kiện cần thiết cho bảo đảm tối ưu.

Các lựa chọn:
- Khoảng cách Euclid.
- Khoảng cách Manhattan trên lưới vuông.
- Khoảng cách đường thẳng chia tốc độ tối đa.
- Heuristic từ một bài toán nới lỏng có lời giải tối ưu dễ tính hơn.

Không dùng khoảng cách thẳng như một cận dưới nếu chi phí cạnh không còn tỷ lệ phù hợp với khoảng cách.

## 16. Độ phức tạp và giới hạn

### 16.1. BFS và DFS

Với đồ thị có V nút và E cạnh, BFS và DFS có thời gian:

\[
O(V+E).
\]

Bộ nhớ trong trường hợp tổng quát cũng có thể đến O(V) cho visited, parent và frontier.

BFS tìm đường ít cạnh nhất trong đồ thị không trọng số. DFS không bảo đảm tối ưu.

### 16.2. UCS

UCS thường dùng priority queue. Với cách triển khai heap nhị phân, độ phức tạp điển hình có thể biểu diễn là:

\[
O((V+E)\log V)
\]

cho đồ thị có trọng số không âm, với cách quản lý entry và cập nhật phù hợp. Một số triển khai dùng lazy duplicate entries có cận thực tế phụ thuộc số lần relaxation; vì vậy cần nêu rõ cấu trúc dữ liệu khi báo cáo.

### 16.3. Greedy và A*

Greedy và A* có thể mở rộng ít hoặc rất nhiều nút tùy heuristic và graph. Trong trường hợp xấu, A* vẫn có thể tiêu tốn bộ nhớ lớn do lưu frontier và parent.

Không có một công thức đơn giản bảo đảm A* luôn nhanh hơn UCS trên mọi graph. Heuristic yếu, chi phí tính heuristic cao hoặc graph có cấu trúc bất lợi có thể làm lợi ích giảm.

### 16.4. Giới hạn mô hình dự án

- Mạng lưới nhỏ, được xây dựng thủ công.
- Trọng số tĩnh và không âm.
- Đồ thị vô hướng.
- Không có dữ liệu tắc đường thực.
- Không có ràng buộc phương tiện.
- Heuristic dựa trên tọa độ giả định.
- Chưa đo runtime trên mạng lưới quy mô lớn.

Kết quả trong ví dụ chứng minh cách các chiến lược khác nhau hoạt động trên một dữ liệu kiểm soát, không chứng minh thuật toán nào luôn tốt nhất cho mọi hệ thống định tuyến.

## 17. Bài tập thực hành

### Bài 1. Thay đổi điểm đích

Giữ nguyên graph và thay GOAL thành D.

**Yêu cầu:** Chạy lại BFS, DFS, UCS, Greedy và A*. Ghi path, cost và expanded nodes.

**Tự đối chiếu:** Heuristic phải được tính theo đích mới. Không dùng lại khoảng cách đến G.

### Bài 2. Thêm một tuyến đường

Thêm nút E và các cạnh phù hợp để tạo một tuyến khác từ S đến G.

**Yêu cầu:** Tìm trọng số khiến tuyến qua E có chi phí nhỏ hơn 8 phút. Chạy lại UCS và A*.

**Tự đối chiếu:** Kiểm tra cạnh hai chiều, tọa độ và điều kiện admissible/consistent của heuristic mới.

### Bài 3. Thay thứ tự láng giềng

Đổi thứ tự các phần tử trong GRAPH["S"].

**Yêu cầu:** Quan sát kết quả DFS và BFS. Giải thích thuật toán nào có thể đổi đường đi do thứ tự duyệt.

**Tự đối chiếu:** DFS phụ thuộc rõ vào thứ tự láng giềng. BFS có thể chọn một đường khác khi nhiều đường có cùng số cạnh.

### Bài 4. Heuristic bằng 0

Đặt heuristic luôn trả về 0.

**Yêu cầu:** So sánh A* với UCS.

**Tự đối chiếu:** Khi h(n)=0, f(n)=g(n), do đó A* trở thành UCS.

### Bài 5. Heuristic quá lớn

Nhân heuristic với 3.

**Yêu cầu:** Chạy lại A* và so sánh đường đi. Kiểm tra điều kiện admissible.

**Tự đối chiếu:** Heuristic bị phóng đại có thể không còn admissible; A* có thể mất bảo đảm tối ưu.

### Bài 6. Cạnh bị đóng

Tạm thời loại cạnh A-C.

**Yêu cầu:** Chạy lại các thuật toán và ghi tuyến thay thế.

**Tự đối chiếu:** Không được giữ parent hoặc g_score từ lần chạy trước. Mỗi lần tìm kiếm phải khởi tạo trạng thái thuật toán mới.

### Bài 7. Đồ thị không liên thông

Loại các cạnh nối đến G.

**Yêu cầu:** Xác nhận các thuật toán trả path là None.

**Tự đối chiếu:** Không có đường đi phải được phân biệt với việc thuật toán dừng do hết ngân sách.

### Bài 8. Thêm trọng số nhiên liệu

Thêm một trường chi phí nhiên liệu cho mỗi cạnh.

**Yêu cầu:** Đề xuất cách chọn mục tiêu thời gian hoặc nhiên liệu và mô tả cách xử lý nếu cần cả hai.

**Tự đối chiếu:** Có thể tối ưu một mục tiêu và đặt mục tiêu còn lại thành constraint, hoặc xây dựng phân tích Pareto.

### Bài 9. Nhiều cặp điểm

Tạo danh sách ít nhất năm cặp start/goal.

**Yêu cầu:** Tính mean và median của expanded nodes cho từng thuật toán.

**Tự đối chiếu:** Dùng cùng danh sách cặp điểm và cùng quy ước đếm cho mọi thuật toán.

### Bài 10. Kiểm tra heuristic

Thay đổi tọa độ hoặc chi phí cạnh để tạo một cạnh có thời gian nhỏ hơn khoảng cách thẳng theo tốc độ giả định.

**Yêu cầu:** Chạy validate_heuristic_consistency và giải thích lỗi.

**Tự đối chiếu:** Cạnh đó có thể làm heuristic không consistent hoặc không admissible theo giả định đã chọn. Cần sửa mô hình hoặc thiết kế heuristic thấp hơn.

## 18. Checklist hoàn thành dự án

### Mô hình hóa

- [ ] Xác định rõ start và goal.
- [ ] Xác định trạng thái và hành động.
- [ ] Xác định graph có hướng hay vô hướng.
- [ ] Chọn một đơn vị chi phí thống nhất.
- [ ] Kiểm tra mọi trọng số không âm và hữu hạn.
- [ ] Kiểm tra các nút và cạnh hợp lệ.
- [ ] Nêu rõ các giả định và giới hạn của dữ liệu.

### Triển khai thuật toán

- [ ] BFS dùng queue FIFO.
- [ ] DFS dùng stack LIFO.
- [ ] UCS ưu tiên g(n).
- [ ] Greedy ưu tiên h(n).
- [ ] A* ưu tiên g(n)+h(n).
- [ ] Có parent để tái dựng đường đi.
- [ ] Bỏ qua entry cũ trong priority queue.
- [ ] Xử lý graph không có đường đến đích.
- [ ] Kiểm tra heuristic theo giả định.

### Thực nghiệm và báo cáo

- [ ] Chạy mọi thuật toán trên cùng graph.
- [ ] Giữ cố định thứ tự láng giềng.
- [ ] Tính lại path cost từ graph.
- [ ] Ghi số nút mở rộng theo định nghĩa thống nhất.
- [ ] Phân biệt path length và path cost.
- [ ] So sánh UCS và A* để kiểm tra tối ưu.
- [ ] Không kết luận DFS/Greedy tối ưu từ một ví dụ.
- [ ] Thử nhiều cặp start/goal.
- [ ] Ghi môi trường và dữ liệu để tái lập.
- [ ] Nêu giới hạn của heuristic và mô hình tĩnh.

## Ghi nhớ

Để giải một bài toán tìm đường, trước tiên cần mô hình hóa nó thành đồ thị và xác định rõ trạng thái, hành động, điểm đầu, mục tiêu và chi phí. Tiêu chí “ít cạnh nhất” khác với “tổng thời gian nhỏ nhất”, vì vậy phải chọn thuật toán theo mục tiêu thực sự.

BFS tìm đường có ít cạnh nhất trong đồ thị không trọng số; DFS tìm một đường theo thứ tự duyệt; UCS tìm đường có tổng chi phí nhỏ nhất với trọng số không âm. Greedy Best-First ưu tiên heuristic và có thể đến đích nhanh nhưng không bảo đảm tối ưu. A* kết hợp chi phí đã đi với chi phí ước lượng còn lại; với heuristic admissible và cách quản lý trạng thái phù hợp, A* tìm được nghiệm tối ưu.

Trong dự án này, BFS chọn tuyến hai cạnh mất 18 phút, Greedy chọn tuyến 12 phút, còn UCS và A* tìm được tuyến ba cạnh mất 8 phút. DFS cũng tìm được tuyến 8 phút do thứ tự láng giềng cụ thể, nhưng không có bảo đảm đó trong trường hợp tổng quát.

Khi chuyển sang hệ thống thực, cần xác minh dữ liệu bản đồ, hướng đường, chi phí, giới hạn phương tiện và điều kiện thay đổi theo thời gian. Một heuristic chỉ có giá trị khi các giả định toán học của nó phù hợp với dữ liệu và đơn vị chi phí. Hãy đo chất lượng đường đi cùng số nút mở rộng, runtime và giới hạn vận hành để chọn chiến lược phù hợp.

