# Iterative deepening A-star và giảm yêu cầu bộ nhớ

Hãy tưởng tượng một robot phải tìm chuỗi thao tác để chuyển từ trạng thái ban đầu tới trạng thái đích. Ta biết mỗi thao tác tốn một lượng chi phí nhất định, và có một hàm ước lượng chi phí còn lại. **A\*** thường rất hiệu quả vì dùng ước lượng đó để ưu tiên các trạng thái triển vọng, nhưng phải lưu một **frontier** (tập trạng thái chờ xét) và thường cả bảng trạng thái đã tìm thấy. Khi không gian trạng thái lớn, bộ nhớ có thể hết trước khi thuật toán tìm được lời giải.

**Iterative Deepening A\*** (**IDA\***, tìm kiếm A\* sâu dần theo ngưỡng) giải quyết một phần khó khăn này: thay vì giữ một hàng đợi ưu tiên lớn như A\*, IDA\* tìm theo chiều sâu, chỉ đi vào những trạng thái thỏa **ngưỡng chi phí ước lượng** hiện tại, rồi tăng ngưỡng và tìm lại khi cần. Đổi lại, nó có thể phải mở rộng lại nhiều trạng thái đã xét ở những vòng trước.

Đây là bài trong chương **Tìm kiếm heuristic** của module **AI_MACHINE_LEARNING**. Phạm vi module là chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; đồng thời chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh các mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Với những bài toán có quy tắc chuyển trạng thái rõ ràng, IDA\* là một phương pháp giải bằng **tìm kiếm có heuristic**, không đòi hỏi phải huấn luyện một mô hình dự đoán. Việc chọn heuristic, đo số nút được mở rộng và kiểm tra chất lượng lời giải vẫn sử dụng cùng tư duy đánh giá thực nghiệm như khi so sánh mô hình AI.

Sau bài này, bạn có thể:

- Nêu khác biệt giữa A\*, tìm kiếm sâu dần theo độ sâu (**IDDFS**) và IDA\*.
- Hiểu chính xác vai trò của `g(n)`, `h(n)`, `f(n)` và ngưỡng `T`.
- Mô phỏng các lượt IDA\*, tính **ngưỡng kế tiếp bằng giá trị `f` nhỏ nhất vượt ngưỡng**.
- Cài đặt IDA\* bằng tìm kiếm theo chiều sâu có cắt ngưỡng và phát hiện chu trình trên đường hiện tại.
- Giải thích khi nào thuật toán đầy đủ, tối ưu và tiết kiệm bộ nhớ; khi nào phải trả giá bằng việc tìm lặp lại.
- Đánh giá tính phù hợp của IDA\* với bài toán thực tế trước khi triển khai.

## 1. Nhắc lại mô hình bài toán tìm kiếm có heuristic

Một bài toán tìm kiếm được mô tả bằng:

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Trạng thái** `s` | Hệ thống đang ở tình huống nào? | Vị trí robot và các công tắc đã bật |
| **Trạng thái bắt đầu** `s_0` | Bắt đầu ở đâu? | Robot ở ô A |
| **Trạng thái đích** | Điều kiện nào cho biết đã thành công? | Robot tới ô G |
| **Phép chuyển** `s\to s'` | Thao tác hợp lệ nào tạo ra trạng thái tiếp theo? | Đi một ô hoặc bật công tắc |
| **Chi phí bước** `c(s,s')` | Mỗi phép chuyển tốn bao nhiêu? | Thời gian, năng lượng hoặc số thao tác |
| **Heuristic** `h(s)` | Ước lượng chi phí còn lại tới đích là bao nhiêu? | Khoảng cách Manhattan nhân chi phí bước tối thiểu |

Điểm phân biệt quan trọng: **đường đi ngắn nhất theo số bước** không luôn là **đường đi rẻ nhất theo tổng chi phí**. Nếu mọi cạnh đều có chi phí 1, hai khái niệm trùng nhau. Với các cạnh khác trọng số, tìm kiếm tối ưu phải dùng đúng tổng chi phí.

Một nút tìm kiếm `n` đại diện cho một trạng thái kèm đường đi đến trạng thái đó. Các đại lượng:

$$
\begin{aligned}
g(n)&=\text{chi phí đã đi từ đầu đến }n,\\
h(n)&=\text{ước lượng chi phí còn lại từ }n\text{ đến đích},\\
f(n)&=g(n)+h(n).
\end{aligned}
$$

| Đại lượng | Biết từ đâu? | Vai trò |
| --- | --- | --- |
| `g(n)` | Cộng các chi phí cạnh trên đường đã chọn | Phần chi phí **đã phát sinh** |
| `h(n)` | Hàm heuristic dựa vào cấu trúc bài toán | Phần chi phí **ước lượng còn lại** |
| `f(n)` | Tổng `g(n)+h(n)` | Ước lượng tổng chi phí của lời giải đi qua `n` |

Ví dụ, nếu robot đã tiêu tốn 7 đơn vị năng lượng và heuristic dự đoán còn ít nhất 4 đơn vị, thì `f(n)=7+4=11`. Ta cần phân biệt con số này với **chi phí thực tế của một đường hoàn chỉnh**, vốn chỉ biết sau khi tìm ra đường tới đích.

### Heuristic chấp nhận được và nhất quán

**Heuristic chấp nhận được (admissible)** không đánh giá cao hơn chi phí tối ưu thực sự còn lại:

$$
0\le h(n)\le h^*(n),\qquad h(\text{goal})=0,
$$

trong đó `h^*(n)` là chi phí nhỏ nhất từ `n` đến một đích. Điều kiện này làm `f(n)` trở thành **cận dưới** của chi phí lời giải đi qua `n`, với đường đi đến `n` đang được xét.

**Heuristic nhất quán (consistent/monotone)** thỏa, với mọi cạnh có chi phí `c(u,v)`:

$$
h(u)\le c(u,v)+h(v),\qquad h(\text{goal})=0.
$$

Từ đó suy ra `f(v)\ge f(u)` khi đi theo một đường, vì:

$$
f(v)=g(u)+c(u,v)+h(v)\ge g(u)+h(u)=f(u).
$$

