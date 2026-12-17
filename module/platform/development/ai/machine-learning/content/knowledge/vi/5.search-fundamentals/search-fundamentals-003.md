# Chiến lược tìm kiếm theo chiều rộng với BFS

Giả sử một ứng dụng hỗ trợ người dùng tìm đường trong tòa nhà. Mỗi phòng là một điểm, mỗi cửa nối hai phòng là một bước di chuyển. Câu hỏi không chỉ là **“Có đi từ phòng A đến phòng G được không?”** mà còn có thể là **“Cần ít nhất bao nhiêu lần đi qua cửa?”**. Nếu mỗi lần đi qua cửa được coi là một bước với chi phí bằng nhau, **Breadth-First Search (BFS)** — *tìm kiếm theo chiều rộng* — là chiến lược tự nhiên để tìm câu trả lời.

Bài học này nằm trong chương **Tìm kiếm cơ bản** của module **AI_MACHINE_LEARNING**. Module hướng đến việc chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy, sau đó chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện, so sánh mô hình học máy cổ điển và phân tích sai số, khả năng khái quát hóa. BFS đại diện cho một hướng giải dựa trên **mô hình trạng thái và quy tắc chuyển**, hữu ích khi không nhất thiết cần học từ dữ liệu. Tư duy biểu diễn bài toán, chọn thước đo chi phí và kiểm chứng lời giải cũng là nền tảng để so sánh BFS với các phương pháp AI khác.

Sau bài học, bạn sẽ có thể:

- Biến một vấn đề thành **không gian trạng thái** với trạng thái bắt đầu, hành động, trạng thái đích và quan hệ kế tiếp.
- Mô tả BFS bằng **hàng đợi FIFO**, tập đã thăm và thông tin nút cha.
- Theo dõi thứ tự mở rộng và tự khôi phục đường đi ngắn nhất theo số cạnh.
- Cài đặt BFS an toàn cho đồ thị có chu trình và cả trường hợp không có lời giải.
- Giải thích **đúng điều kiện** BFS đầy đủ, tối ưu và có độ phức tạp như thế nào.
- Phân biệt khi nào nên dùng BFS, DFS hoặc thuật toán tìm đường có trọng số.

## 1. Từ bài toán thực tế đến bài toán tìm kiếm

Trong **tìm kiếm trạng thái**, ta biểu diễn tình huống cần giải dưới dạng các thành phần:

| Thành phần | Ý nghĩa | Ví dụ tìm đường qua các phòng |
| --- | --- | --- |
| **Trạng thái** (*state*) | Một tình huống của hệ thống tại một thời điểm | Đang đứng ở phòng B |
| **Trạng thái bắt đầu** (*initial state*) | Nơi việc tìm kiếm khởi đầu | Phòng A |
| **Hành động / chuyển trạng thái** (*action / transition*) | Cách hợp lệ đi từ một trạng thái sang trạng thái khác | Đi qua cửa từ B sang D |
| **Hàm kế tiếp** (*successors / neighbors*) | Liệt kê các trạng thái có thể đạt trong một bước | Từ B có thể sang A, D, E |
| **Kiểm tra đích** (*goal test*) | Xác nhận đã đến trạng thái cần tìm | Đang ở phòng G |
| **Chi phí bước** (*step cost*) | Giá phải trả cho một lần chuyển | Mỗi lần qua cửa tính 1 bước |
| **Lời giải** (*solution path*) | Chuỗi trạng thái hoặc hành động hợp lệ từ đầu đến đích | A → B → D → G |

**Đồ thị** là mô hình phổ biến: mỗi **đỉnh** đại diện cho trạng thái, mỗi **cạnh** đại diện cho một chuyển trạng thái hợp lệ. Cạnh có thể **có hướng** (chỉ đi một chiều) hoặc **vô hướng** (đi hai chiều).

Không phải mọi bài toán đều cần có sẵn danh sách toàn bộ đỉnh. Với trò chơi hoặc mê cung, ta có thể **sinh trạng thái kế tiếp khi cần** từ quy tắc hành động; đó là tìm kiếm trong *đồ thị trạng thái ngầm định*. Lúc này vẫn phải định nghĩa cách nhận biết hai trạng thái là một, nếu không hệ thống dễ lặp lại cùng tình huống.

**BFS tối ưu theo số bước/cạnh khi mỗi bước có cùng chi phí**, không tự động tối ưu theo thời gian thực, tiền bạc hay độ an toàn. Trước khi dùng BFS phải xác định “ngắn nhất” có nghĩa là gì.

## 2. Trực giác BFS: tìm theo từng lớp khoảng cách

Thay vì lần theo một nhánh thật sâu, BFS xem tất cả trạng thái cách điểm bắt đầu **1 bước**, rồi các trạng thái cách **2 bước**, tiếp đến **3 bước**, và cứ thế.

Với điểm bắt đầu A:

- **Lớp 0:** A.
- **Lớp 1:** Các đỉnh có thể đến từ A bằng một cạnh.
- **Lớp 2:** Các đỉnh có đường đi ngắn nhất gồm hai cạnh.
- **Lớp 3:** Các đỉnh có đường đi ngắn nhất gồm ba cạnh.

