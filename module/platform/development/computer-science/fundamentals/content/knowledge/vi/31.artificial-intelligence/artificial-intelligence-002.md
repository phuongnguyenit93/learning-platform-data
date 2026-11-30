# Biểu diễn tri thức, tìm kiếm và ra quyết định theo mục tiêu

Một hệ thống trí tuệ nhân tạo (AI) không chỉ nhận dữ liệu rồi đưa ra câu trả lời. Khi phải hành động trong một môi trường, hệ thống cần biết **điều gì đang đúng**, **những hành động nào có thể thực hiện**, **hành động nào đưa nó tới mục tiêu**, và **phải chọn phương án nào khi có nhiều lựa chọn**. Ba năng lực gắn chặt với nhau là **biểu diễn tri thức**, **tìm kiếm** và **ra quyết định theo mục tiêu**.

Bài học kết nối các ý tưởng này với logic, đồ thị, thuật toán, cấu trúc dữ liệu và độ phức tạp — những nền tảng của khoa học máy tính. Ví dụ xuyên suốt là robot vận chuyển trong kho: robot đang ở vị trí `S`, cần đến vị trí `G`, phải đi qua các hành lang hợp lệ và muốn giảm chi phí di chuyển.

**Sau bài học, bạn có thể:**

- Phân biệt dữ liệu, tri thức, trạng thái, quy tắc suy luận và mục tiêu.
- Mô hình hóa một bài toán AI bằng trạng thái, hành động, chuyển trạng thái, điều kiện đích và chi phí.
- Giải thích khi nào dùng BFS, DFS, tìm kiếm chi phí đều (UCS/Dijkstra) hoặc A*.
- Hiểu vai trò của heuristic, ràng buộc, mức độ không chắc chắn và hàm lợi ích trong quyết định.
- Đọc và chạy một ví dụ Python tìm đường tối ưu bằng A*, rồi nhận biết giới hạn khi áp dụng vào hệ thống thật.

## 1. Biểu diễn tri thức: biến thông tin thành thứ máy có thể sử dụng

### 1.1. Dữ liệu, thông tin, tri thức và trạng thái

Dữ liệu có thể là một bản ghi như `("S", "A", 2)`. Khi biết ba trường lần lượt là *điểm đầu*, *điểm cuối* và *chi phí*, ta hiểu rằng có hành lang từ `S` tới `A` với chi phí `2`. Khi kết hợp thêm quy tắc “robot chỉ được đi tới khu vực an toàn nếu đủ pin”, hệ thống có **tri thức có thể suy luận**.

Cần phân biệt các thành phần:

| Thành phần | Câu hỏi trả lời | Ví dụ trong kho |
|---|---|---|
| Sự kiện (fact) | Điều gì đang hoặc đã được xác nhận? | Có hành lang từ `S` tới `A`, chi phí `2` |
| Quy tắc (rule) | Từ những điều đã biết, suy ra điều gì? | Có hành lang, đích an toàn và đủ pin thì có thể di chuyển |
| Ràng buộc (constraint) | Điều gì bắt buộc phải tuân thủ? | Không vào vùng đang khóa |
| Trạng thái (state) | Môi trường hiện ở tình huống nào? | Robot ở `S`, còn `10` đơn vị pin |
| Mục tiêu (goal) | Khi nào coi là hoàn thành? | Robot đến `G` |
| Chi phí/lợi ích | Phương án nào đáng chọn hơn? | Tối thiểu hóa thời gian, năng lượng hoặc rủi ro |

Một sự kiện có thể ổn định tương đối lâu (sơ đồ hành lang); một phần khác thay đổi liên tục (vị trí robot, vùng bị chặn, pin). Nếu không phân biệt, hệ thống dễ dùng dữ liệu cũ để ra quyết định mới.

### 1.2. Các cách biểu diễn tri thức

Không tồn tại một kiểu biểu diễn phù hợp nhất với mọi bài toán. Lựa chọn phụ thuộc vào kiểu câu hỏi mà hệ thống phải trả lời.