Tính nhất quán thường giúp quá trình cắt ngưỡng dễ dự đoán hơn. **Tính chấp nhận được là điều kiện then chốt cho bảo đảm tối ưu của IDA\* cơ bản trong những giả định sẽ nêu ở mục 7; nhất quán là điều kiện mạnh hơn, không bắt buộc trong chứng minh tối ưu dạng tìm kiếm cây.**

## 2. IDA\* hình thành từ hai ý tưởng nào?

**A\*** thường lấy từ **hàng đợi ưu tiên** trạng thái có `f(n)` nhỏ nhất để mở rộng trước. Điều này tiết kiệm nhiều lần mở rộng nhưng cần lưu các trạng thái đang chờ, cùng thông tin tránh mở rộng trùng nếu tìm kiếm trên đồ thị.

**IDDFS (Iterative Deepening Depth-First Search)** chạy DFS với giới hạn độ sâu 0, 1, 2, ... cho đến khi tìm thấy đích. Cách làm này giữ ít trạng thái cùng lúc nhưng giới hạn theo **số cạnh**, nên không trực tiếp xử lý tổng chi phí khác nhau.

**IDA\*** kết hợp hai hướng trên:

1. Dùng **DFS** để chỉ giữ nhánh tìm kiếm đang đi.
2. Giới hạn không theo độ sâu mà theo **`f(n)=g(n)+h(n)`**.
3. Nếu chưa tìm thấy đích, **nâng ngưỡng** để xét thêm những nút đã bị cắt ở vòng trước.

Do vậy, IDA\* **không lấy nút nhỏ nhất toàn cục từ một priority queue** như A\*. Nó thực hiện **nhiều vòng DFS**, và trong từng vòng chỉ mở rộng nút nếu giá trị `f` không vượt ngưỡng.

### Quy tắc cắt ngưỡng

Trong một vòng với ngưỡng `T`:

- Nếu `f(n)>T`: **dừng mở rộng nhánh này**, ghi nhận giá trị `f(n)` vừa vượt ngưỡng.
- Nếu `f(n)\le T`: nút đủ điều kiện để xét đích, sau đó tiếp tục sinh trạng thái kế tiếp.
- Nếu gặp đích với `f(n)\le T`: có thể trả về đường đi. Khi `h(\text{goal})=0`, giá trị `f` tại đích chính là chi phí thực `g`.
- Nếu hết các nhánh mà chưa có đích: ngưỡng kế tiếp là **giá trị `f` nhỏ nhất trong các nút bị cắt**.

Công thức:

$$
T_{\mathrm{next}}=
\min\{f(n)\mid f(n)>T,\;n\text{ đã được gặp trong vòng hiện tại}\}.
$$

Không có quy tắc chung “cộng thêm 1” cho ngưỡng. Chi phí cạnh và heuristic có thể là số không nguyên, nên một bước tăng cố định sẽ gây nhiều vòng lặp thừa hoặc bỏ qua các điểm ngưỡng cần thiết.

## 3. Giả mã IDA\*: DFS có ngưỡng `f`

Thuật toán dưới đây dùng **tập trạng thái nằm trên đường hiện tại** (`on_path`) để không đi vòng lại một trạng thái ngay trong cùng đường. Nó không lưu một tập `visited` vĩnh viễn chứa mọi trạng thái đã gặp.

```text
IDA_STAR(start):
    T ← h(start)
    path ← [start]
    on_path ← {start}

    lặp:
        result ← DFS_LIMIT(start, g=0, T)
        nếu result == FOUND:
            trả path và tổng chi phí của đường đi
        nếu result == +∞:
            trả "không tìm được lời giải"
        T ← result

DFS_LIMIT(node, g, T):
    f ← g + h(node)
    nếu f > T:
        trả f                          # Giá trị vượt ngưỡng

    nếu node là đích:
        trả FOUND

    min_exceeded ← +∞
    cho mỗi (next, step_cost) trong successors(node):
        nếu next không thuộc on_path:
            thêm next vào path và on_path
            result ← DFS_LIMIT(next, g + step_cost, T)

            nếu result == FOUND:
                trả FOUND             # Giữ nguyên path có lời giải

            min_exceeded ← min(min_exceeded, result)
            xóa next khỏi path và on_path

    trả min_exceeded
```

**Đọc kỹ thứ tự kiểm tra:** so `f>T` **trước**, rồi mới kiểm tra đích. Với `h(\text{goal})=0`, điều này tránh nhận một đường đích có chi phí cao hơn ngưỡng cho phép.

Trong mỗi vòng DFS, những nút đã xét ở **vòng trước sẽ được xét lại** nếu vẫn nằm dưới ngưỡng mới. Chính việc không giữ toàn bộ frontier/closed set giúp tiết kiệm bộ nhớ, nhưng cũng tạo ra công việc lặp.

### Vì sao chỉ ngăn chu trình trên đường hiện tại?

Nếu hai nhánh khác nhau dẫn đến cùng trạng thái, chúng có thể có **chi phí `g` khác nhau**. Một bảng `visited` toàn cục chỉ ghi “đã gặp trạng thái X” và bỏ qua mọi đường về sau có thể loại nhầm **đường đi rẻ hơn**.

Trong cách cài đặt cơ bản, ta chỉ cấm trạng thái xuất hiện **lặp lại trên cùng đường đi**. Với các cạnh có chi phí dương, đường đi tối ưu không chứa chu trình, vì bỏ chu trình sẽ giảm tổng chi phí. Trạng thái đó vẫn có thể được khám phá từ một nhánh khác hoặc từ vòng lặp ngưỡng tiếp theo.

Có những biến thể dùng **transposition table** hoặc lưu **chi phí tốt nhất** để giảm việc duyệt lặp, nhưng phải thiết kế điều kiện cập nhật và mở lại nút cẩn thận. Chúng thường làm **tăng bộ nhớ**, và nếu cắt nhánh không đúng có thể làm mất tính tối ưu.

## 4. Chạy tay trên đồ thị có trọng số

Cho đồ thị **có hướng** từ S đến G. Mỗi cạnh ghi số đơn vị chi phí:

```mermaid
flowchart LR
    S((S)) -->|2| A((A))
    S -->|3| B((B))
    A -->|2| C((C))
    A -->|4| D((D))
    B -->|2| E((E))
    B -->|8| G((G))
    C -->|4| G
    D -->|3| G
    E -->|4| G
```

Danh sách trạng thái kế tiếp được xét theo thứ tự:

| Nút | Các phép chuyển (đích, chi phí) | Heuristic `h` |
| --- | --- | ---: |
| S | A (2), B (3) | 6 |
| A | C (2), D (4) | 5 |
| B | E (2), G (8) | 5 |
| C | G (4) | 4 |
| D | G (3) | 2 |
| E | G (4) | 3 |
| G | Không có | 0 |

Các giá trị heuristic đều **không vượt chi phí tối ưu còn lại** và còn **nhất quán** trong ví dụ này. Chẳng hạn từ C tới G tốn 4 nên `h(C)=4`; từ A có đường A → C → G tốn 6 nên `h(A)=5\le6`; chi phí ngắn nhất S → A → C → G là 8 nên `h(S)=6\le8`.

### Vòng 1 — ngưỡng `T=6`

Khởi tạo `T=h(S)=6`:

| Nút được xét | `g` | `h` | `f=g+h` | Hành động |
| --- | ---: | ---: | ---: | --- |
| S | 0 | 6 | 6 | Cho phép mở rộng |
| A | 2 | 5 | 7 | Cắt nhánh, ghi 7 |
| B | 3 | 5 | 8 | Cắt nhánh, ghi 8 |

Không gặp G. Giá trị vượt ngưỡng **nhỏ nhất** là 7:

$$T_{\mathrm{next}}=\min(7,8)=7.$$

### Vòng 2 — ngưỡng `T=7`

DFS bắt đầu **lại từ S**:

| Nút được xét | `g` | `h` | `f` | Hành động |
| --- | ---: | ---: | ---: | --- |
| S | 0 | 6 | 6 | Mở rộng |
| A | 2 | 5 | 7 | Mở rộng |
| C | 4 | 4 | 8 | Cắt, ghi 8 |
| D | 6 | 2 | 8 | Cắt, ghi 8 |
| B | 3 | 5 | 8 | Cắt, ghi 8 |

Không gặp G. Ngưỡng tiếp theo là **8**, vì đó là giá trị `f` nhỏ nhất lớn hơn 7 được quan sát.

### Vòng 3 — ngưỡng `T=8`

| Nút được xét | `g` | `h` | `f` | Hành động |
| --- | ---: | ---: | ---: | --- |
| S | 0 | 6 | 6 | Mở rộng |
| A | 2 | 5 | 7 | Mở rộng |
| C | 4 | 4 | 8 | Mở rộng |
| G | 8 | 0 | 8 | Đạt đích, kết thúc |

Kết quả:

```text
Ngưỡng đã dùng: 6 → 7 → 8
Đường đi:      S → A → C → G
Chi phí:       2 + 2 + 4 = 8
```

Đường S → A → D → G có chi phí 9; S → B → E → G cũng tốn 9; S → B → G tốn 11. Đường tìm được có **chi phí nhỏ nhất** là 8.

**Điểm cần quan sát:** S xuất hiện ở **cả ba vòng**; A cũng xuất hiện nhiều lần. IDA\* chủ động đánh đổi các lần mở rộng lặp lại lấy việc **không phải giữ tất cả nút đang chờ của các lớp tìm kiếm**.

## 5. Cài đặt Python đầy đủ

Đoạn mã dưới đây nhận đồ thị danh sách kề `graph[u] = [(v, cost), ...]`, trạng thái bắt đầu/đích và bảng heuristic `h`. Nó trả về **(đường đi, tổng chi phí, các ngưỡng đã chạy)**, hoặc `(None, None, các ngưỡng)` nếu không có lời giải trong đồ thị hữu hạn đã cung cấp.

Giả định đầu vào:

- Đồ thị hữu hạn, các trạng thái biểu diễn bằng khóa có thể băm (*hashable*).
- Mọi chi phí cạnh **dương**; heuristic trả về số hữu hạn, không âm, `h(goal)=0`, và để bảo đảm tối ưu thì cần **admissible**.
- Bảng `h` có giá trị cho mọi trạng thái có thể được sinh.

```python
from math import inf


def ida_star(graph, start, goal, h):
    """Tìm đường ít tổng chi phí bằng IDA*.

    graph: {state: [(next_state, positive_cost), ...]}
    h:     {state: nonnegative_heuristic}
    Trả về (path, cost, thresholds) hoặc (None, None, thresholds).
    """
    if start not in h:
        raise ValueError("Heuristic thiếu trạng thái bắt đầu")

    for node, edges in graph.items():
        if node not in h:
            raise ValueError(f"Heuristic thiếu trạng thái {node!r}")
        for nxt, cost in edges:
            if cost <= 0:
                raise ValueError("Ví dụ này yêu cầu chi phí cạnh dương")
            if nxt not in h:
                raise ValueError(f"Heuristic thiếu trạng thái {nxt!r}")

    threshold = h[start]
    path = [start]
    on_path = {start}
    thresholds = []
    found_cost = None
    FOUND = object()                 # Phân biệt tìm thấy với số f vượt ngưỡng

    def dfs_limited(node, g, bound):
        nonlocal found_cost
        f = g + h[node]

        if f > bound:
            return f               # Ghi lại ngưỡng có thể xét sau
        if node == goal:
            found_cost = g
            return FOUND

        smallest_exceeded = inf
        for nxt, step_cost in graph.get(node, []):
            if nxt in on_path:      # Chỉ chặn chu trình trên nhánh hiện tại
                continue

            path.append(nxt)
            on_path.add(nxt)
            result = dfs_limited(nxt, g + step_cost, bound)

            if result is FOUND:
                return FOUND       # Giữ path đầy đủ để trả về

            smallest_exceeded = min(smallest_exceeded, result)
            on_path.remove(nxt)
            path.pop()

        return smallest_exceeded

    while True:
        thresholds.append(threshold)
        result = dfs_limited(start, 0, threshold)

        if result is FOUND:
            return path.copy(), found_cost, thresholds
        if result == inf:
            return None, None, thresholds

        threshold = result          # min f đã vượt ngưỡng, không phải +1


graph = {
    "S": [("A", 2), ("B", 3)],
    "A": [("C", 2), ("D", 4)],
    "B": [("E", 2), ("G", 8)],
    "C": [("G", 4)],
    "D": [("G", 3)],
    "E": [("G", 4)],
    "G": [],
}
h = {"S": 6, "A": 5, "B": 5, "C": 4,
     "D": 2, "E": 3, "G": 0}

path, cost, limits = ida_star(graph, "S", "G", h)
print(path)                         # ['S', 'A', 'C', 'G']
print(cost)                         # 8
print(limits)                       # [6, 7, 8]

assert path == ["S", "A", "C", "G"]
assert cost == 8
assert limits == [6, 7, 8]

# Một đồ thị nhỏ không có đường từ S đến Z:
disconnected = {"S": [("A", 1)], "A": [], "Z": []}
h2 = {"S": 0, "A": 0, "Z": 0}
assert ida_star(disconnected, "S", "Z", h2)[0] is None
```

