# Phân biệt tree search với graph search và xử lý trạng thái lặp

Trong AI, nhiều nhiệm vụ được giải bằng **tìm kiếm (search)**: tìm đường đi trên bản đồ, lập kế hoạch thực hiện một chuỗi hành động, giải trò chơi hay xác định lộ trình học tập thỏa điều kiện tiên quyết. Không phải bài toán nào cũng cần học máy (Machine Learning — ML). Khi đã có mô hình trạng thái, quy tắc chuyển trạng thái và mục tiêu rõ ràng, thuật toán tìm kiếm có thể là lời giải thích hợp. Việc lựa chọn cách tìm kiếm cũng liên quan trực tiếp tới khả năng tìm thấy lời giải, thời gian xử lý và bộ nhớ cần dùng.

Một khác biệt nền tảng là **tree search** (tìm kiếm trên cây) có thể xem *mỗi đường đi* là một nút tìm kiếm riêng, trong khi **graph search** (tìm kiếm trên đồ thị) theo dõi *trạng thái đã gặp* để tránh xử lý lặp không cần thiết. Khác biệt này đặc biệt quan trọng khi môi trường có chu trình, nhiều đường đi dẫn đến cùng trạng thái hoặc chi phí đường đi khác nhau.

## 1. Mô hình hóa bài toán trước khi tìm kiếm

Một bài toán tìm kiếm trạng thái thường gồm:

| Thành phần | Ý nghĩa | Ví dụ tìm đường trong khuôn viên |
| --- | --- | --- |
| **Trạng thái (state)** \(s\) | Thông tin đủ để xác định những hành động tiếp theo và kết quả của chúng | Vị trí hiện tại, và năng lượng còn lại nếu có giới hạn pin |
| **Trạng thái bắt đầu** \(s_0\) | Điểm xuất phát của bài toán | Điểm `S` |
| **Hành động (action)** \(a\) | Lựa chọn hợp lệ tại trạng thái hiện tại | Di chuyển sang một điểm kề |
| **Hàm chuyển trạng thái** \(T(s,a)\) | Trạng thái nhận được sau hành động | Từ `S` sang `A` |
| **Điều kiện đích (goal test)** | Quy tắc xác định một trạng thái có đạt mục tiêu hay không | Đã tới điểm `G` |
| **Chi phí bước** \(c(s,a,s')\) | Giá phải trả khi chuyển từ \(s\) sang \(s'\) | Độ dài cạnh, thời gian hoặc chi phí di chuyển |

Một **lời giải** thường là chuỗi trạng thái hoặc hành động từ \(s_0\) đến một trạng thái đích. Với đường đi \(p=(s_0,s_1,\ldots,s_k)\), tổng chi phí là:

\[
g(p)=\sum_{i=0}^{k-1}c(s_i,a_i,s_{i+1}).
\]

Nếu mọi bước có chi phí bằng 1 thì \(g(p)=k\), tức số cạnh. Nếu chi phí các bước khác nhau, **ít bước hơn chưa chắc rẻ hơn**.

### Trạng thái và nút tìm kiếm là hai khái niệm khác nhau

- **Trạng thái** mô tả một cấu hình của thế giới. Hai đường đi khác nhau có thể kết thúc tại cùng một trạng thái.
- **Nút tìm kiếm (search node)** là bản ghi thuật toán đang quản lý: thường có trạng thái, nút cha, hành động dẫn tới nút, độ sâu và chi phí tích lũy \(g\).
- **Đồ thị trạng thái** gồm các trạng thái và quan hệ chuyển trạng thái. **Cây tìm kiếm** là cách trải các khả năng đi từ gốc ra thành các đường đi riêng.

Ví dụ, đường `S → A → C` và `S → B → C` là **hai nút trên cây tìm kiếm** nhưng cùng kết thúc ở **trạng thái `C`** trong đồ thị trạng thái. Nhận diện được điểm này là chìa khóa để xử lý lặp.

## 2. Tree search: mỗi đường đi có thể tạo một nút mới

**Tree search** bắt đầu tại trạng thái gốc, mở rộng từng nút để sinh các nút con tương ứng với những hành động hợp lệ. Một trạng thái có thể xuất hiện nhiều lần trong cây vì mỗi lần đến nó qua một đường khác sẽ tạo một nút riêng.

Xét đồ thị định hướng sau. Danh sách kề được duyệt từ trái sang phải:

```text
S: A, B
A: C, S
B: C, B
C: G, A
G: (không có cạnh ra)
```

```mermaid
flowchart LR
    S((S)) --> A((A))
    S --> B((B))
    A --> C((C))
    A --> S
    B --> C
    B --> B
    C --> G((G))
    C --> A
```

Đồ thị chứa **nhiều đường tới `C`** (`S → A → C` và `S → B → C`), **chu trình** (`S → A → S`) và **vòng tự khép** (`B → B`). Nếu trải thành cây mà không loại lặp, những nút đầu tiên trông như sau:

```text
S
├── A
│   ├── C
│   │   ├── G
│   │   └── A     (lặp trạng thái A)
│   └── S         (quay lại S)
└── B
    ├── C         (lặp trạng thái C)
    │   ├── G
    │   └── A
    └── B         (vòng tự khép, có thể sinh tiếp B mãi)
```

Trong hình cây, **hai ô `C` là hai nút khác nhau** dù có cùng trạng thái đích. Nếu tiếp tục mở rộng `B → B → B → ...` vô hạn, thuật toán thiếu cơ chế kiểm soát có thể không kết thúc.

### Khung thuật toán tree search

```text
TREE-SEARCH(problem, strategy):
    frontier ← chứa nút gốc (state = start, parent = null)
    while frontier không rỗng:
        node ← lấy một nút theo strategy
        if goal(node.state):
            return đường đi qua các parent
        for mỗi action hợp lệ từ node.state:
            child ← nút mới, parent = node
            thêm child vào frontier
    return không tìm thấy lời giải
```

`strategy` quyết định nút nào được lấy khỏi **frontier** (tập nút đang chờ duyệt): dùng hàng đợi FIFO cho breadth-first search (BFS), ngăn xếp LIFO cho depth-first search (DFS), hoặc hàng đợi ưu tiên cho tìm kiếm theo chi phí. Bản tree search đơn giản ở trên **không lưu các trạng thái đã gặp**.

Một cải tiến cục bộ cho tree search là **path-cycle checking**: khi sinh nút mới, không cho trạng thái lặp lại ngay trong đường đi từ gốc đến nút cha. Việc này loại đường `S → A → S`, nhưng **không loại** hai nút `C` xuất hiện trên hai nhánh `S → A → C` và `S → B → C`. Nó vẫn hữu ích khi bài toán cần liệt kê nhiều đường đi khác nhau, thay vì chỉ tìm một đường tới đích.

## 3. Graph search: nhận diện trạng thái đã gặp

**Graph search** bổ sung thông tin về những trạng thái đã được phát hiện hoặc đã mở rộng. Thay vì mở rộng cùng một trạng thái qua mọi đường đi, thuật toán có thể loại bỏ các đường dư thừa theo một quy tắc phù hợp với mục tiêu tìm kiếm.

Hai cấu trúc thường gặp:

| Cấu trúc | Chức năng | Cần phân biệt |
| --- | --- | --- |
| **Frontier / open** | Những nút hoặc trạng thái đã phát hiện nhưng chưa xử lý xong | Một số thuật toán cho phép nhiều bản ghi của cùng trạng thái trong hàng đợi ưu tiên để cập nhật chi phí. |
| **Reached / discovered / seen** | Tập hoặc bảng trạng thái **đã được phát hiện** | Với BFS trên đồ thị không trọng số, thường đánh dấu ngay khi đưa vào hàng đợi. |
| **Explored / closed** | Những trạng thái **đã được mở rộng** | Với tìm kiếm có chi phí, cách đóng trạng thái phụ thuộc thuật toán và điều kiện tối ưu. |

**Không được mặc định `reached` và `explored` luôn có cùng ý nghĩa.** Một trạng thái trong frontier đã thuộc `reached` nhưng chưa thuộc `explored`. Cách đánh dấu quá sớm hoặc quá muộn có thể ảnh hưởng đến số lần mở rộng và cả tính tối ưu khi cạnh có chi phí.

### Các kiểu lặp cần xử lý

1. **Vòng tự khép:** `B → B`, trạng thái tự dẫn về nó.
2. **Chu trình nhiều bước:** `S → A → S`, có thể đi vòng và trở lại trạng thái cũ.
3. **Hai đường hội tụ:** `S → A → C` và `S → B → C`, cùng đến `C` dù không tạo chu trình.
4. **Đường mới tốt hơn:** có thể đã biết `C` qua một đường đắt hơn, sau đó tìm thấy một đường rẻ hơn đến `C`. Với thuật toán tối ưu chi phí, trường hợp này **không được loại bỏ máy móc**.

Vì vậy, câu hỏi không chỉ là “trạng thái này đã xuất hiện chưa?”, mà còn là “**đã xuất hiện với thông tin và chi phí đủ tốt để loại đường mới hay chưa?**”.

## 4. BFS trên graph search: đánh dấu khi đưa vào hàng đợi

Khi mọi hành động có **cùng chi phí** (thường quy ước bằng 1), BFS xử lý các trạng thái theo số bước tăng dần. Trong tình huống này, **lần đầu phát hiện một trạng thái đã có độ sâu tối thiểu**. Vì thế, có thể đánh dấu `seen` **ngay khi thêm vào frontier** mà vẫn giữ được đường đi ngắn nhất theo số bước.

### 4.1. Duyệt thủ công đồ thị ví dụ

Đồ thị dùng lại danh sách kề của mục 2. Giả sử tìm đường từ `S` đến `G`, kiểm tra đích lúc **lấy khỏi hàng đợi** và duyệt các láng giềng đúng thứ tự đã cho:

| Bước | Lấy khỏi FIFO | Thêm mới vào hàng đợi | Lặp bị bỏ qua | Frontier sau bước |
| ---: | --- | --- | --- | --- |
| Khởi tạo | — | `S` | — | `[S]` |
| 1 | `S` | `A`, `B` | — | `[A, B]` |
| 2 | `A` | `C` | `S` | `[B, C]` |
| 3 | `B` | — | `C`, `B` | `[C]` |
| 4 | `C` | `G` | `A` | `[G]` |
| 5 | `G` | — | — | `[]`; đã gặp đích |

Kết quả `S → A → C → G`, gồm **3 cạnh**. Do thứ tự xét `A` trước `B`, thuật toán chọn nhánh `A` trong hai đường ngắn nhất cùng độ dài. Trong ví dụ có tổng cộng **5 lần lấy trạng thái khỏi frontier** và **4 cạnh dẫn tới trạng thái đã gặp bị bỏ qua**. Đây là số liệu của đúng thứ tự duyệt trên, không phải hằng số của BFS.

### 4.2. Cài đặt Python bằng thư viện chuẩn

Đoạn mã sau là ví dụ có thể chạy độc lập, không cần thư viện ML. Tập `seen` và từ điển `parent` đều dùng **khóa trạng thái**, không phải toàn bộ đường đi:

```python
from collections import deque

graph = {
    "S": ["A", "B"],
    "A": ["C", "S"],
    "B": ["C", "B"],
    "C": ["G", "A"],
    "G": [],
}


def reconstruct(parent, goal):
    path = []
    state = goal
    while state is not None:
        path.append(state)
        state = parent[state]
    return list(reversed(path))


def bfs_graph(graph, start, goal):
    frontier = deque([start])
    seen = {start}                    # Đã phát hiện, kể cả đang chờ trong FIFO
    parent = {start: None}
    expanded = 0
    skipped_duplicates = 0

    while frontier:
        current = frontier.popleft()
        expanded += 1

        if current == goal:
            return reconstruct(parent, current), expanded, skipped_duplicates

        for neighbor in graph.get(current, []):
            if neighbor in seen:
                skipped_duplicates += 1
                continue

            seen.add(neighbor)        # Đánh dấu khi đưa vào hàng đợi
            parent[neighbor] = current
            frontier.append(neighbor)

    return None, expanded, skipped_duplicates


path, expanded, skipped = bfs_graph(graph, "S", "G")
print("Path:", path)
print("Expanded:", expanded)
print("Skipped duplicate edges:", skipped)
```

Kết quả kỳ vọng:

```text
Path: ['S', 'A', 'C', 'G']
Expanded: 5
Skipped duplicate edges: 4
```

Nếu đánh dấu `seen` **chỉ khi lấy ra khỏi hàng đợi** nhưng không đồng thời kiểm tra các phần tử đang nằm trong hàng đợi, `C` có thể được thêm bởi cả `A` và `B`. Thuật toán sau đó phải kiểm tra loại bản sao trước khi mở rộng. Đánh dấu lúc đưa vào FIFO là cách đơn giản và tiết kiệm hơn **cho BFS có chi phí mỗi bước như nhau**.

**Bất biến quan trọng:** Mỗi trạng thái được thêm vào FIFO tối đa một lần; `parent` chỉ gán ở lần phát hiện đầu tiên. Khi một trạng thái xuất hiện trong hàng đợi, các đường ngắn hơn về số cạnh tới nó đã được xét trước hoặc không tồn tại theo nguyên lý duyệt từng lớp của BFS.

## 5. DFS và phạm vi kiểm tra trùng lặp

**Depth-first search (DFS)** ưu tiên đi sâu theo một nhánh trước khi quay lại nhánh khác. Trong đồ thị có chu trình, DFS không kiểm soát lặp có thể mắc kẹt: `S → A → S → A → ...` hoặc `B → B → B → ...`.

Có hai cách kiểm tra lặp với mục đích khác nhau:

| Cách kiểm tra | Phạm vi ghi nhớ | Phù hợp khi | Giới hạn |
| --- | --- | --- | --- |
| **Path-based visited** | Các trạng thái **trên đường đi hiện tại** | Tìm/liệt kê các đường đi đơn (*simple paths*); cho phép đến cùng trạng thái bằng nhánh khác | Trạng thái có thể bị mở rộng lại trên nhiều nhánh. |
| **Global visited** | Mọi trạng thái đã phát hiện/mở rộng trong lần tìm kiếm | Kiểm tra tính đến được (*reachability*) trong đồ thị hữu hạn; chỉ cần một lời giải | Có thể loại những đường đi khác tới cùng trạng thái; không phù hợp nếu phải liệt kê mọi đường hoặc giữ đường có chi phí tốt nhất mà không cập nhật. |

Với **DFS graph search tìm một đích bất kỳ** trong đồ thị hữu hạn, duy trì `visited` toàn cục giúp mỗi trạng thái được thăm tối đa một lần. Tuy nhiên, DFS **không bảo đảm tìm được đường ít bước nhất** và cũng không bảo đảm tổng chi phí thấp nhất.

Với **bài toán liệt kê mọi đường đơn** từ `S` đến `G`, cần kiểm tra chu trình theo **từng đường đi**; đánh dấu `C` vĩnh viễn trên toàn bộ lần duyệt sẽ làm mất một nhánh như `S → B → C → G` sau khi đã duyệt `S → A → C → G`. Khi dùng đệ quy để liệt kê, phải xóa trạng thái khỏi tập của nhánh hiện tại lúc quay lui (*backtracking*) — nhưng chỉ xóa khỏi **tập đường hiện tại**, không phải tập `visited` toàn cục của DFS tìm đến được.

### Khi nào DFS vẫn hữu ích?

DFS thường dùng ít bộ nhớ frontier hơn BFS trên không gian có nhiều nhánh vì ưu tiên một đường sâu tại một thời điểm. Nó hợp lý khi chỉ cần tìm **một lời giải**, lời giải có thể sâu, hoặc cần duyệt/kiểm tra cấu trúc đồ thị. Khi chiều sâu lớn hoặc không gian trạng thái vô hạn, nên cân nhắc **giới hạn độ sâu** hay **iterative deepening**. Việc đặt giới hạn độ sâu có thể bỏ sót lời giải nằm sâu hơn giới hạn.

## 6. Khi cạnh có chi phí: không được loại mọi lần gặp lại

Xét đồ thị có trọng số không âm sau; mỗi mũi tên ghi chi phí ngay bên cạnh:

```mermaid
flowchart LR
    S((S)) -->|5| A((A))
    S -->|1| B((B))
    B -->|1| A
    A -->|1| G((G))
    B -->|10| G
```

Hai lựa chọn tiêu biểu:

- `S → A → G`: **2 bước**, chi phí \(5+1=6\).
- `S → B → A → G`: **3 bước**, chi phí \(1+1+1=3\).

BFS tối ưu theo **số bước** nên có thể trả về đường đầu tiên chi phí 6. Nếu dùng BFS/`seen` đánh dấu `A` ngay khi sinh từ `S` để giải bài toán **tối thiểu tổng chi phí**, thuật toán sẽ loại mất đường `S → B → A` có chi phí tốt hơn. Đây là lỗi thiết kế thường gặp khi chuyển từ đồ thị không trọng số sang đồ thị có trọng số.

### 6.1. Uniform-cost search (UCS)

**Uniform-cost search** chọn mở rộng nút có **chi phí tích lũy \(g\) nhỏ nhất** trong frontier. Với trọng số không âm, UCS tương ứng với ý tưởng tìm đường ngắn nhất của Dijkstra trong thiết lập một đích, và có thể cho kết quả tối ưu nếu triển khai đúng.

Thay vì `seen: set`, giữ **`best_g[state]`** — chi phí thấp nhất đã tìm thấy đến trạng thái đó:

1. Khi phát hiện trạng thái chưa từng có, ghi nhận chi phí và thêm vào hàng đợi ưu tiên.
2. Khi tìm thấy đường mới tới cùng trạng thái với chi phí **nhỏ hơn**, cập nhật chi phí, nút cha và thêm bản ghi ưu tiên mới.
3. Khi lấy một bản ghi cũ ra khỏi hàng đợi mà chi phí đã **lớn hơn** `best_g` hiện tại, bỏ qua bản ghi đó (*stale entry*).
4. Kiểm tra đích **khi lấy bản ghi hợp lệ ra để mở rộng**, không dừng ngay ở lần đầu sinh ra đích: đường tới đích phát hiện đầu tiên chưa chắc rẻ nhất.

Đây là cách quản lý trùng lặp theo **độ tốt của đường đi**, thay vì chỉ kiểm tra sự tồn tại.

### 6.2. Cài đặt UCS với `heapq`

```python
import heapq
from itertools import count

weighted_graph = {
    "S": [("A", 5), ("B", 1)],
    "A": [("G", 1)],
    "B": [("A", 1), ("G", 10)],
    "G": [],
}


def uniform_cost_search(graph, start, goal):
    order = count()                   # Phân biệt các phần tử cùng ưu tiên
    frontier = [(0, next(order), start)]
    best_g = {start: 0}
    parent = {start: None}

    while frontier:
        cost, _, current = heapq.heappop(frontier)
        if cost > best_g[current]:
            continue                 # Bản ghi cũ, đã có đường tốt hơn

        if current == goal:
            return reconstruct(parent, current), cost

        for neighbor, step_cost in graph.get(current, []):
            if step_cost < 0:
                raise ValueError("UCS requires nonnegative edge costs")

            new_cost = cost + step_cost
            if new_cost < best_g.get(neighbor, float("inf")):
                best_g[neighbor] = new_cost
                parent[neighbor] = current
                heapq.heappush(frontier, (new_cost, next(order), neighbor))

    return None, float("inf")


# Hàm reconstruct lấy từ ví dụ BFS ở mục 4.
path, total_cost = uniform_cost_search(weighted_graph, "S", "G")
print("Path:", path)
print("Cost:", total_cost)
```

Kết quả kỳ vọng:

```text
Path: ['S', 'B', 'A', 'G']
Cost: 3
```

Lưu ý đoạn code UCS trên **dùng lại hàm `reconstruct` đã định nghĩa ở mục 4**. Nếu chạy riêng trong một tệp mới, hãy chép hàm `reconstruct` vào cùng tệp trước khi gọi `uniform_cost_search`. `best_g` được cập nhật khi phát hiện đường tốt hơn, còn việc bỏ bản ghi cũ khi lấy ra giúp tránh mở rộng đường kém hơn. Bài toán cần có chi phí cạnh không âm để áp dụng bảo đảm tối ưu của UCS; cạnh âm cần phương pháp và phân tích khác.

### 6.3. A* và trạng thái được mở lại

**A\*** sử dụng mức ưu tiên \(f(n)=g(n)+h(n)\), trong đó \(h(n)\) ước lượng chi phí còn lại đến đích. Nếu heuristic **admissible** (không ước lượng lớn hơn chi phí còn lại thật) và các giả định của bài toán phù hợp, A* có thể tìm đường tối ưu; khi tìm kiếm trên đồ thị, xử lý trạng thái lặp vẫn rất quan trọng.

Heuristic **consistent** thỏa:

\[
h(s)\leq c(s,a,s')+h(s')\quad\text{cho mọi cạnh }s\to s',\qquad h(G)=0.
\]

Với heuristic consistent và chi phí cạnh không âm, khi A* lấy một trạng thái ra khỏi hàng đợi theo đường tối ưu, chi phí tới trạng thái đó đã tốt nhất; triển khai graph search thông thường có thể **đóng** trạng thái và không cần mở lại. Nếu heuristic **admissible nhưng không consistent**, có thể cần **reopen** (mở lại trạng thái từng được mở rộng) khi tìm được \(g\) nhỏ hơn. Một tập `closed` bất biến và luôn loại các lần gặp lại có thể làm mất tính tối ưu trong trường hợp này.

Đối với A*, nên ghi rõ chính sách cập nhật `best_g`, cách phát hiện bản ghi cũ, thời điểm kiểm tra đích và điều kiện mà thuật toán tuyên bố tối ưu. Không dùng cùng một `visited` toàn cục theo kiểu “gặp một lần là xong” cho mọi biến thể của BFS, UCS và A*.

## 7. Đúng thế nào là “cùng một trạng thái”?

Loại trùng chỉ đúng khi hai bản ghi **thật sự tương đương cho những hành động và kết quả tương lai** mà bài toán quan tâm. Trong một bài toán đường đi đơn giản, vị trí có thể đủ làm khóa trạng thái. Nhưng nếu có điều kiện về năng lượng, thời gian hoặc vật phẩm, chỉ dùng vị trí sẽ làm mất thông tin quan trọng.

Ví dụ, một robot ở ô `(2, 3)` có thể đến đó bằng hai đường:

- Đường 1: còn **5 đơn vị pin**.
- Đường 2: còn **1 đơn vị pin**.

Hai bản ghi có cùng vị trí nhưng **không nhất thiết là cùng trạng thái bài toán**: robot ở đường 1 có thể đi tiếp xa hơn. Khóa phù hợp có thể là `(row, col, battery_remaining)` thay vì chỉ `(row, col)`. Tương tự, một ứng dụng lập kế hoạch có cửa khóa có thể cần lưu `(vị trí, đã_lấy_chìa_khóa)`.

Những lưu ý khi thiết kế khóa:

1. **Đủ thông tin quyết định tương lai:** trạng thái phải bao gồm các biến làm thay đổi tập hành động hợp lệ, chi phí hoặc điều kiện đích.
2. **Biểu diễn nhất quán:** hai trạng thái tương đương không nên khác nhau chỉ vì thứ tự nhập liệu hoặc định dạng không liên quan. Với tập vật phẩm, dùng dạng bất biến như `frozenset` khi phù hợp.
3. **Khóa có thể so sánh và băm được** nếu sử dụng `set`/`dict` của Python: `tuple` chứa các giá trị bất biến hoặc một mã định danh chuẩn hóa thường thuận tiện hơn `list` hay `dict` có thể thay đổi.
4. **Không bỏ qua chi phí và tài nguyên có liên quan:** ở bài toán tối ưu, chi phí đường đi thường quản lý trong `best_g`, còn những tài nguyên ảnh hưởng tới khả năng hành động nên nằm trong trạng thái hoặc được xử lý bằng nguyên tắc ưu thế (*dominance*) được chứng minh rõ.

Trong một số bài toán, nhiều trạng thái khác nhau có thể được gộp bằng cách chuẩn hóa hoặc dùng đối xứng (ví dụ hai cách đặt tên không làm thay đổi bài toán). Việc gộp chỉ hợp lệ khi **không làm thay đổi tính đúng đắn của tập hành động, điều kiện đích và chi phí cần tối ưu**.

## 8. Tính đầy đủ, tính tối ưu và độ phức tạp

Giả sử \(b\) là số nhánh trung bình, \(d\) là độ sâu lời giải nông nhất, \(m\) là chiều sâu tối đa được xét; trong đồ thị hữu hạn, \(|V|\) là số trạng thái và \(|E|\) là số cạnh. Bảng sau mô tả các tình huống điển hình, **không phải bảo đảm cho mọi không gian trạng thái**.

| Cách tìm kiếm | Quản lý lặp | Tìm được lời giải khi tồn tại? | Tối ưu? | Nhận xét về tài nguyên |
| --- | --- | --- | --- | --- |
| **BFS tree** | Không có toàn cục, có thể lặp nhiều nút | Với số nhánh hữu hạn và có lời giải ở độ sâu hữu hạn | Theo **số bước** nếu mọi bước cùng chi phí | Có thể sinh số nút tăng theo hàm mũ \(b^d\); frontier lớn. |
| **BFS graph** | `seen` khi đưa vào FIFO | Với đồ thị hữu hạn và duyệt được mọi cạnh hợp lệ | Theo **số bước** nếu mỗi bước cùng chi phí | Với danh sách kề, thời gian \(O(|V|+|E|)\), bộ nhớ phụ điển hình \(O(|V|)\). |
| **DFS tree** | Không kiểm soát hoặc chỉ kiểm tra theo đường đi | Có thể không kết thúc trên nhánh vô hạn hoặc chu trình không loại | Không | Thường dùng ít bộ nhớ frontier nhưng có thể đi sâu vô ích. |
| **DFS graph** | `visited` toàn cục | Với đồ thị hữu hạn | Không | Thời gian \(O(|V|+|E|)\) khi duyệt danh sách kề; lưu visited và ngăn xếp. |
| **UCS graph** | `best_g`, cập nhật đường rẻ hơn | Với giả định thích hợp về chi phí, số nhánh và sự tồn tại của lời giải | Tổng chi phí nhỏ nhất khi chi phí cạnh không âm và cách dừng đúng | Hàng đợi ưu tiên và nhiều lần cập nhật có thể làm tăng chi phí xử lý/bộ nhớ. |
| **A* graph** | `best_g`, closed và reopen theo heuristic | Phụ thuộc không gian, chi phí và heuristic | Có thể tối ưu với heuristic thích hợp và xử lý lặp đúng | Hiệu quả phụ thuộc chất lượng heuristic; có thể rất tốn bộ nhớ. |

Độ phức tạp \(O(|V|+|E|)\) cho BFS/DFS graph giả định **đồ thị hữu hạn và thao tác tra cứu `seen` trung bình hiệu quả**; đây là độ phức tạp theo số trạng thái thực tế. Nếu không gian trạng thái cực lớn hoặc vô hạn, số trạng thái có thể đạt tới trước lời giải vẫn tăng nhanh theo độ sâu. UCS với chi phí bằng 0 hoặc không gian vô hạn cần xem xét riêng điều kiện hoàn tất; không nên hiểu “chi phí không âm” là đủ cho mọi bảo đảm dừng trong mọi bài toán vô hạn.

## 9. Các lỗi phổ biến và cách tự kiểm tra

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Nhầm **search node** với **state** | Sinh nhiều nút trùng mà không biết, hoặc xóa nhầm các đường khác nhau | Phân biệt bản ghi đường đi và khóa trạng thái; vẽ đồ thị và cây trải ra. |
| Chỉ kiểm tra lặp với các nút đã **mở rộng**, không kiểm tra frontier | Đưa nhiều bản sao cùng trạng thái vào hàng đợi | Với BFS đơn vị chi phí, đánh dấu khi thêm vào FIFO hoặc duy trì kiểm tra trùng frontier. |
| Dùng `seen` toàn cục bất biến cho UCS | Loại mất đường rẻ hơn phát hiện muộn | Dùng `best_g` và cập nhật khi đường mới tốt hơn. |
| Dừng UCS/A* khi **vừa sinh** đích | Có thể trả về đường không tối ưu | Kiểm tra đích khi lấy bản ghi hợp lệ khỏi hàng đợi ưu tiên theo đúng điều kiện thuật toán. |
| Dùng vị trí làm toàn bộ khóa khi có pin/thời gian/vật phẩm | Gộp nhầm hai trạng thái có tập hành động khác nhau | Bổ sung biến trạng thái ảnh hưởng đến tương lai. |
| Dùng visited toàn cục khi cần **mọi đường đi** | Bỏ sót các đường hợp lệ cùng tới một trạng thái | Kiểm tra lặp theo đường hiện tại, quay lui đúng cách, kiểm soát giới hạn. |
| Tin BFS luôn tìm đường **rẻ nhất** | Chọn đường ít cạnh nhưng chi phí cao | Chỉ áp dụng kết luận khi chi phí bước bằng nhau; nếu khác nhau, xét UCS/A*. |
| Khẳng định A* không cần reopen trong mọi tình huống | Có thể làm mất đường tốt hơn với heuristic không consistent | Kiểm tra giả định về heuristic và cài đặt cơ chế cập nhật/mở lại phù hợp. |

Khi kết quả bất thường, nên in hoặc ghi lại **trạng thái được lấy khỏi frontier, chi phí \(g\), nội dung frontier, tập `seen`/`best_g` và nút cha** trên một đồ thị nhỏ. Những thông tin này giúp phân biệt lỗi xây dựng trạng thái, lỗi quản lý lặp và lỗi chọn thứ tự mở rộng.

## 10. Từ tìm kiếm đến hệ thống AI thực tế

Phương pháp tìm kiếm thích hợp khi có thể mô tả **trạng thái, hành động và mục tiêu** một cách tường minh:

- **Tìm lộ trình học tập:** trạng thái có thể là tập kỹ năng đã hoàn thành; hành động là học thêm một chủ đề thỏa điều kiện tiên quyết; mục tiêu là đạt tập kỹ năng yêu cầu.
- **Lập kế hoạch thao tác:** trạng thái là cấu hình công việc, tài nguyên và ràng buộc; hành động là bước có thể thực hiện; chi phí là thời gian hoặc tài nguyên.
- **Định tuyến:** trạng thái gồm điểm đến hiện tại và thông tin cần thiết; chi phí có thể là quãng đường hoặc thời gian di chuyển.

Trong module AI và ML, việc này minh họa bước quan trọng **chuyển bài toán thực tế thành bài toán tìm kiếm**. Nếu cần **học** mô hình chuyển trạng thái, ước lượng chi phí hoặc dự đoán nhu cầu từ dữ liệu, có thể kết hợp ML với tìm kiếm. Ví dụ, mô hình ML ước lượng thời gian di chuyển còn thuật toán graph search chọn đường. Khi đó phải phân tích riêng **sai số dự đoán** và **tính đúng đắn của thuật toán tìm kiếm**: dự đoán chi phí sai có thể làm đường được chọn không tối ưu trong thế giới thực dù thuật toán giải đúng bài toán theo chi phí đã nhập.

## 11. Bài tập thực hành và tự đối chiếu

### Bài tập 1 — Nhận diện trạng thái lặp

Cho danh sách kề của đồ thị định hướng; mỗi dòng liệt kê các láng giềng theo thứ tự trái sang phải:

```text
P: Q, R
Q: S, P
R: S, T
S: T, Q
T: (không có cạnh ra)
```

Từ `P` tìm tới `T`, giả sử mọi cạnh có chi phí 1. Hãy:

1. Chỉ ra ít nhất một **chu trình** và một **trạng thái được đến qua hai đường khác nhau**.
2. Mô phỏng BFS graph search, đánh dấu `seen` khi đưa vào FIFO và kiểm tra đích khi lấy ra. Ghi thứ tự lấy trạng thái, đường trả về và số cạnh.
3. Giải thích vì sao BFS tree search không có cơ chế chống lặp có thể tiếp tục tạo ra nhiều nút `P`, `Q` hoặc `S` dù đồ thị có đúng năm trạng thái.
4. Nếu mục tiêu là liệt kê **mọi đường đơn** từ `P` tới `T`, có nên giữ `seen` toàn cục từ bài 2 không? Vì sao?

### Bài tập 2 — Đường ít bước hay ít chi phí?

Với đồ thị có trọng số của mục 6, trả lời:

1. Đường từ `S` đến `G` có ít bước nhất là gì? Tổng chi phí của đường đó?
2. Đường rẻ nhất theo chi phí là gì? Tổng chi phí?
3. Vì sao chỉ giữ một tập `seen` đánh dấu `A` ngay khi gặp lần đầu **không đủ** để bảo đảm lời giải rẻ nhất?

### Gợi ý tự đối chiếu

**Bài tập 1:** Một chu trình là `P → Q → P`. Trạng thái `S` có thể tới qua `P → Q → S` và `P → R → S`. Theo thứ tự đã cho, BFS graph lấy ra lần lượt `P, Q, R, S, T` và trả về **`P → R → T`**, gồm 2 cạnh. Khi mở rộng `Q`, `P` đã được gặp; khi mở rộng `R`, `S` đã được đưa vào hàng đợi nên không thêm lại. Tree search không lưu trạng thái toàn cục nên cùng trạng thái được tạo lại bởi các đường đi khác nhau. Muốn liệt kê mọi đường đơn thì phải cho phép các nhánh khác nhau tới `S`, đồng thời ngăn trạng thái lặp ngay trong **đường hiện tại**.

**Bài tập 2:** Đường ít bước là `S → A → G`, có 2 bước và chi phí 6. Đường rẻ nhất là `S → B → A → G`, có 3 bước và chi phí 3. `A` đã từng được phát hiện với chi phí 5 nhưng sau đó có đường qua `B` với chi phí 2; vì thế phải giữ và cập nhật `best_g[A]` thay vì loại mọi lần gặp lại.

## 12. Ghi nhớ khi chọn cách tìm kiếm

Để quyết định cách xử lý trạng thái lặp, hãy trả lời ba câu hỏi:

1. **Cần tìm gì?** Chỉ cần biết đích có đến được, tìm một đường đi, tìm đường ít bước nhất, tìm đường ít chi phí nhất hay liệt kê nhiều đường khác nhau?
2. **“Trùng trạng thái” nghĩa là gì?** Hai nút có thật sự có cùng các hành động hợp lệ, điều kiện đích và thông tin tài nguyên ảnh hưởng đến tương lai không?
3. **Khi gặp lại có được loại không?** Với BFS đơn vị chi phí, thường loại ngay sau lần phát hiện đầu. Với UCS/A* và tiêu chí chi phí, cần so sánh đường mới với đường tốt nhất đã biết. Với liệt kê đường đơn, chỉ nên chống chu trình trong đường hiện tại.

**Tree search** cho thấy các đường đi được phát triển từ trạng thái đầu, nhưng có thể lặp cùng trạng thái qua nhiều nhánh. **Graph search** tận dụng việc nhận diện trạng thái để hạn chế lặp và thường tiết kiệm tài nguyên đáng kể. Xử lý lặp đúng phải gắn với **định nghĩa trạng thái, mục tiêu tối ưu và đặc tính thuật toán**; chỉ thêm một tập `visited` không đủ để giải quyết mọi bài toán tìm kiếm.