| Cách biểu diễn | Hình thức điển hình | Phù hợp với | Giới hạn cần nhớ |
|---|---|---|---|
| Logic mệnh đề | `At_S ∧ Safe_A ⇒ CanMove_S_A` | Luật đơn giản, tính đúng/sai rõ ràng | Số mệnh đề tăng mạnh khi có nhiều đối tượng |
| Logic vị từ và luật | `Connected(x,y,c) ∧ Safe(y) ⇒ …` | Khái quát luật cho nhiều đối tượng | Suy luận có thể tốn kém; phải thống nhất ngữ nghĩa |
| Đồ thị tri thức | Nút là thực thể, cạnh là quan hệ | Quan hệ giữa người, vật, địa điểm, khái niệm | Quan hệ lưu trữ chưa tự bảo đảm suy luận hợp lệ |
| Khung/ontology | Loại đối tượng, thuộc tính, quan hệ kế thừa | Miền có từ vựng và phân loại ổn định | Dễ phức tạp khi mô hình hóa ngoại lệ |
| Mô hình xác suất | `P(SensorOK \mid Reading)` | Cảm biến nhiễu, thông tin thiếu chắc chắn | Cần giả định và ước lượng xác suất phù hợp |
| Vector/embedding | Biểu diễn đối tượng bằng dãy số | Tìm kiếm tương tự, xếp hạng ngữ nghĩa | Gần nhau trong vector không đồng nghĩa với đúng về logic |

Ví dụ cơ sở tri thức dạng quan hệ và luật (cú pháp minh họa, không ràng buộc vào ngôn ngữ lập trình cụ thể):

~~~text
Connected(S, A, 2)
Connected(A, C, 2)
Safe(A)
Safe(C)
At(Robot, S)
Battery(Robot, 10)

CanMove(r, x, y) ←
    At(r, x) ∧ Connected(x, y, cost)
    ∧ Safe(y) ∧ Battery(r) >= cost
~~~

Từ `At(Robot,S)`, `Connected(S,A,2)`, `Safe(A)` và `Battery(Robot,10)`, luật cho phép suy ra robot **có thể** đi từ `S` tới `A`. Tuy nhiên, kết luận *có thể đi* chưa phải *đã đi*. Khi thực hiện, hệ thống còn phải cập nhật trạng thái: vị trí thành `A` và pin giảm tương ứng.

Với tri thức dạng luật, **suy diễn tiến** bắt đầu từ dữ kiện để suy ra hệ quả mới, còn **suy diễn lùi** bắt đầu từ câu hỏi/đích cần chứng minh rồi tìm những tiền đề cần thiết. Đây là hai hướng suy luận thường gặp trong hệ chuyên gia và hệ thống lập kế hoạch.

### 1.3. Thiếu thông tin không đồng nghĩa với sai

Giả sử chưa có dữ kiện `Blocked(C)`. Ta **không thể tự động kết luận** `C` an toàn nếu cơ sở dữ liệu có thể chưa cập nhật. Có hai giả định phổ biến:

- **Thế giới đóng (closed-world assumption):** điều không xuất hiện trong nguồn dữ liệu được coi là sai, *khi nguồn dữ liệu được giả định đã đầy đủ*.
- **Thế giới mở (open-world assumption):** điều chưa biết vẫn là chưa biết; thiếu dữ kiện chưa cho phép phủ định.

Hệ thống điều khiển robot có thể dùng danh sách vùng an toàn được xác nhận hoặc kiểm tra cảm biến trước khi đi. Đó là cách tránh nhầm “không thấy cảnh báo” với “chắc chắn không có nguy hiểm”.

Tri thức thực tế còn cần **nguồn gốc, thời điểm cập nhật và mức tin cậy**. Bản đồ lưu trong cơ sở dữ liệu có thể đúng hôm qua nhưng sai khi cửa kho vừa bị khóa; cảm biến có thể mới hơn nhưng nhiễu hơn. Biểu diễn tốt giúp hệ thống nhận ra và xử lý khác biệt ấy.

## 2. Từ tri thức đến bài toán tìm kiếm