Lưu ý cách cài đặt: `path` và `on_path` giữ **đường hiện tại**; nếu một nhánh thất bại thì phần tử cuối được xóa khi quay lui. Nếu tìm thấy đích, thuật toán trả ngay và giữ nguyên đường lời giải. Không sao chép cả đường đi cho mỗi nút, vì như vậy sẽ tăng đáng kể lượng cấp phát bộ nhớ.

**Giới hạn thực tế của mã:** Đây là cài đặt phục vụ học thuật, sử dụng **đệ quy**. Với lời giải rất sâu, Python có thể gặp giới hạn độ sâu đệ quy hoặc tốn chi phí tạo khung gọi. Khi cần làm việc với trạng thái sâu hàng chục nghìn bước, nên chuyển sang **stack DFS tường minh**. Mã cũng chưa xử lý các vấn đề kỹ thuật như `NaN`, heuristic vô hạn, tràn số, so sánh dấu phẩy động gần ngưỡng hoặc tìm kiếm trong không gian trạng thái sinh động; ứng dụng thật cần kiểm tra đầu vào và triển khai theo đặc điểm miền.

## 6. Vì sao IDA\* tiết kiệm bộ nhớ?

Trong A\*, hàng đợi ưu tiên thường chứa nhiều nút chờ mở rộng cùng lúc. Trên một cây tìm kiếm có hệ số phân nhánh `b`, số nút ở độ sâu `d` có thể đạt `b^d`. Ví dụ với `b=4` và `d=12`, riêng lớp 12 của cây đầy đủ có:

$$4^{12}=16\,777\,216\text{ nút}.$$

Đây **không phải** dự đoán chính xác A\* sẽ lưu 16 triệu nút trong mọi bài toán; nó cho thấy quy mô có thể tăng rất nhanh theo độ sâu khi phải duy trì nhiều nút.

**IDA\*** dùng DFS trong từng vòng, nên chủ yếu lưu:

1. **Đường tìm kiếm hiện tại** dài tối đa `d+1` trạng thái (nếu độ sâu tối đa đang xét là `d`).
2. **Các khung DFS/iterator láng giềng** cần để quay lui.
3. **Tập `on_path`** có tối đa số trạng thái trên đường hiện tại.
4. **Ngưỡng** `T` và giá trị `f` nhỏ nhất đã vượt ngưỡng.

Khi mỗi nút sinh lần lượt từng láng giềng và số thông tin giữ tại mỗi cấp là hằng số, **bộ nhớ tìm kiếm phụ trợ có bậc `O(d)`**. Nếu mỗi khung đệ quy giữ cả danh sách tối đa `b` láng giềng chưa xử lý, cận bộ nhớ làm việc có thể là **`O(bd)`**. Trong hai trường hợp, IDA\* tránh giữ toàn bộ frontier có thể tăng rất lớn như ở các chiến lược best-first.

### Điều gì được tính và chưa được tính?

- `O(d)`/`O(bd)` mô tả **bộ nhớ phụ trợ của cơ chế tìm kiếm**, không mặc định bao gồm dữ liệu đồ thị, bảng heuristic, bản đồ, mô hình ML dùng để ước lượng heuristic hoặc bộ đệm của hàm sinh láng giềng.
- Nếu đưa **toàn bộ đồ thị** vào một từ điển như ví dụ Python, bộ nhớ lưu đồ thị vẫn tốn `O(|V|+|E|)`.
- Nếu dùng một **bảng transposition** lưu tất cả trạng thái đã khám phá nhằm tránh tính lại, lợi ích giảm bộ nhớ có thể mất đi một phần hoặc phần lớn.
- Tìm kiếm sâu có thể làm cạn **call stack** trong cài đặt đệ quy, dù tổng dữ liệu của frontier nhỏ.

**Đánh đổi cốt lõi:** A\* thường tiết kiệm **thời gian mở rộng nút** nhờ lưu kết quả và xếp hạng frontier; IDA\* thường tiết kiệm **bộ nhớ tìm kiếm** bằng cách chạy lại những đoạn DFS ở mỗi ngưỡng.

## 7. IDA\* có đầy đủ và tối ưu không?

Không thể trả lời chỉ bằng “có”. Bảo đảm phụ thuộc vào mô hình trạng thái, heuristic, chi phí và cách triển khai.

### 7.1. Những giả định sử dụng trong bài

Để phát biểu bảo đảm một cách rõ ràng, xét phiên bản IDA\*:

- Mỗi trạng thái có **hữu hạn** trạng thái kế tiếp; để bảo đảm trong không gian vô hạn, thường giả định hệ số phân nhánh bị chặn hữu hạn.
- Chi phí mỗi bước **ít nhất bằng một hằng số dương `\varepsilon>0`**. Với đồ thị hữu hạn, chỉ cần mọi cạnh dương đã kéo theo có một giá trị nhỏ nhất dương.
- Heuristic **hữu hạn, không âm, chấp nhận được**, với `h(goal)=0`.
- Hàm sinh trạng thái đầy đủ và cách kiểm tra đích chính xác; phát hiện chu trình không loại nhầm đường đi đơn tối ưu.
- Thuật toán duyệt hết các nhánh thỏa ngưỡng trước khi tăng ngưỡng bằng **giá trị `f` nhỏ nhất đã bị cắt**.