Lớp ở đây là **khoảng cách theo số cạnh ngắn nhất**, chứ không phải độ sâu của một nhánh tùy ý nếu đồ thị có chu trình hoặc nhiều đường đi đến cùng đỉnh.

Cơ chế giữ đúng thứ tự lớp là **FIFO (First In, First Out)**: trạng thái vào hàng đợi trước được lấy ra trước. Một trạng thái được đưa vào hàng đợi sau khi ta phát hiện nó; các trạng thái được phát hiện từ một đỉnh luôn nằm sau các trạng thái đã chờ trước đó.

Ví dụ một hàng đợi có trạng thái:

```text
Đầu hàng đợi                         Cuối hàng đợi
      ↓                                   ↓
    [ B , C , D , E ]
      ↑
 Lấy ra B trước; các láng giềng mới của B được thêm vào cuối.
```

Nếu dùng **stack LIFO** thay cho queue FIFO, ta đã thay đổi hành vi theo hướng tìm kiếm theo chiều sâu (DFS); các bảo đảm của BFS không còn tự động đúng.

## 3. Ba cấu trúc dữ liệu cốt lõi

### 3.1. Hàng đợi `frontier`

`frontier` chứa các trạng thái **đã phát hiện nhưng chưa mở rộng**. Mở rộng một trạng thái nghĩa là lấy nó ra và xem các láng giềng hợp lệ của nó.

Thao tác cần thiết:

- `enqueue(v)`: thêm trạng thái `v` vào **cuối** hàng đợi.
- `dequeue()`: lấy trạng thái ở **đầu** hàng đợi.

Với Python, `collections.deque` hỗ trợ `append` và `popleft` hiệu quả. Không nên dùng `list.pop(0)` trong vòng lặp lớn vì việc dồn phần tử ở đầu danh sách có thể tốn thời gian tuyến tính.

### 3.2. Tập `visited` — phát hiện một lần

Trong đồ thị có chu trình, trạng thái có thể được tìm thấy nhiều lần, như A → B → A. Nếu không ghi nhận những đỉnh đã phát hiện, BFS sẽ tạo các công việc lặp lại và trên đồ thị vô hạn có thể không bao giờ kết thúc.

Quy tắc thực hành quan trọng:

> **Đánh dấu `visited` ngay khi đưa trạng thái vào hàng đợi**, không đợi đến khi lấy nó ra.

Như vậy, cùng một trạng thái không bị đưa vào hàng đợi nhiều lần qua các nút cha khác nhau. Một số biến thể có thể đánh dấu lúc lấy ra, nhưng cần cơ chế riêng để chặn các mục trùng; thuật toán trong bài dùng quy tắc đánh dấu lúc thêm.

### 3.3. Bảng `parent` — khôi phục đường đi

Chỉ biết đã gặp đích không đủ nếu người dùng cần lộ trình. Ta lưu `parent[v] = u` khi phát hiện đỉnh `v` lần đầu từ `u`. Sau khi gặp đích, đi ngược qua nút cha từ đích về đầu rồi đảo chiều.

Có thể dùng **khóa trong `parent` làm dấu hiệu đã thăm**, khỏi phải giữ đồng thời một tập `visited` riêng. Ví dụ, nếu `parent = {"A": None, "B": "A"}` thì A và B đã được phát hiện.

Điều kiện kỹ thuật: các trạng thái phải có **định danh ổn định**, được so sánh nhất quán; khi dùng từ điển/tập hợp Python, khóa phải *hashable* (chẳng hạn chuỗi, số hoặc tuple không chứa thành phần có thể thay đổi).

## 4. Giả mã BFS cho bài toán tìm đường

Giả sử `start` là trạng thái bắt đầu, `goal` là trạng thái đích và `neighbors(u)` liệt kê các trạng thái kế tiếp hợp lệ theo một thứ tự xác định.

```text
BFS(start, goal):
    queue  ← FIFO chứa start
    parent ← {start: None}          # Cũng là tập trạng thái đã phát hiện

    while queue không rỗng:
        u ← lấy phần tử đầu queue

        if u == goal:
            path ← []
            while u != None:
                thêm u vào cuối path
                u ← parent[u]
            đảo ngược path
            return path

        for v trong neighbors(u):
            if v chưa có trong parent:
                parent[v] ← u
                thêm v vào cuối queue

    return None                    # Đã duyệt hết phần có thể đến nhưng không gặp goal
```

**Từng bước thuật toán:**

1. Đặt trạng thái bắt đầu vào queue và ghi `parent[start] = None`.
2. Nếu queue còn phần tử, lấy phần tử đầu tiên `u`.
3. Nếu `u` là đích, lần theo bảng cha để trả về đường đi.
4. Nếu chưa là đích, xét từng láng giềng `v`. Chỉ với láng giềng **chưa phát hiện**, gán cha và đưa vào cuối queue.
5. Lặp lại. Khi queue rỗng mà chưa gặp đích, trả về **không tìm thấy đường đi** trong phần trạng thái đã khám phá.