Một cơ sở tri thức mô tả thế giới. Để **lập kế hoạch hành động**, ta phải mô tả thế giới có thể thay đổi thế nào.

Một bài toán tìm kiếm thường có các thành phần:

- **Tập trạng thái `S`:** những tình huống có thể xảy ra.
- **Trạng thái ban đầu `s₀`:** điểm xuất phát của quá trình.
- **Tập hành động hợp lệ `A(s)`:** điều có thể làm ở trạng thái `s`.
- **Hàm chuyển `T(s,a)`:** trạng thái sau khi thực hiện hành động `a` tại `s` (trong mô hình xác định).
- **Kiểm tra đích `Goal(s)`:** điều kiện để dừng với kết quả thành công.
- **Chi phí `c(s,a)`:** tài nguyên hoặc mức tổn thất cho từng hành động.

Một **lời giải** là chuỗi hành động hợp lệ biến trạng thái ban đầu thành trạng thái đạt đích. Nếu có chi phí, ta còn muốn lời giải tốt theo tiêu chí đã chọn.

### 2.1. Ví dụ đồ thị hành lang trong kho

Xét sơ đồ có hướng dưới đây. Mỗi cạnh biểu diễn một hướng được phép di chuyển; số bên cạnh là chi phí, không nhất thiết là khoảng cách hình học:

~~~mermaid
flowchart LR
    S((S)) -->|2| A((A))
    S -->|5| B((B))
    A -->|2| C((C))
    A -->|9| G((G))
    B -->|1| C
    B -->|6| G
    C -->|3| G
~~~

Bài toán đơn giản hóa: robot bắt đầu ở `S`, đích là `G`, chưa có đường bị cấm và mọi chi phí đều không âm.

Các đường đi hoàn chỉnh có thể so sánh:

| Đường đi | Tổng chi phí |
|---|---:|
| `S → A → C → G` | `2 + 2 + 3 = 7` |
| `S → B → C → G` | `5 + 1 + 3 = 9` |
| `S → A → G` | `2 + 9 = 11` |
| `S → B → G` | `5 + 6 = 11` |

Đường đi tốt nhất theo mục tiêu *tổng chi phí nhỏ nhất* là **`S → A → C → G`, chi phí `7`**. Đường ít bước hơn không nhất thiết rẻ hơn: `S → A → G` chỉ có hai cạnh nhưng chi phí `11`.

### 2.2. “Vị trí” có đủ để mô tả trạng thái?

Nếu robot chỉ cần đi tới `G` và mỗi cạnh luôn đi được với chi phí cố định, có thể biểu diễn trạng thái bằng vị trí: `s = location`.

Nếu phải quản lý pin và nhận hàng, trạng thái cần mở rộng, chẳng hạn:

~~~text
state = (location, battery, carrying_package)
initial = (S, 10, False)
goal(state) = (state.location == G and state.carrying_package == True)
~~~

Cần thêm hành động `PickUp` ở `G` với tiền điều kiện và hiệu ứng cụ thể. Nếu năng lượng được tiêu hao mỗi lần di chuyển, `battery` cũng phải thay đổi. Hai tình huống cùng ở `A` nhưng còn `8` và `1` đơn vị pin **không tương đương** khi xét khả năng tới đích.

Bởi vậy, **đồ thị tri thức** và **đồ thị trạng thái tìm kiếm** không nhất thiết là một: đồ thị tri thức có thể nối *địa điểm* bằng quan hệ “có hành lang”, còn đồ thị tìm kiếm nối *toàn bộ trạng thái* bằng các hành động hợp lệ. Với `n` vị trí, `k` mức pin và một biến nhị phân “đang mang hàng”, số trạng thái lý thuyết có thể lên tới `2nk` trước khi loại các trạng thái không thể tới. Số biến trạng thái tăng làm không gian tìm kiếm phình to — một dạng **bùng nổ tổ hợp**.

## 3. Những chiến lược tìm kiếm cơ bản