Trong **đồ thị hữu hạn**, tìm kiếm có chặn chu trình trên đường hiện tại sẽ dừng vì có hữu hạn đường đi đơn. Nếu không có đích có thể đến, khi không còn nút nào bị cắt và cũng không tìm thấy đích, thuật toán trả “không có lời giải”.

Với không gian trạng thái vô hạn có hữu hạn nhánh và chi phí bước bị chặn dưới dương, mọi miền có tổng chi phí không quá một ngưỡng hữu hạn chỉ chứa hữu hạn đường đi có thể mở rộng; vì thế nếu tồn tại lời giải có chi phí hữu hạn, IDA\* cuối cùng có thể đạt ngưỡng cần thiết. Tuy nhiên, nếu **không có lời giải** trong không gian vô hạn, thuật toán có thể chạy mãi mà không chứng minh được vô nghiệm.

### 7.2. Trực giác về tính tối ưu

Gọi `C^*` là **chi phí tối ưu** của lời giải. Trên một đường đi tối ưu, với bất kỳ tiền tố kết thúc ở nút `n`, tính chấp nhận được cho:

$$
f(n)=g(n)+h(n)\le C^*.
$$

Khi ngưỡng `T<C^*`, ít nhất một nút trên một đường tối ưu sẽ bị cắt (nếu chưa thấy đích), và giá trị `f` ở nút bị cắt đó **không vượt `C^*`**. Do ngưỡng tiếp theo là **giá trị vượt ngưỡng nhỏ nhất**, thuật toán không phải nhảy qua `C^*` trước khi tìm được lời giải.

Khi vòng tìm kiếm với ngưỡng đạt `C^*`, đường tối ưu đủ điều kiện để được duyệt tới đích. Mọi đích được chấp nhận trong vòng này có `f(goal)=g(goal)\le C^*`; do `C^*` là tối ưu, chi phí của nó phải bằng `C^*`.

Đó là trực giác của bảo đảm **đường tìm được có tổng chi phí tối ưu** dưới các giả định vừa nêu, với tìm kiếm dạng cây hoặc lặp trạng thái được xử lý đúng. Heuristic **nhất quán** giúp `f` không giảm dọc đường, nhưng một heuristic **chấp nhận được mà không nhất quán** vẫn có thể được dùng trong IDA\* dạng tìm kiếm cây này; việc cắt theo trạng thái đã gặp một cách tùy tiện thì có thể phá vỡ bảo đảm.

### 7.3. Khi heuristic đánh giá quá cao

Xét:

```text
S --(5)--> G
 \
  --(1)--> A --(1)--> G
```

Chi phí tối ưu là **2** qua S → A → G. Nếu đặt `h(S)=0`, `h(A)=10`, `h(G)=0` thì heuristic ở A **đánh giá quá cao** vì chi phí thực còn lại chỉ là 1.

Vòng `T=0` cắt đường trực tiếp ở `f(G)=5` và nhánh A ở `f(A)=11`, nên ngưỡng kế tiếp là 5. Nếu các cạnh từ S được xét theo thứ tự G rồi A, ở vòng `T=5` thuật toán gặp **S → G có chi phí 5** và kết thúc, dù tồn tại đường có chi phí 2. Vì vậy **heuristic không chấp nhận được có thể khiến IDA\* trả lời không tối ưu**.

### 7.4. Không xử lý trọng số âm như bài toán thông thường

Các phân tích trên không dành cho cạnh có chi phí âm; khi có chu trình âm, bài toán đường đi có tổng chi phí thấp nhất có thể còn không có giá trị tối ưu hữu hạn. Ngay cả cạnh bằng 0 cũng đòi hỏi xem lại các giả định về độ sâu hữu hạn dưới một ngưỡng; phiên bản minh họa chọn **chi phí dương** để có bảo đảm rõ ràng.

## 8. Thời gian chạy: tiết kiệm bộ nhớ nhưng duyệt lại nhiều lần

Không có một công thức thời gian đơn giản áp dụng cho **mọi** đồ thị có trọng số và mọi heuristic. Số nút cần xét phụ thuộc vào:

- Hệ số phân nhánh hiệu dụng `b`.
- Độ sâu hoặc số thao tác của lời giải tối ưu `d`.
- Phân phối các giá trị `f`; số lần tăng ngưỡng có thể nhiều khi `f` có rất nhiều giá trị gần nhau.
- Chất lượng của heuristic và mức độ trùng lặp trạng thái.
- Thứ tự sinh láng giềng và điều kiện dừng.

Trong **cây với chi phí mỗi cạnh bằng 1, `h=0`, hệ số nhánh cố định `b>1`**, IDA\* hoạt động như tìm kiếm sâu dần theo độ sâu và số nút mở rộng trong trường hợp xấu có bậc `O(b^d)`. Với trọng số không đều và những ngưỡng `f` dày đặc, việc chạy lại qua nhiều mức ngưỡng có thể làm chi phí thời gian tăng đáng kể; không nên mặc định rằng công thức `O(b^d)` luôn mô tả chính xác mọi trường hợp có trọng số.

**Ví dụ về việc lặp:** trong ví dụ mục 4, các lượt có ngưỡng 6, 7, 8 đều đi lại từ S. Nếu tồn tại hàng trăm mức `f` nhỏ hơn chi phí tối ưu, nút gần gốc có thể được xét lại rất nhiều lần.

### Heuristic tốt có giúp IDA\* không?

Có. Heuristic sát chi phí còn lại nhưng **không đánh giá cao hơn** thường cắt được nhiều nhánh kém triển vọng hơn so với `h=0`. Tuy nhiên không thể nói mọi heuristic có giá trị lớn hơn đều tốt hơn: cần giữ tính chấp nhận được, tính nhất quán khi có thể, và kiểm tra chi phí **tính heuristic**. Một heuristic chính xác nhưng mất nhiều thời gian/memory để tính có thể kém hiệu quả tổng thể.