Một điểm tinh tế: có thể kiểm tra đích **khi vừa sinh ra** một láng giềng mới hoặc **khi lấy đỉnh khỏi queue** như giả mã trên. Cả hai có thể cho đường đi ngắn nhất theo số cạnh nếu cách xử lý phát hiện nhất quán; thời điểm kết thúc và bảng theo dõi sẽ khác nhau. Trong bài này, mọi ví dụ dùng cách **kiểm tra khi lấy khỏi queue**.

## 5. Ví dụ chạy tay: tìm đường từ A đến G

Xét đồ thị vô hướng sau, với mỗi cạnh có chi phí **1 bước**:

```mermaid
flowchart LR
    A((A)) --- B((B))
    A --- C((C))
    B --- D((D))
    B --- E((E))
    C --- F((F))
    D --- G((G))
    E --- G
    F --- G
```

Danh sách kề (thứ tự láng giềng trong mỗi hàng là thứ tự BFS sẽ xét):

| Đỉnh | Láng giềng |
| --- | --- |
| A | B, C |
| B | A, D, E |
| C | A, F |
| D | B, G |
| E | B, G |
| F | C, G |
| G | D, E, F |

**Khởi tạo**: queue = `[A]`; `parent[A] = None`. Bảng sau ghi queue **sau khi mở rộng** đỉnh ở cột đầu:

| Lần lấy ra | Đỉnh mở rộng | Đỉnh mới được thêm | Queue còn lại sau bước này |
| ---: | --- | --- | --- |
| 1 | A | B, C | [B, C] |
| 2 | B | D, E | [C, D, E] |
| 3 | C | F | [D, E, F] |
| 4 | D | G | [E, F, G] |
| 5 | E | Không có (G đã phát hiện) | [F, G] |
| 6 | F | Không có (G đã phát hiện) | [G] |
| 7 | G | G là đích, kết thúc | [] |

Tại thời điểm D phát hiện G, ta lưu `parent[G] = D`. Những nút E và F cũng nối đến G, nhưng không thay đổi cha của G vì nó **đã được phát hiện**.

Bảng cha cần thiết để khôi phục lời giải:

| Đỉnh | Cha được lưu | Khoảng cách từ A |
| --- | --- | ---: |
| A | Không có | 0 |
| B | A | 1 |
| C | A | 1 |
| D | B | 2 |
| E | B | 2 |
| F | C | 2 |
| G | D | 3 |

Lần ngược cha: G ← D ← B ← A. Đảo chiều, ta được:

```text
A → B → D → G
Số cạnh: 3
Số đỉnh trên đường đi: 4
```

Đây là một **đường đi ngắn nhất theo số cạnh**. Các đường `A → B → E → G` và `A → C → F → G` cũng có 3 cạnh. Kết quả cụ thể phụ thuộc vào **thứ tự xét láng giềng**, nhưng số cạnh tối ưu không đổi.

**Lưu ý:** *Thứ tự thăm* `A, B, C, D, E, F, G` là thứ tự BFS lấy đỉnh ra; nó **không phải** một đường đi liên tục từ A đến G.

## 6. Cài đặt BFS bằng Python

Đây là phiên bản đơn giản cho **đồ thị biểu diễn bằng từ điển danh sách kề**, với đỉnh là chuỗi (có thể dùng các kiểu khóa hashable khác):

```python
from collections import deque


def bfs_shortest_path(graph, start, goal):
    """Trả về đường đi ít cạnh nhất từ start đến goal, hoặc None."""
    queue = deque([start])
    parent = {start: None}

    while queue:
        current = queue.popleft()

        if current == goal:
            path = []
            node = current
            while node is not None:
                path.append(node)
                node = parent[node]
            path.reverse()
            return path

        # graph.get hỗ trợ đỉnh không khai báo danh sách đi ra.
        for neighbor in graph.get(current, []):
            if neighbor not in parent:
                parent[neighbor] = current
                queue.append(neighbor)

    return None


graph = {
    "A": ["B", "C"],
    "B": ["A", "D", "E"],
    "C": ["A", "F"],
    "D": ["B", "G"],
    "E": ["B", "G"],
    "F": ["C", "G"],
    "G": ["D", "E", "F"],
}

path = bfs_shortest_path(graph, "A", "G")
print(path)                     # ['A', 'B', 'D', 'G']
print(len(path) - 1)            # 3 cạnh

assert bfs_shortest_path(graph, "A", "A") == ["A"]
assert bfs_shortest_path(graph, "G", "Z") is None
```

**Vì sao mã đúng cho đồ thị có chu trình?** Ngay sau khi một láng giềng được thêm vào queue, nó trở thành khóa của `parent`. Khi lần sau gặp lại cạnh quay về A hoặc gặp G qua đỉnh khác, vòng lặp bỏ qua nút đã có khóa. Vì vậy mỗi đỉnh có thể vào queue tối đa **một lần**.