Quy trình tổng quát của tìm kiếm trên đồ thị: đưa trạng thái đầu vào **frontier** (các trạng thái chờ khám phá), lấy một trạng thái ra, kiểm tra đích, sinh các trạng thái kế tiếp, và ghi nhận những trạng thái đã thấy cùng chi phí tốt nhất nếu cần. **Thứ tự lấy từ frontier** là điểm khác biệt cốt lõi giữa các chiến lược.

| Thuật toán | Cách chọn trạng thái tiếp theo | Khi thích hợp | Khả năng tìm đường tối ưu |
|---|---|---|---|
| BFS — tìm kiếm theo chiều rộng | Hàng đợi FIFO, mở rộng theo số bước | Mỗi hành động có chi phí bằng nhau | Có, theo số cạnh khi chi phí mỗi cạnh bằng nhau |
| DFS — tìm kiếm theo chiều sâu | Ngăn xếp LIFO/đệ quy, đi sâu trước | Thăm dò, kiểm tra tồn tại lời giải; cần bộ nhớ nhỏ khi duyệt cây | Không bảo đảm |
| UCS / Dijkstra | Hàng đợi ưu tiên theo chi phí đã đi `g(n)` | Cạnh có chi phí không âm, cần đường ngắn nhất | Có, với điều kiện chuẩn của bài toán |
| Greedy best-first | Ưu tiên ước lượng còn lại `h(n)` | Muốn hướng nhanh về đích, chấp nhận chất lượng không chắc chắn | Không bảo đảm |
| A* | Ưu tiên `f(n) = g(n) + h(n)` | Có heuristic đáng tin và muốn đường tối ưu | Có, với heuristic và cách xử lý trạng thái phù hợp |

Trong đồ thị minh họa, BFS có thể tìm đường hai cạnh `S → A → G` với chi phí `11` trước đường ba cạnh `S → A → C → G` chi phí `7`. BFS phù hợp với **ít bước nhất**, còn UCS/Dijkstra phù hợp với **ít chi phí nhất**.

### 3.1. Độ phức tạp và cấu trúc dữ liệu

Đối với một đồ thị hữu hạn được lưu tường minh, với `V` đỉnh và `E` cạnh:

- BFS và DFS thường chạy trong **`O(V + E)`**; danh sách kề giúp đọc láng giềng hiệu quả. BFS dùng queue, DFS dùng stack hoặc ngăn xếp lời gọi.
- Dijkstra với danh sách kề và hàng đợi ưu tiên kiểu binary heap thường có thời gian **`O((V + E) log V)`** theo cách cài đặt chuẩn. Thao tác lấy phần tử nhỏ nhất và cập nhật ưu tiên quyết định hiệu năng.
- A* cũng dùng priority queue nhưng lượng trạng thái phải khám phá phụ thuộc mạnh vào chất lượng heuristic; trong không gian trạng thái rất lớn, cả thời gian và bộ nhớ có thể tăng theo hàm mũ của độ sâu lời giải.

Với cây tìm kiếm có trung bình `b` lựa chọn mỗi bước và lời giải ở độ sâu `d`, BFS có thể phải xét cỡ `O(b^{d+1})` nút trong trường hợp xấu. Nhận xét này giải thích vì sao bài toán lập kế hoạch thực tế cần biểu diễn trạng thái gọn, loại trạng thái trùng lặp, cắt nhánh và dùng heuristic.

**Lưu ý:** BFS/DFS không giải quyết trực tiếp việc tối ưu chi phí cạnh khác nhau; Dijkstra và cài đặt A* thông thường giả định chi phí cạnh **không âm**. Nếu có chi phí âm, phải xét thuật toán và điều kiện riêng, ví dụ Bellman–Ford cho bài toán đường ngắn nhất thích hợp.

## 4. A*: kết hợp chi phí đã đi với ước lượng còn lại

A* chọn nút có giá trị nhỏ nhất theo:

\[
f(n) = g(n) + h(n)
\]

Trong đó:

- `g(n)` là chi phí tốt nhất đã tìm được từ trạng thái đầu tới `n`.
- `h(n)` là chi phí **ước lượng** còn phải trả từ `n` tới đích.
- `f(n)` là ước lượng tổng chi phí nếu đường đi tiếp tục qua `n`.