Với một bài toán cụ thể, nên đo:

| Thước đo | Ý nghĩa |
| --- | --- |
| **Số vòng/ngưỡng** | Thuật toán phải khởi động lại DFS bao nhiêu lần? |
| **Số nút được mở rộng** | Tổng số lần sinh láng giềng, **tính cả lượt lặp lại** |
| **Số trạng thái duy nhất** | Phân biệt với tổng lượt mở rộng; đo riêng nếu cần |
| **Độ sâu tối đa** | Liên quan bộ nhớ đường đi/stack |
| **Bộ nhớ đỉnh** | RAM tăng cao nhất trong quá trình chạy |
| **Thời gian chạy** | Gồm thời gian tính heuristic, tạo trạng thái và kiểm tra chu trình |
| **Chi phí lời giải** | Xác minh tối ưu/giới hạn chênh lệch theo mục tiêu, nếu có kết quả tham chiếu |

Mọi phép so sánh IDA\* với A\* phải giữ **cùng định nghĩa trạng thái, chi phí cạnh, điều kiện đích, heuristic và dữ liệu đầu vào**, rồi ghi rõ giới hạn RAM và thời gian. Không thể chỉ so một ví dụ nhỏ để kết luận IDA\* luôn nhanh hơn.

## 9. So sánh A\*, IDA\*, IDDFS và Uniform-Cost Search

| Phương pháp | Cơ chế ưu tiên | Bộ nhớ điển hình của thuật toán | Bảo đảm tối ưu trong điều kiện thích hợp |
| --- | --- | --- | --- |
| **A\*** | Hàng đợi ưu tiên theo `f=g+h` | Có thể rất lớn do frontier và tập trạng thái đã thấy | Có với heuristic phù hợp và xử lý mở lại trạng thái đúng |
| **IDA\*** | DFS lặp theo ngưỡng `f=g+h` | Chủ yếu theo độ sâu đường hiện tại; `O(d)` khi mỗi cấp lưu hằng số | Có với heuristic admissible và các giả định ở mục 7 |
| **IDDFS** | DFS lặp theo ngưỡng **độ sâu** 0, 1, 2, ... | Chủ yếu theo độ sâu | Ít **số bước nhất** khi mọi bước có cùng chi phí |
| **Uniform-Cost Search** | Hàng đợi ưu tiên theo `g` | Có thể rất lớn như những biến thể best-first khác | Ít **tổng chi phí nhất** trong các điều kiện chuẩn với chi phí không âm/dương phù hợp |

**Không nhầm IDA\* với việc “chạy A\* nhiều lần”.** IDA\* không duy trì hàng đợi ưu tiên A\* trong từng vòng; nó sử dụng DFS và một ngưỡng `f`.

**Không nhầm IDA\* với IDDFS trên số bước.** Nếu chi phí không đồng đều, IDA\* có thể đi qua **nhiều bước hơn nhưng tổng chi phí thấp hơn**, trong khi IDDFS với giới hạn độ sâu không đảm bảo tối ưu theo tổng chi phí.

Khi nào cân nhắc **IDA\***?

- Không gian tìm kiếm có số nhánh lớn nhưng lời giải ở độ sâu hữu hạn.
- Bị giới hạn RAM; A\* không thể duy trì frontier đủ lớn.
- Có heuristic tính nhanh, admissible và đủ hữu ích để giảm nhánh.
- Chấp nhận đánh đổi thêm thời gian chạy và việc duyệt lại trạng thái.

Khi nào **A\*** có thể phù hợp hơn?

- RAM đủ cho frontier và bảng trạng thái; việc tránh xét lại trạng thái giúp tiết kiệm thời gian đáng kể.
- Đồ thị có rất nhiều đường dẫn tới cùng trạng thái; A\* với cơ chế phát hiện trạng thái trùng và cập nhật chi phí thường tận dụng được thông tin đã lưu.
- Cần một hệ thống tìm đường có trọng số tối ưu với giới hạn thời gian ngặt, và chi phí lưu bộ nhớ vẫn chấp nhận được.

IDA\* có thế mạnh rõ trong một số trò chơi xếp hình, nhưng với đồ thị giao thông lớn có nhiều đường hội tụ, A\* hoặc các kỹ thuật tìm đường chuyên dụng có thể hiệu quả hơn. Quyết định phải dựa trên dữ liệu thực nghiệm của bài toán.

## 10. Thiết kế heuristic hữu ích mà không phá bảo đảm

### Ví dụ: lưới bốn hướng

Robot di chuyển lên, xuống, trái, phải; mỗi bước tốn ít nhất **1 đơn vị** và không có dịch chuyển tức thời. Đích tại `(r_g,c_g)`, trạng thái hiện tại `(r,c)`. Heuristic Manhattan:

$$
h(r,c)=|r-r_g|+|c-c_g|.
$$

Đây là **cận dưới** của số bước trên lưới bốn hướng vì muốn thay đổi tổng cộng `|\Delta r|+|\Delta c|` đơn vị tọa độ phải có ít nhất chừng đó bước. Tường chỉ có thể làm đường thực dài thêm hoặc không thể đến được; do vậy Manhattan vẫn không đánh giá cao hơn chi phí đường ngắn nhất khi mỗi bước có chi phí ít nhất 1.

Nếu mỗi bước hợp lệ tốn ít nhất `c_{\min}>0`, có thể dùng:

$$
h(r,c)=c_{\min}\bigl(|r-r_g|+|c-c_g|\bigr).
$$

**Nhưng phải kiểm tra mô hình chuyển động**. Nếu cho phép đi chéo với chi phí 1, dịch chuyển từ `(0,0)` đến `(1,1)` chỉ tốn 1, trong khi Manhattan cho 2 — đó là **đánh giá quá cao**. Nếu có cổng dịch chuyển, đường tắt hoặc thao tác đặc biệt, Manhattan cũng có thể không còn admissible.

### Ví dụ: trò chơi xếp hình