**Vì sao trả về `None`?** BFS duyệt hết các đỉnh **có thể đến từ `start`** mà không gặp `goal`. Với đồ thị hữu hạn, đó là kết luận chắc chắn rằng không tồn tại đường đi theo các cạnh được cung cấp.

**Nếu muốn chỉ kiểm tra khả năng tới đích**, thay lệnh khôi phục đường đi bằng `return True` khi gặp đích, và `return False` khi queue rỗng. Nếu muốn khoảng cách ngắn nhất đến **mọi đỉnh có thể đến**, lưu thêm `distance[start] = 0` và đặt `distance[v] = distance[u] + 1` lúc phát hiện `v`; không kết thúc khi gặp một đích duy nhất.

### Đọc cẩn thận hành vi của mã

- Nếu `start == goal`, kết quả là danh sách chỉ có một đỉnh `[start]`; khoảng cách bằng **0**.
- Nếu đỉnh đích không thể đến, kết quả là `None`. Không nên trả đường đi rỗng rồi lặng lẽ coi là một đường đi hợp lệ.
- `graph.get(current, [])` xem một đỉnh chưa liệt kê là đỉnh không có cạnh đi ra. Đây là quy ước của ví dụ; trong ứng dụng thực, có thể cần kiểm tra đầu vào để tránh nhầm dữ liệu thiếu với việc đỉnh không có láng giềng.
- Đồ thị vô hướng phải có các cạnh hai chiều trong danh sách kề; nếu chỉ khai báo một chiều, chương trình sẽ hiểu đó là **đồ thị có hướng**.
- Thứ tự danh sách láng giềng quyết định đường đi được chọn khi có nhiều đường đi cùng độ dài. Sắp xếp thứ tự nếu cần kết quả tái lập được.

## 7. Áp dụng cho mê cung và không gian trạng thái ngầm định

Trong mê cung dạng lưới, ta không nhất thiết phải xây toàn bộ đồ thị. Một **trạng thái** có thể là tọa độ `(r, c)`; các hành động hợp lệ là lên, xuống, trái, phải. Hàm láng giềng chỉ sinh tọa độ **nằm trong lưới và không bị tường chắn**.

Xét bản đồ minh họa:

```text
Hàng\Cột     0   1   2   3
0            S   .   #   .
1            .   .   #   .
2            #   .   .   G

S: bắt đầu tại (0,0)
G: đích tại (2,3)
.: ô đi được
# : tường, không đi qua được
```

Giả sử mỗi lần di chuyển sang một ô kề theo bốn hướng có chi phí 1, không đi chéo và không đi xuyên tường. Một đường đi BFS tìm được là:

```text
(0,0) → (1,0) → (1,1) → (2,1) → (2,2) → (2,3)
   S                                      G
             Tổng cộng: 5 bước
```

Ví dụ có nhiều đường đi 5 bước nếu từ S đi sang phải trước. Việc có thêm tường, thay thứ tự sinh láng giềng hoặc cho phép đi chéo có thể thay đổi kết quả.

Ví dụ hàm sinh láng giềng cho lưới:

```python
grid = [
    "S.#.",
    "..#.",
    "#..G",
]

rows, cols = len(grid), len(grid[0])
start, goal = (0, 0), (2, 3)
directions = [(1, 0), (0, 1), (-1, 0), (0, -1)]


def neighbors_of_cell(cell):
    r, c = cell
    for dr, dc in directions:
        nr, nc = r + dr, c + dc
        if 0 <= nr < rows and 0 <= nc < cols:
            if grid[nr][nc] != "#":
                yield (nr, nc)


def bfs_grid(start, goal):
    queue = deque([start])
    parent = {start: None}

    while queue:
        current = queue.popleft()
        if current == goal:
            path = []
            while current is not None:
                path.append(current)
                current = parent[current]
            return path[::-1]

        for nxt in neighbors_of_cell(current):
            if nxt not in parent:
                parent[nxt] = current
                queue.append(nxt)
    return None


grid_path = bfs_grid(start, goal)
print(grid_path)
# [(0, 0), (1, 0), (1, 1), (2, 1), (2, 2), (2, 3)]
```

Đoạn mã minh họa tái sử dụng `deque` đã import trong ví dụ trước. Trong dự án riêng, cần đặt `from collections import deque` ở đầu tệp và kiểm tra dữ liệu lưới (các hàng có cùng chiều dài, tọa độ đầu/đích hợp lệ và không bị chắn). Mô hình trạng thái có thể mở rộng để lưu **chìa khóa đã nhặt**, **cửa đã mở** hoặc **lượng năng lượng còn lại**; khi đó cùng một vị trí nhưng mang trạng thái tài nguyên khác nhau có thể phải được coi là **hai trạng thái khác nhau**.

## 8. Vì sao BFS tìm được đường đi ít cạnh nhất?

### 8.1. Tính chất thứ tự lớp

Gọi `d(v)` là số cạnh ít nhất cần đi từ `start` đến đỉnh `v`. Tại thời điểm xử lý, BFS lấy các đỉnh khỏi queue theo thứ tự **khoảng cách không giảm**:

1. Ban đầu chỉ có `start` ở khoảng cách 0.
2. Khi lấy một đỉnh ở khoảng cách `k` khỏi queue, tất cả láng giềng mới được phát hiện qua đỉnh này có đường đi gồm `k+1` cạnh và được **thêm vào cuối**.
3. Những đỉnh đã chờ với khoảng cách `k` hoặc `k+1` sẽ được xử lý trước các đỉnh thuộc lớp sâu hơn. Vì vậy BFS không mở rộng lớp `k+2` trước khi hoàn tất lớp `k+1`.

Nếu một đỉnh `v` lần đầu được phát hiện ở độ sâu `k` nhưng thật sự tồn tại đường đi ngắn hơn `j<k`, thì một tiền nhiệm của `v` trên đường đi ngắn đó có thể được khám phá sớm hơn ở độ sâu `j-1`. Theo thứ tự lớp, nó phải đã phát hiện `v` trước; như vậy mâu thuẫn với giả thiết “lần đầu ở độ sâu `k`”. Vì thế **cha được lưu ở lần phát hiện đầu tạo đường đi có số cạnh ít nhất**.

Suy ra: **BFS tối ưu về số bước** khi mọi bước có cùng chi phí. Nếu mỗi cạnh cùng chi phí dương `c`, tổng chi phí bằng `c × số cạnh` nên BFS cũng tối ưu về tổng chi phí.

### 8.2. Tính đầy đủ

Trong **đồ thị hữu hạn**, khi mỗi đỉnh chỉ vào queue một lần, BFS sẽ:

- gặp đích nếu có đường đi từ trạng thái bắt đầu tới đích; hoặc
- duyệt hết các đỉnh có thể đến rồi kết thúc, cho biết không có đường đi.

Trong **cây trạng thái có thể vô hạn**, BFS vẫn tìm được lời giải ở độ sâu hữu hạn `d` nếu **số nhánh của mỗi trạng thái được chặn trên bởi một số hữu hạn `b`** và thuật toán có thể sinh/xử lý từng trạng thái đúng cách. Nếu không có lời giải và không gian là vô hạn, BFS có thể chạy vô hạn. Nếu một đỉnh có vô hạn láng giềng phải liệt kê hết trước khi đi tiếp, ta cũng không thể viện dẫn bảo đảm đầy đủ thông thường.

Lưu ý **đầy đủ** (tìm ra lời giải nếu có) và **tối ưu** (tìm lời giải tốt nhất theo tiêu chí định trước) là hai tính chất khác nhau.

### 8.3. Vì sao BFS không tối ưu trên đồ thị có trọng số?

Giả sử các cạnh có chi phí khác nhau:

```text
A --(10)--> B
 \
  --(1)--> C --(1)--> B
```

Từ A đến B, BFS chọn **A → B**, chỉ **1 cạnh** nhưng chi phí **10**. Đường **A → C → B** dài **2 cạnh**, tổng chi phí chỉ **2**. BFS không tối ưu theo chi phí trong ví dụ này.

Với trọng số **không âm**, thường dùng **Uniform-Cost Search / Dijkstra** để tối ưu tổng chi phí (tùy cách biểu diễn và điều kiện bài toán); nếu có heuristic phù hợp, có thể cân nhắc **A\***. Với những trường hợp đặc biệt như chi phí cạnh chỉ bằng 0 hoặc 1, có biến thể **0–1 BFS** sử dụng deque, nhưng đó là một thuật toán khác với BFS đơn thuần.

Không dùng BFS rồi chỉ “cộng tổng trọng số của đường đã tìm” để kết luận đó là đường có **chi phí nhỏ nhất**.

## 9. Độ phức tạp và chi phí bộ nhớ

### 9.1. Đồ thị hữu hạn được biểu diễn bằng danh sách kề

Gọi `V` là tập đỉnh, `E` là tập cạnh. Với cách cài đặt dùng `deque` và `parent` (hay `visited`) để mỗi đỉnh vào queue tối đa một lần:

| Tài nguyên | Độ phức tạp | Lý do |
| --- | --- | --- |
| **Thời gian** | `O(|V|+|E|)` | Mỗi đỉnh được lấy ra tối đa một lần; quét các danh sách kề tổng cộng theo số cạnh được biểu diễn |
| **Bộ nhớ phụ** | `O(|V|)` | Queue và bản đồ cha giữ tối đa số đỉnh đã phát hiện |

Với đồ thị vô hướng, mỗi cạnh thường xuất hiện trong hai danh sách kề, nhưng chỉ tạo một hệ số 2 nên không đổi bậc `O(|V|+|E|)`. Chi phí bộ nhớ để **lưu đầu vào đồ thị** là `O(|V|+|E|)` nếu tính cả danh sách kề; bảng trên nói về bộ nhớ **phụ trợ của BFS**.