Heuristic phải có ý nghĩa với bài toán. Trên bản đồ hình học, khoảng cách đường thẳng tới đích có thể là heuristic cho **quãng đường**, nhưng không mặc nhiên là cận dưới cho **thời gian** nếu chưa xét đơn vị và vận tốc. Với ví dụ đồ thị, chọn:

| Nút | `h(n)` | Chi phí tối ưu thực sự còn lại |
|---|---:|---:|
| `S` | 6 | 7 |
| `A` | 5 | 5 |
| `B` | 4 | 4 |
| `C` | 3 | 3 |
| `G` | 0 | 0 |

Heuristic trên là **chấp nhận được (admissible)** vì không đánh giá vượt quá chi phí tối ưu còn lại. Nó cũng **nhất quán (consistent)** vì trên mọi cạnh `u → v` đều thỏa `h(u) ≤ c(u,v) + h(v)`, với `h(G) = 0`. Tính nhất quán giúp đảm bảo khi mở rộng các nút theo A* trên đồ thị với chi phí không âm, chi phí tốt nhất được xử lý có hệ thống.

A* tiến triển như sau (giá trị `g`, `h`, `f` tại thời điểm chọn mở rộng):

| Nút được chọn | `g` | `h` | `f` | Điều xảy ra |
|---|---:|---:|---:|---|
| `S` | 0 | 6 | 6 | Phát hiện `A` với `f=7` và `B` với `f=9` |
| `A` | 2 | 5 | 7 | Phát hiện `C` với `g=4, f=7`; `G` với `g=11` |
| `C` | 4 | 3 | 7 | Cập nhật đường tới `G` từ `11` còn `7` |
| `G` | 7 | 0 | 7 | Đạt đích, dựng lại đường đi |

### 4.1. Cài đặt A* bằng Python

Ví dụ dưới đây dùng dictionary để biểu diễn danh sách kề, `heapq` làm hàng đợi ưu tiên, `best_cost` ghi nhận `g` tốt nhất và `parent` để dựng lại đường đi:

~~~python
import heapq

graph = {
    "S": [("A", 2), ("B", 5)],
    "A": [("C", 2), ("G", 9)],
    "B": [("C", 1), ("G", 6)],
    "C": [("G", 3)],
    "G": [],
}

heuristic = {"S": 6, "A": 5, "B": 4, "C": 3, "G": 0}


def a_star(graph, start, goal, h):
    # Mỗi phần tử: (f = g + h, g, tên nút).
    frontier = [(h[start], 0, start)]
    best_cost = {start: 0}
    parent = {start: None}

    while frontier:
        _, current_cost, current = heapq.heappop(frontier)

        # heapq không có decrease-key: bỏ các bản ghi đã lỗi thời.
        if current_cost != best_cost.get(current):
            continue

        if current == goal:
            path = []
            node = current
            while node is not None:
                path.append(node)
                node = parent[node]
            return path[::-1], current_cost

        for neighbor, edge_cost in graph.get(current, []):
            if edge_cost < 0:
                raise ValueError("A* ở ví dụ này cần chi phí không âm")

            new_cost = current_cost + edge_cost
            if new_cost < best_cost.get(neighbor, float("inf")):
                best_cost[neighbor] = new_cost
                parent[neighbor] = current
                heapq.heappush(
                    frontier,
                    (new_cost + h[neighbor], new_cost, neighbor),
                )

    return None, float("inf")


path, cost = a_star(graph, "S", "G", heuristic)
print(path, cost)
# ['S', 'A', 'C', 'G'] 7
~~~

**Đọc kết quả:** A* tìm đường `S → A → C → G` với tổng chi phí `7`. Nếu một nút có đường mới rẻ hơn, `best_cost` và `parent` được cập nhật; bản ghi cũ còn trong heap sẽ bị bỏ qua khi được lấy ra. Với heuristic chấp nhận được và khả năng cập nhật lại đường tốt hơn như trên, kết quả vẫn tối ưu khi các điều kiện tìm kiếm được thỏa mãn; heuristic nhất quán của ví dụ giúp việc mở rộng đơn giản hơn.