Trong bài toán xếp hình `3\times3` (8-puzzle), mỗi lần trượt một ô vào vị trí trống có chi phí 1. Heuristic **số quân sai chỗ** (không tính ô trống) và **tổng khoảng cách Manhattan của các quân đến vị trí đích** đều có thể làm cận dưới khi quy tắc di chuyển là trượt một quân một ô theo bốn hướng. Một thao tác chỉ dịch chuyển một quân một ô, nên tổng Manhattan cần giảm tối đa 1 qua mỗi bước.

Để đảm bảo đúng, phải biểu diễn trạng thái bằng **toàn bộ cấu hình các ô**, không chỉ tọa độ ô trống. Hai cấu hình có cùng ô trống nhưng các quân xếp khác nhau có các đường đi tương lai khác nhau.

Một heuristic khác có thể được xây từ **bài toán thư giãn (relaxation)**: bỏ bớt ràng buộc chuyển động để tính một chi phí tối thiểu dễ hơn. Nếu bài toán thư giãn có nhiều lựa chọn hơn bài toán gốc nhưng chi phí bước tương ứng không lớn hơn, chi phí tối ưu thư giãn là một cận dưới dùng được cho bài toán gốc.

### Mối liên hệ với ML

Có thể **học một heuristic** từ dữ liệu các lời giải trong quá khứ, nhưng một mô hình dự đoán thông thường có thể **đánh giá quá cao** chi phí còn lại. Điểm dự đoán tốt trên tập test chưa đủ để khẳng định heuristic học được admissible trên **mọi trạng thái**. Nếu cần bảo đảm tối ưu, phải có một cách chứng minh/cấp cận dưới hợp lệ, hoặc chấp nhận một thuật toán gần đúng có đánh giá rõ giới hạn chất lượng.

Điều này nối trực tiếp chủ đề tìm kiếm heuristic với các kỹ năng so sánh mô hình, phân tích sai số và khả năng khái quát hóa trong học máy: cần đánh giá cả **độ chính xác ước lượng**, **tính an toàn của cận dưới** và **tốc độ tìm kiếm cuối cùng**.

## 11. Các lỗi thường gặp khi triển khai IDA\*

| Sai sót | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Tăng `T` theo `T+1` bất kể chi phí | Lặp nhiều vòng thừa với chi phí thực; ngưỡng không thích hợp cho số thực | Dùng `min\{f>T\}` từ lượt DFS vừa chạy |
| Cắt khi `f\ge T` | Loại luôn những nút có `f=T`, kể cả đích ở chi phí bằng ngưỡng | Chỉ cắt khi **`f>T`** |
| Quên đặt lại DFS từ đầu mỗi vòng | Không khám phá đủ những nhánh vừa được mở bởi ngưỡng mới | Khởi động vòng mới từ trạng thái bắt đầu |
| Dùng `visited` toàn cục chỉ có nhãn “đã gặp” | Bỏ mất đường rẻ hơn hoặc bỏ mất kết quả giữa các vòng | Chỉ giữ `on_path`, hoặc dùng duplicate detection có chứng minh đúng |
| Không tránh chu trình trên đường đang đi | Phình to không gian tìm kiếm; có thể lặp vô hạn trong bài toán phù hợp | Theo dõi trạng thái trên **nhánh hiện tại** và xóa khi quay lui |
| Tính `f=h`, quên `g` | Ưu tiên sai đối với cạnh có trọng số | Luôn dùng `g+h` và cập nhật `g` theo chi phí cạnh |
| Dừng ở trạng thái đích trước khi kiểm tra ngưỡng | Nhận đường có chi phí vượt ngưỡng, phá lập luận tối ưu | Kiểm tra `f>T` trước `goal test` |
| Heuristic đánh giá quá cao nhưng vẫn tuyên bố tối ưu | Có thể trả lời đường đắt hơn tối ưu | Chứng minh heuristic admissible hoặc nói rõ là gần đúng |
| Dùng số trạng thái đã mở rộng *duy nhất* làm thời gian | Che giấu số lần mở rộng lặp lại giữa các vòng | Đếm cả số lần mở rộng lại và thời gian chạy |
| Coi phần RAM dùng để lưu đồ thị cũng là `O(d)` | Đánh giá sai tổng bộ nhớ | Tách **bộ nhớ phụ trợ** khỏi dữ liệu đầu vào và bộ nhớ heuristic |
| Giữ bản sao đường đi trong từng nút | Mất lợi ích giảm bộ nhớ | Dùng một `path` hiện tại với quay lui |
| Dùng đệ quy cho đường quá sâu | Vượt giới hạn call stack | Chuyển sang stack DFS tường minh nếu cần |

Với đồ thị trạng thái sinh từ quy tắc, còn phải chú ý việc xác định **trạng thái tương đương**. Ví dụ robot đứng cùng ô nhưng khác số chìa khóa vẫn có thể là **hai trạng thái khác nhau**; gộp chúng làm một có thể loại lời giải hợp lệ.

## 12. Quy trình thực hành và đánh giá

Để dùng IDA\* giải một vấn đề, hãy làm lần lượt:

1. **Xác định đầu ra cần tối ưu.** Ít bước nhất, ít năng lượng nhất, ít thời gian nhất? Quy đổi thành chi phí cạnh nhất quán.
2. **Định nghĩa trạng thái đầy đủ và sinh láng giềng.** Đưa các tài nguyên ảnh hưởng đến hành động tương lai vào trạng thái; đảm bảo chi phí bước có ý nghĩa.
3. **Chọn heuristic.** Bắt đầu từ `h=0` làm đối chứng; bổ sung heuristic admissible có giải thích rõ vì sao là cận dưới.
4. **Cài đặt DFS có cắt theo `f` và quay lui đường hiện tại.** Theo dõi `min f` vượt ngưỡng.
5. **Kiểm thử với bài nhỏ tính tay được.** So đường đi và tổng chi phí với kết quả chuẩn có thể kiểm tra độc lập.
6. **Đo chi phí thực tế.** Số vòng, số lần mở rộng, thời gian chạy, RAM đỉnh, độ sâu tối đa và chi phí lời giải.
7. **So với phương án đối chứng.** A\*, UCS/Dijkstra hoặc thuật toán có cấu trúc đặc biệt phù hợp; dùng cùng tập bài toán và tiêu chí.