Nếu tìm thấy đích sớm, BFS có thể không cần duyệt toàn bộ đồ thị. `O(|V|+|E|)` là **cận trên trường hợp xấu nhất**. Nếu đồ thị quá lớn nhưng chỉ sinh trạng thái khi cần, cận theo toàn bộ `V,E` có thể không phản ánh áp lực thực tế ở từng độ sâu.

### 9.2. Không gian trạng thái ngầm định

Giả sử trung bình mỗi trạng thái sinh khoảng `b` nhánh và lời giải nông nhất ở độ sâu `d`. Một cây tìm kiếm không gộp trạng thái trùng có số nút theo lớp:

```text
Lớp 0:         1
Lớp 1:         b
Lớp 2:         b²
...
Lớp d:         b^d
```

Tổng số nút đến lớp `d` bằng `1+b+b²+⋯+b^d`, tăng rất nhanh theo `d`. Với chiến lược **kiểm tra đích khi lấy khỏi queue**, thuật toán có thể đã sinh một phần lớn lớp `d+1` trước khi lấy đích cuối lớp `d`, nên **thời gian và bộ nhớ trong trường hợp xấu nhất có thể ở bậc `O(b^{d+1})`** (khi `b>1` và không có trạng thái trùng được gộp). Các cách đếm khác, chẳng hạn kiểm tra đích ngay lúc sinh hoặc chỉ xét đầy đủ đến lớp `d`, thường biểu diễn lượng nút theo `O(b^d)`; cần nêu rõ quy ước.

**Điểm yếu lớn của BFS là bộ nhớ frontier**: số trạng thái ở các lớp rộng có thể tăng theo cấp số nhân. Ví dụ cây nhị phân lý tưởng có `2^{20}=1.048.576` nút ở riêng lớp 20, chưa tính các nút trước đó. Trong thực tế, trạng thái trùng, các ràng buộc và việc dừng sớm có thể giảm số nút; ngược lại mỗi trạng thái chiếm nhiều bộ nhớ nếu lưu cả lịch sử đường đi.

Để tiết kiệm, hãy lưu **một cha mỗi trạng thái** thay vì sao chép toàn bộ đường đi vào từng mục hàng đợi; chỉ khôi phục đường đi khi biết đích. Nếu không cần đường đi, có thể bỏ bảng cha và chỉ giữ tập `visited` hoặc khoảng cách cần thiết.

## 10. BFS, DFS và các chiến lược liên quan

| Phương pháp | Thứ tự ưu tiên | Đảm bảo tìm đường ít cạnh nhất? | Khi nào hữu ích |
| --- | --- | --- | --- |
| **BFS** | Đỉnh ở độ sâu thấp hơn trước; queue FIFO | **Có**, với chi phí cạnh bằng nhau | Tìm số bước ngắn nhất, duyệt theo lớp, tìm các đỉnh trong `k` bước |
| **DFS** | Đi sâu theo một nhánh trước; stack hoặc đệ quy | **Không** nói chung | Duyệt có chi phí bộ nhớ nhỏ hơn trên nhiều cây, phát hiện cấu trúc và làm bài toán quay lui |
| **Uniform-Cost Search / Dijkstra** | Đường có tổng chi phí đã biết thấp nhất trước | Tối ưu chi phí với giả định phù hợp về trọng số không âm | Đường đi có trọng số, mỗi hành động có chi phí khác nhau |
| **A\*** | Ưu tiên `f(n)=g(n)+h(n)` | Có khi heuristic và điều kiện áp dụng phù hợp | Tìm đường theo chi phí khi có ước lượng khoảng cách còn lại tốt |

**DFS** có thể tìm rất nhanh nếu may mắn đi đúng nhánh, nhưng dễ đi sâu vào nhánh dài hoặc vô hạn; trên đồ thị có chu trình, DFS cũng cần cơ chế đánh dấu. BFS phải giữ nhiều trạng thái theo lớp, nhưng cho kết quả ít bước nhất trong điều kiện thích hợp.

Một số biến thể đáng biết:

- **Multi-source BFS:** cho tất cả nguồn vào queue ngay từ đầu với khoảng cách 0; trả về khoảng cách từ mỗi trạng thái đến **nguồn gần nhất theo số cạnh**.
- **Bidirectional BFS:** tìm từ cả đầu và đích, gặp nhau ở giữa; có thể giảm mạnh số trạng thái khi đồ thị rộng. Cần có khả năng đi ngược hoặc sinh tiền nhiệm đúng và phối hợp hai phía để vẫn bảo đảm tối ưu.
- **BFS theo lớp:** xử lý số mục hiện tại trong queue như một lớp để đo khoảng cách hoặc số lần biến đổi; bản chất vẫn là FIFO.
- **Tìm đường đến nhiều mục tiêu:** nếu mọi đích hợp lệ đều có giá trị như nhau, BFS kết thúc ở **đích đầu tiên được lấy ra** sẽ cho một đích gần nhất theo số cạnh.

Mỗi biến thể đòi hỏi xác định đúng mô hình trạng thái và tiêu chí kết thúc; không nên áp dụng như một thủ thuật bất kể điều kiện bài toán.