Thử đặt mọi `h(n) = 0`: khi đó `f(n) = g(n)`, A* hoạt động như tìm kiếm chi phí đều (Dijkstra trong bài toán đồ thị này). Ngược lại, heuristic **đánh giá quá cao** có thể khiến A* đánh mất bảo đảm về đường tối ưu.

Hàm trên là mã minh họa: giả định đồ thị hữu hạn, mọi nút có giá trị heuristic và chi phí không âm. Trong hệ thống vận hành, cần thêm giới hạn tài nguyên, xử lý dữ liệu đầu vào sai, thay đổi bản đồ trong lúc chạy và hành động thực thi không thành công.

## 5. Ra quyết định theo mục tiêu: tìm được đường chưa phải đã xong

**Tìm kiếm** trả lời “có những chuỗi hành động nào dẫn tới đích?”; **ra quyết định** xác định đích nào cần ưu tiên và chọn hành động phù hợp với ràng buộc, nguồn lực và rủi ro.

### 5.1. Mục tiêu, điều kiện cứng và tiêu chí tối ưu

Giả sử robot được giao ba yêu cầu:

1. **Mục tiêu:** tới `G` để lấy kiện hàng.
2. **Ràng buộc bắt buộc:** không vào hành lang bị phong tỏa; không thực hiện bước di chuyển nếu thiếu pin.
3. **Tiêu chí tối ưu:** trong các đường đi hợp lệ, giảm tổng thời gian hoặc năng lượng.

Các thành phần có vai trò khác nhau. Nếu hành lang qua `C` bị cấm, ta phải **loại** cạnh đi vào `C` khỏi tập hành động hợp lệ. Lúc này hai phương án `S → A → G` và `S → B → G` đều có chi phí `11`; đường `7` ban đầu không còn được phép chọn.

Không nên đánh đổi một **quy tắc an toàn tuyệt đối** chỉ bằng cách gán cho nó “phạt chi phí cao”: một phương án vi phạm vẫn có thể được chọn khi tổng chi phí khác quá lớn. Với điều kiện cứng, lọc phương án không hợp lệ **trước**, rồi tối ưu trên tập còn lại.

Nếu có nhiều mục tiêu mềm (thời gian, năng lượng, độ ồn), có thể dùng thứ tự ưu tiên hoặc hàm mục tiêu có trọng số, sau khi quy đổi các đại lượng về thang đo phù hợp:

\[
J(\text{plan}) =
w_t \cdot \text{Time}(\text{plan})
+ w_e \cdot \text{Energy}(\text{plan})
+ w_r \cdot \text{Risk}(\text{plan})
\]

Các trọng số thể hiện **ưu tiên được lựa chọn**; chúng không tự phát sinh từ thuật toán. Thay đổi trọng số có thể thay đổi đường đi “tốt nhất”, vì vậy phải thống nhất tiêu chí với yêu cầu thực tế trước khi tìm kiếm.

### 5.2. Ra quyết định khi kết quả hành động không chắc chắn

Trong ví dụ đồ thị, giả sử đi qua cạnh luôn đưa robot tới nút đích. Ngoài đời, bánh xe có thể trượt, cảm biến có thể sai hoặc cửa có thể đóng giữa chừng. Khi đó mô hình chuyển trạng thái xác định `T(s,a)` là chưa đủ; có thể cần xác suất `P(s' \mid s,a)`.

Một mô hình phổ biến là **quá trình quyết định Markov (MDP)**: tại trạng thái `s`, tác nhân chọn hành động `a`, nhận lợi ích tức thời `r(s,a)` và chuyển sang trạng thái `s'` theo phân phối xác suất. Nếu tối ưu lợi ích dài hạn với hệ số chiết khấu `0 ≤ γ < 1`, nguyên lý lựa chọn tối ưu có dạng:

\[
V^*(s) =
\max_{a \in A(s)}
\left[r(s,a) +
\gamma \sum_{s'} P(s' \mid s,a)V^*(s')\right]
\]

Điểm chính của công thức: đánh giá hành động không chỉ theo kết quả trước mắt, mà còn theo **giá trị kỳ vọng của những trạng thái tiếp theo**. Trong môi trường mà trạng thái thật không được quan sát đầy đủ, hệ thống còn cần theo dõi một phân phối niềm tin về trạng thái (ý tưởng của **POMDP**), thay vì giả định số đo cảm biến luôn đúng.

Không phải bài toán nào cũng cần MDP/POMDP. Khi hành động xác định, bản đồ nhỏ và chi phí rõ ràng, tìm đường bằng Dijkstra hoặc A* thường đủ đơn giản và hiệu quả. Khi môi trường biến động, cần bổ sung cơ chế phát hiện thay đổi và **lập kế hoạch lại**.

### 5.3. Chu trình của một tác nhân hướng mục tiêu

~~~mermaid
flowchart TD
    O[Quan sát môi trường] --> K[Cập nhật tri thức và trạng thái]
    K --> G[Kiểm tra mục tiêu, ràng buộc]
    G --> P[Tìm kiếm hoặc lập kế hoạch]
    P --> D[Chọn hành động hợp lệ]
    D --> X[Thực thi hành động]
    X --> F[Nhận phản hồi và đo trạng thái mới]
    F --> O
    G -->|Đã đạt mục tiêu| Done([Hoàn thành])
~~~

Robot có thể tính trước đường đi `S → A → C → G`. Nhưng khi đến `A`, nếu cảm biến báo `C` bị khóa, robot phải cập nhật tri thức và tìm lại đường hợp lệ. **Kế hoạch** là một dự định dựa trên mô hình; **hành động thực tế** cần được xác nhận bằng quan sát mới.

Ở đây có hai kiểu chính sách điều khiển bổ trợ nhau:

- **Hướng phản ứng (reactive):** phản ứng nhanh với biến cố gần, ví dụ dừng ngay khi phát hiện vật cản.
- **Hướng kế hoạch (deliberative):** cân nhắc mục tiêu dài hơn, ví dụ tính lại đường tới kệ hàng.

Một hệ thống thực tế thường kết hợp hai cách: lớp an toàn phản ứng trong thời gian ngắn, lớp lập kế hoạch tìm phương án tổng thể.

## 6. Liên hệ với các nền tảng khoa học máy tính

Biểu diễn tri thức, tìm kiếm và ra quyết định có thể được xem là một chuỗi xử lý thông tin. Mỗi mắt xích phụ thuộc vào những khái niệm cơ bản đã gặp trong khoa học máy tính.

| Nền tảng | Liên hệ cụ thể |
|---|---|
| Logic và tư duy tính toán | Chuyển mô tả mơ hồ thành sự kiện, luật, tiền điều kiện và điều kiện đích có thể kiểm tra |
| Đồ thị và cấu trúc dữ liệu | Danh sách kề lưu hành lang; queue, stack, heap và hash map tổ chức frontier và trạng thái đã thăm |
| Thuật toán và độ phức tạp | Cùng một bài toán nhưng BFS, Dijkstra và A* có khác biệt về thứ tự mở rộng, kết quả và mức sử dụng tài nguyên |
| Cơ sở dữ liệu | Lưu sự kiện, quan hệ, phiên bản bản đồ và dấu thời gian; truy vấn cung cấp dữ kiện cho bộ suy luận |
| Hệ điều hành | Quản lý bộ nhớ cho không gian tìm kiếm lớn, giới hạn thời gian xử lý và ưu tiên nhiệm vụ cần phản ứng nhanh |
| Mạng máy tính | Trạng thái từ cảm biến hay dịch vụ bản đồ có độ trễ, có thể mất kết nối hoặc đến sai thứ tự; dữ liệu cần được đánh giá độ mới |
| Kiểm thử phần mềm | Xác minh quy tắc an toàn, so đường tối ưu trên đồ thị mẫu và thử các tình huống không tìm thấy đường |

Chẳng hạn, cơ sở dữ liệu có thể trả về các hành lang còn hoạt động; một module logic dùng chúng để xác định hành động hợp lệ; A* tìm đường; chương trình điều khiển gửi lệnh; bộ giám sát nhận phản hồi và cập nhật trạng thái. Các thành phần này cần **hợp đồng dữ liệu nhất quán**: chi phí đo bằng đơn vị gì, trạng thái có thể hết hạn khi nào, ai chịu trách nhiệm đánh dấu đường bị chặn.

## 7. Những sai lầm thường gặp và cách kiểm tra mô hình

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Dùng “không có dữ kiện bị chặn” như bằng chứng an toàn | Hệ thống đi vào khu vực chưa được xác minh | Phân biệt sai/đúng/chưa biết; yêu cầu xác nhận an toàn |
| Chỉ đưa vị trí vào trạng thái khi bài toán còn phụ thuộc pin, hàng hóa | Hai tình huống khác nhau bị gộp; lời giải có thể không thực thi được | Liệt kê mọi biến ảnh hưởng tính hợp lệ và mục tiêu |
| Dùng BFS để tối ưu chi phí khác nhau | Chọn đường ít cạnh nhưng đắt hơn | Dùng UCS/Dijkstra hoặc A* với chi phí đúng |
| Dùng heuristic đánh giá quá cao rồi tuyên bố luôn tối ưu | Bảo đảm của A* không còn | Kiểm chứng cận dưới và tính nhất quán nếu cần |
| Xem kế hoạch tính ra là hành động đã hoàn thành | Báo hoàn thành sai khi chuyển động thất bại | Xác nhận trạng thái mới sau hành động |
| Tối ưu tốc độ mà bỏ qua ràng buộc bắt buộc | Chọn phương án vi phạm quy tắc | Lọc hành động hợp lệ trước khi xếp hạng |
| Tin rằng bản đồ và tri thức không thay đổi | Kế hoạch lỗi thời khi môi trường biến động | Dùng dữ liệu có thời điểm, quan sát và lập kế hoạch lại |

Khi thiết kế một tác nhân hướng mục tiêu, hãy kiểm tra lần lượt: **tri thức có nguồn gốc và ngữ nghĩa rõ không; trạng thái có đủ biến không; hành động có đúng tiền điều kiện và hiệu ứng không; mục tiêu có kiểm tra được không; chi phí có đúng đơn vị không; thuật toán có đáp ứng yêu cầu tối ưu và tài nguyên không; hệ thống có xử lý được thay đổi trong lúc thực thi không?**

## 8. Kết nối toàn bộ ví dụ

Với robot kho, các bước giải quyết bài toán được liên kết trực tiếp:

1. **Biểu diễn tri thức:** lưu hành lang, chi phí, vùng an toàn, vị trí hiện tại và số pin còn lại.
2. **Suy luận:** áp dụng luật để xác định những bước di chuyển nào hợp lệ từ mỗi trạng thái.
3. **Mô hình hóa tìm kiếm:** xác định trạng thái đầu, tập hành động, chuyển trạng thái, đích `G` và chi phí đường đi.
4. **Tìm kiếm:** dùng A* với heuristic hợp lệ để tìm `S → A → C → G`, chi phí `7` trong bản đồ ban đầu.
5. **Ra quyết định:** kiểm tra các ràng buộc trước khi chọn hành động; nếu `C` bị khóa, chuyển sang một phương án hợp lệ khác.
6. **Thực thi và học từ phản hồi:** quan sát vị trí và tình trạng hành lang, cập nhật tri thức rồi lập kế hoạch lại khi cần.

**Thông điệp cốt lõi:** muốn máy hành động có mục tiêu, ta cần mô hình rõ *thế giới là gì*, *điều gì có thể thay đổi*, *đích đến được xác định ra sao* và *thế nào là một lựa chọn tốt*. Biểu diễn tri thức tạo nền cho suy luận; tìm kiếm khám phá các khả năng; ra quyết định đưa mục tiêu, ràng buộc và mức độ không chắc chắn vào lựa chọn hành động.