Nên có ít nhất các trường hợp kiểm tra:

- `start=goal`: đường đi gồm một trạng thái, chi phí 0 nếu `h(goal)=0`.
- Nhiều đường đến đích với **số bước khác nhau và tổng chi phí khác nhau**.
- Có chu trình, có trạng thái xuất hiện qua nhiều nhánh.
- Đích không tới được trong **đồ thị hữu hạn**.
- Heuristic `h=0` và heuristic có thông tin, để quan sát sự thay đổi của các ngưỡng.
- Nhiều giá trị `f` bằng đúng ngưỡng; phải không bị cắt nhầm.

Ví dụ, với dữ liệu mục 4, ba khẳng định độc lập quan trọng là: **đường đi S → A → C → G**, **chi phí 8** và **ngưỡng [6, 7, 8]**. Nếu cài đặt trả ngưỡng 6, 7, 9 thì rất có thể đã cập nhật sai ngưỡng; nếu trả đường ít cạnh nhưng tổng chi phí 9, cần kiểm tra cách dùng `g` và kiểm tra đích.

## 13. Bài tập tự luyện

Các bài dưới đây có số liệu **minh họa và độc lập**; giải trước khi đọc phần tự đối chiếu.

**Bài 1 — Tính `f` và ngưỡng.** Với `T=9`, DFS gặp các trạng thái có cặp `(g,h)` lần lượt là `(3,4)`, `(6,5)`, `(4,6)` và `(8,3)`. Trạng thái nào được mở rộng, trạng thái nào bị cắt? Nếu không tìm thấy đích, ngưỡng tiếp theo là bao nhiêu?

**Bài 2 — Chạy tay IDA\*.** Sử dụng đồ thị và thứ tự láng giềng ở mục 4. Tại ngưỡng `T=7`, nêu thứ tự các nút được xét và giá trị `f` của từng nút; giải thích vì sao G chưa được xét trong vòng này.

**Bài 3 — Đường ít cạnh có phải đường tối ưu?** Có hai đường từ S đến G: đường A gồm 2 cạnh với tổng chi phí 12; đường B gồm 4 cạnh với tổng chi phí 7. Nếu heuristic admissible và các điều kiện mục 7 thỏa, IDA\* tối ưu theo tổng chi phí sẽ chọn đường nào? Nếu ta chỉ dùng IDDFS theo số cạnh, điều gì có thể xảy ra?

**Bài 4 — Heuristic trên lưới.** Với lưới bốn hướng và mỗi bước có chi phí 2, từ `(1,1)` đến `(4,5)` hãy tính cận dưới Manhattan. Nếu thay quy tắc để đi chéo với chi phí 2, heuristic vừa tính còn chắc chắn admissible không?

**Bài 5 — Bộ nhớ và công việc lặp.** Hai thuật toán tìm cùng lời giải: A\* giữ hàng trăm nghìn nút trong frontier, còn IDA\* giữ đường hiện tại nhưng chạy 40 vòng ngưỡng. Nên đo ít nhất ba chỉ số nào để có thể đưa ra kết luận lựa chọn có căn cứ? Vì sao không chỉ dựa trên RAM?

**Bài 6 — Vì sao visited toàn cục nguy hiểm?** Đồ thị có cạnh `S→A` chi phí 5; `S→B` chi phí 1; `B→A` chi phí 1; `A→G` chi phí 1. Giả sử `h=0`. Nếu đánh dấu A “đã gặp” khi khám phá từ S rồi bỏ qua mọi lần gặp A qua B, nguy cơ gì xảy ra?

### Tự đối chiếu đáp án

1. Các giá trị `f` là **7, 11, 10, 11**. Nút có `f=7` được phép mở rộng; các nút có `f=11,10,11` bị cắt. Ngưỡng kế tiếp **10**, vì `10=\min\{11,10,11\}`.
2. Thứ tự xét là **S (6), A (7), C (8 — cắt), D (8 — cắt), B (8 — cắt)**. C, D và B không được mở rộng nên không sinh ra G; ngưỡng kế tiếp là 8.
3. IDA\* tối ưu theo tổng chi phí sẽ chọn **đường B, chi phí 7**. IDDFS theo số cạnh có thể trả đường A vì chỉ có 2 cạnh, dù tổng chi phí cao hơn.
4. Khoảng cách Manhattan là `|4-1|+|5-1|=3+4=7` bước. Chi phí mỗi bước ít nhất 2 nên cận dưới là **14**. Nếu được đi chéo với chi phí 2, có thể đạt đích nhanh hơn cận Manhattan tính theo bốn hướng; **không còn bảo đảm admissible**.
5. Cần đo **RAM đỉnh**, **tổng số lần mở rộng nút kể cả xét lại**, **thời gian chạy**; có thể bổ sung chi phí đường đi, số vòng và độ sâu tối đa. Một hệ thống có RAM thấp nhưng vượt giới hạn thời gian hoặc trả lời kém có thể không phù hợp.
6. Đường tối ưu là **S → B → A → G** với chi phí `1+1+1=3`. Đường qua S → A → G có chi phí `5+1=6`. Bỏ qua A khi gặp lại từ B có thể khiến đường chi phí 3 không được khám phá; cần xử lý đường thay thế đúng hoặc chỉ chặn chu trình trên nhánh hiện tại.

## Ghi nhớ

**IDA\*** kết hợp **định hướng theo heuristic của A\*** với **bộ nhớ làm việc nhỏ của DFS**. Nó duyệt lặp bằng ngưỡng `f(n)=g(n)+h(n)`, bắt đầu từ `h(start)` và chỉ nâng ngưỡng lên **giá trị `f` nhỏ nhất từng vượt ngưỡng**. Với chi phí bước dương, heuristic admissible và cách xử lý trạng thái đúng, IDA\* có thể tìm lời giải **tối ưu theo tổng chi phí** mà không cần giữ một frontier lớn. Lợi ích này có giá là **duyệt lại các trạng thái ở nhiều vòng**, vì vậy khi chọn IDA\* cho một bài toán thực tế, hãy kiểm chứng cả giả định heuristic, chi phí lời giải, thời gian chạy và bộ nhớ đỉnh.