## 11. Những lỗi triển khai phổ biến và cách kiểm tra

| Lỗi | Hệ quả | Cách tránh |
| --- | --- | --- |
| Dùng stack thay vì queue | Chuyển sang hành vi DFS, mất bảo đảm đi theo lớp | Dùng FIFO, ví dụ `deque.popleft()` |
| Không theo dõi đã phát hiện | Đồ thị có chu trình gây lặp nhiều lần hoặc không dừng | Dùng `visited`/`parent` để đánh dấu ngay khi thêm queue |
| Chỉ đánh dấu lúc lấy ra mà không chặn bản sao | Cùng đỉnh vào queue nhiều lần, tốn thời gian/bộ nhớ | Chỉ enqueue khi chưa từng phát hiện |
| Bất cẩn khi khôi phục nút cha | Đường đi ngược hoặc thiếu trạng thái bắt đầu | Đặt `parent[start]=None`, đi ngược từ đích rồi đảo |
| Nhầm số đỉnh với số cạnh | Báo độ dài đường đi sai 1 | Đường đi gồm `m` đỉnh có `m-1` cạnh |
| Nhầm thứ tự duyệt với đường đi | In ra một dãy có các bước nhảy không hợp lệ | Trả về chuỗi từ bảng `parent` |
| Không định nghĩa trạng thái đầy đủ | Gộp nhầm hai tình huống cùng vị trí nhưng khác tài nguyên | Đưa mọi thông tin ảnh hưởng đến hành động tương lai vào khóa trạng thái |
| Coi cạnh có trọng số là cùng chi phí | Đường ít cạnh không phải đường rẻ nhất | Dùng UCS/Dijkstra hoặc thuật toán phù hợp |
| Quên trường hợp đích không đến được | Vòng lặp hoặc trả giá trị khó diễn giải | Khi queue rỗng, trả `None`/thông báo không có đường |
| Xét láng giềng không ổn định | Thứ tự đường đi thay đổi giữa các lần chạy | Quy định thứ tự cạnh/láng giềng khi cần tái lập |

Khi kiểm thử cài đặt BFS, nên chuẩn bị ít nhất các ca: (1) bắt đầu trùng đích, (2) đường đi thẳng, (3) đồ thị có chu trình, (4) nhiều đường ngắn nhất, (5) đích không thể đến, (6) đỉnh không có láng giềng và (7) lưới có tường.

## 12. Ví dụ ứng dụng và giới hạn trong AI/ML

**Tìm kiếm trong mạng liên kết.** Nếu mỗi đường nối tương đương một “bước”, BFS tìm số kết nối ít nhất giữa hai nút, duyệt những người nằm trong 2 hoặc 3 bậc liên hệ, hoặc kiểm tra các thành phần liên thông theo cạnh không trọng số.

**Tìm chuỗi thao tác ngắn nhất.** Với một trò chơi nhỏ hoặc quy trình có trạng thái hữu hạn, mỗi trạng thái là cấu hình hiện tại, mỗi hành động tạo một trạng thái khác, BFS tìm chuỗi ít thao tác nhất để đạt điều kiện đích. Ví dụ muốn biến cấu hình ban đầu thành cấu hình mục tiêu bằng các thao tác hợp lệ; cần mã hóa đầy đủ cấu hình và tránh lặp.

**Robot trên lưới ô vuông.** Với chuyển động từng ô cùng chi phí, BFS tìm lộ trình ít bước, có thể coi tường là ô không hợp lệ. Khi phải xét quãng đường thực, vùng nguy hiểm, thời gian hoặc pin khác nhau, cần mô hình chi phí và thuật toán khác.

**Tiền xử lý dữ liệu dạng đồ thị.** BFS có thể lấy vùng lân cận `k` bước, tính khoảng cách không trọng số, khám phá phần đồ thị có thể đến hoặc tạo đặc trưng về kết nối. Tuy nhiên, dùng những đặc trưng này trong học máy vẫn cần **chia dữ liệu train/test hợp lý và tránh rò rỉ**. Ví dụ nếu đồ thị chứa quan hệ hình thành sau thời điểm cần dự đoán, việc dùng toàn bộ đồ thị để xây đặc trưng có thể đưa thông tin tương lai vào mô hình.

**So với mô hình học máy**, BFS giải bài toán nhờ **quy tắc chuyển trạng thái được xác định trước**; nó không phải thuật toán tự học xác suất hay trọng số từ dữ liệu. Nếu bài toán cần dự đoán một biến chưa biết từ ví dụ lịch sử, học máy có thể hợp lý hơn. Nếu mô hình chuyển trạng thái rõ ràng và tiêu chí là ít bước nhất, BFS là baseline hữu ích để so sánh với những hướng giải phức tạp hơn.

Trong thực tế, việc đánh giá một phương án cần xem thêm **số trạng thái đã mở rộng, dung lượng bộ nhớ, thời gian chạy, tính hợp lệ của lời giải và chất lượng đường đi theo đúng thước đo chi phí**. Không dùng độ dài đường đi thấp để che đi việc thuật toán không thể chạy với kích thước bài toán thực tế.

## 13. Bài tập tự luyện

Các bài sau độc lập về dữ liệu và giả định. Hãy tự giải trước khi xem phần đối chiếu.

### Bài 1 — Thứ tự mở rộng và đường đi

Cho đồ thị **có hướng** với danh sách kề theo đúng thứ tự:

```text
S: [A, B]
A: [C]
B: [D, E]
C: [F]
D: [F]
E: []
F: []
```

Chạy BFS từ `S`, kiểm tra đích **khi lấy đỉnh khỏi queue** với đích `F`. Hãy ghi: (a) thứ tự các đỉnh được lấy khỏi queue trước khi kết thúc; (b) đường đi do bảng cha trả về; (c) số cạnh của đường đi.

### Bài 2 — Vì sao cần visited?

Cho đồ thị vô hướng chỉ gồm ba cạnh `A—B`, `B—C`, `C—A`. Nếu từ A cứ đưa mọi láng giềng vào queue mà **không ghi nhận đỉnh đã phát hiện**, điều gì xảy ra khi đích `Z` không tồn tại? Hãy sửa quy trình bằng một nguyên tắc.

### Bài 3 — Đường ít cạnh hay chi phí nhỏ?

Cho ba cạnh có hướng:

```text
S --(8)--> G
S --(2)--> A
A --(1)--> G
```

Đường nào ít cạnh nhất? Đường nào ít **tổng chi phí** nhất? Có nên dùng BFS để chọn đường chi phí thấp nhất không?

### Bài 4 — Độ phức tạp và bộ nhớ

Một đồ thị hữu hạn có 200 đỉnh và 900 cạnh có hướng, được lưu bằng danh sách kề. Với BFS dùng deque và đánh dấu mỗi đỉnh lúc thêm queue, hãy nêu cận thời gian và bộ nhớ theo `V`, `E`; giải thích vì sao không phải `O(V^2)` do queue. Đường đi trả về gồm 6 đỉnh thì có bao nhiêu cạnh?

### Bài 5 — Biểu diễn trạng thái đúng

Robot đi trong một mê cung có cửa khóa. Robot có thể nhặt một chìa khóa ở một ô, quay lại ô cũ và sau đó mới mở được cửa. Nếu dùng tọa độ `(r,c)` làm toàn bộ khóa trong `visited`, có rủi ro gì? Hãy đề xuất cấu trúc trạng thái để BFS xử lý đúng.

### Gợi ý tự đối chiếu

1. Các lần lấy ra: **S, A, B, C, D, E, F**. Khi lấy A ra, C được phát hiện; khi lấy B ra, D rồi E được phát hiện; khi lấy C ra, F được phát hiện đầu tiên. Do đó bảng cha trả **S → A → C → F**, có **3 cạnh**. Đường `S → B → D → F` cũng dài 3 cạnh nhưng không được chọn với thứ tự láng giềng đã cho.
2. Các đỉnh A, B, C liên tục sinh lại nhau qua chu trình nên queue có thể không bao giờ rỗng, dù không hề có Z. Đánh dấu đã phát hiện **ngay lúc enqueue**; chỉ enqueue một đỉnh chưa từng phát hiện.
3. Ít cạnh nhất: **S → G**, 1 cạnh, chi phí 8. Ít chi phí nhất: **S → A → G**, 2 cạnh, tổng chi phí 3. BFS thông thường **không** bảo đảm chọn đường rẻ nhất; cân nhắc Dijkstra/UCS với trọng số không âm.
4. Thời gian **`O(V+E)`**, bộ nhớ phụ **`O(V)`**; với danh sách kề và deque, mỗi đỉnh được vào/ra queue tối đa một lần và tổng số láng giềng được quét tỷ lệ với số cạnh. Đường gồm 6 đỉnh có **5 cạnh**.
5. Cùng tọa độ nhưng **chưa có chìa khóa** và **đã có chìa khóa** cho phép những hành động tương lai khác nhau. Có thể mã hóa trạng thái `(r, c, has_key)`, trong đó `has_key` là Boolean. Nếu nhiều chìa khóa, cân nhắc tập hoặc bitmask chìa khóa trong trạng thái.

## Ghi nhớ

BFS là chiến lược **tìm theo từng lớp số bước** nhờ **hàng đợi FIFO**. Ba yếu tố cần nắm chắc là **frontier**, **visited/parent** và **goal test**. Trên đồ thị hữu hạn, BFS đánh dấu mỗi đỉnh khi phát hiện, tránh lặp qua chu trình và có thời gian `O(V+E)` với danh sách kề. Khi các bước có cùng chi phí, đường đi tìm được là một **đường đi ngắn nhất theo số cạnh**; khi chi phí các cạnh khác nhau, phải đổi tiêu chí và có thể cần thuật toán khác. Giá trị lớn nhất của BFS trong AI là giúp ta làm rõ **trạng thái, hành động, đích, thước đo chi phí và điều kiện đảm bảo lời giải** trước khi chọn cách giải bài toán thực tế.
