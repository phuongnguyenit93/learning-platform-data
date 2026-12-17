# Uniform-cost search và vai trò của chi phí cạnh

## 1. Từ bài toán thực tế đến tìm đường có chi phí nhỏ nhất

Trong module **AI_MACHINE_LEARNING**, ta học cách chuyển bài toán thực tế thành bài toán **tìm kiếm, suy luận hoặc học máy**, rồi xây dựng dữ liệu, đặc trưng, mô hình và đánh giá khả năng khái quát hóa. Không phải mọi vấn đề đều cần huấn luyện từ dữ liệu: nếu biết tập trạng thái, các hành động hợp lệ và chi phí của mỗi hành động, ta có thể dùng thuật toán tìm kiếm để tìm lời giải.

Ví dụ, một hệ thống giao hàng cần chọn lộ trình từ kho đến khách. Đường đi ít chặng nhất chưa chắc rẻ nhất: một tuyến có hai đoạn đường thu phí cao có thể đắt hơn tuyến ba đoạn đường thường. Khi mục tiêu là **tối thiểu hóa tổng chi phí**, thuật toán **Uniform-cost search (UCS)** là một lựa chọn nền tảng.

**Mục tiêu sau bài học:**

- Mô hình hóa một bài toán bằng trạng thái, hành động, chi phí cạnh và điều kiện đích.
- Giải thích vì sao UCS luôn ưu tiên **tổng chi phí từ điểm bắt đầu** thay vì số bước hoặc chi phí của riêng cạnh tiếp theo.
- Mô phỏng UCS qua hàng đợi ưu tiên, cập nhật đường đi tốt hơn và loại mục cũ.
- Chỉ ra điều kiện để UCS đầy đủ và tối ưu; phân biệt thuật toán với BFS, greedy best-first search, A* và Dijkstra.
- Viết mã Python triển khai UCS, tự kiểm tra kết quả và nhận diện lỗi mô hình chi phí trong thực tế.

## 2. Mô hình hóa không gian trạng thái và chi phí cạnh

Một bài toán tìm kiếm có thể được mô tả bằng:

| Thành phần | Ý nghĩa | Ví dụ định tuyến |
|---|---|---|
| Trạng thái `s` | Một cấu hình có ý nghĩa cho việc ra quyết định | Xe đang ở giao lộ A |
| Trạng thái đầu `s_0` | Nơi bắt đầu tìm kiếm | Kho S |
| Hành động `a` | Chuyển trạng thái hợp lệ | Đi từ A đến C |
| Hàm chuyển `T(s,a)` | Trạng thái sau khi hành động | `T(A,\text{đi A→C})=C` |
| Kiểm tra đích `Goal(s)` | Xác định trạng thái thỏa yêu cầu | Xe đến khách G |
| Chi phí bước `c(s,a,s')` | Chi phí để thực hiện một hành động | Phí đi A→C là 2 đơn vị |
| Đường đi `\pi` | Chuỗi trạng thái/hành động từ đầu đến đích | S → A → C → G |

Ta thường biểu diễn bằng **đồ thị có trọng số** `G=(V,E,w)`, trong đó `V` là các trạng thái, `E` là các cạnh (hành động hợp lệ) và `w(u,v)` là chi phí cạnh đi từ `u` sang `v`. Đồ thị có thể **có hướng**: chi phí từ A sang B không nhất thiết bằng chiều ngược lại.

Tổng chi phí của đường đi `\pi=(s_0,s_1,\ldots,s_k)` là:

\[
g(\pi)=\sum_{i=0}^{k-1}w(s_i,s_{i+1}).
\]

Đường đi tối ưu là đường hợp lệ có tổng chi phí nhỏ nhất:

\[
\pi^* \in \arg\min_{\pi:s_0\leadsto Goal}g(\pi).
\]

**Chi phí cạnh không phải số cạnh.** Nếu tuyến S → G chỉ có một cạnh chi phí 15, còn tuyến S → A → C → B → G có bốn cạnh với tổng chi phí 8, mục tiêu tối thiểu hóa chi phí sẽ chọn tuyến thứ hai.

### 2.1. Chi phí cạnh biểu diễn điều gì?

Trong cùng một bài toán, mọi chi phí cần có **ý nghĩa thống nhất**:

- **Khoảng cách:** km cho một đoạn đường.
- **Thời gian:** phút dự kiến để hoàn thành một thao tác.
- **Chi phí tiền tệ:** tổng phí vận hành hoặc vận chuyển tính bằng một đơn vị tiền.
- **Năng lượng:** Wh tiêu thụ của robot hoặc thiết bị.
- **Chi phí tổng hợp:** ví dụ `w=\alpha\cdot\text{phút}+\beta\cdot\text{phí}`, với `\alpha,\beta` được quy đổi hoặc hiệu chỉnh theo mục tiêu nghiệp vụ.

Nếu mỗi cạnh mang một đơn vị khác nhau mà không quy đổi, phép cộng tổng chi phí không còn ý nghĩa. Với nhiều tiêu chí (nhanh, rẻ, ít rủi ro), cần định nghĩa rõ trọng số và ràng buộc, hoặc sử dụng phương pháp tối ưu đa mục tiêu.

### 2.2. UCS đánh giá đường đi bằng gì?

UCS gán cho mỗi đường đi từ gốc đến trạng thái `n` một giá trị:

\[
g(n)=\text{tổng chi phí từ }s_0\text{ đến }n.
\]

Hàng đợi ưu tiên (*priority queue*) luôn lấy ra một ứng viên có `g(n)` **nhỏ nhất**. UCS không dùng ước lượng “còn bao xa đến đích”; nó chỉ sử dụng **chi phí đã tích lũy**.

**Chú ý:** Chi phí vừa đi qua một cạnh `w(u,v)` chỉ là một phần của `g(v)=g(u)+w(u,v)`. Chọn cạnh rẻ nhất tại bước hiện tại là chiến lược tham lam cục bộ và **khác với UCS**.

## 3. Quy trình của Uniform-cost search

Ở phiên bản tìm kiếm trên đồ thị hữu hạn, với chi phí cạnh không âm:

1. Đặt `g(s_0)=0`; thêm trạng thái đầu vào hàng đợi ưu tiên, khóa ưu tiên bằng 0.
2. Lấy ứng viên có **tổng chi phí nhỏ nhất** khỏi hàng đợi.
3. Nếu đây là mục đã cũ do có đường khác tốt hơn, bỏ qua. Với cách tổ chức dùng tập `expanded`, cũng bỏ qua trạng thái đã được mở rộng trước đó.
4. **Kiểm tra đích khi lấy trạng thái ra khỏi hàng đợi với chi phí hợp lệ.** Nếu là đích, trả về đường đi và tổng chi phí.
5. Nếu chưa là đích, mở rộng các hành động hợp lệ. Với mỗi cạnh `u\to v` có chi phí `w(u,v)\ge0`, tính `g_{\text{new}}(v)=g(u)+w(u,v)`.
6. Nếu chưa biết đường đến `v` hoặc `g_{\text{new}}(v)<g_{\text{best}}(v)`, cập nhật chi phí tốt nhất, cha của `v` và đưa `v` vào hàng đợi.
7. Lặp lại; nếu hàng đợi rỗng, không tồn tại đường đến đích trong đồ thị đã khám phá.

**Bất biến quan trọng:** khi một trạng thái được lấy ra với chi phí tốt nhất hiện có để mở rộng, và mọi cạnh có chi phí không âm, chi phí đó là nhỏ nhất trong các đường từ điểm bắt đầu đến trạng thái ấy. Ta gọi đây là thời điểm trạng thái được **chốt** (*settled/finalized*).

### 3.1. Vì sao không dừng khi vừa phát hiện đích?

Giả sử từ S có hai cạnh: S → G chi phí 10 và S → A chi phí 1; từ A có cạnh A → G chi phí 1. Nếu dừng ngay lúc sinh ra G từ S, ta nhận đường giá 10. Nhưng khi UCS lấy A (chi phí 1) ra mở rộng, nó tìm được S → A → G với tổng giá 2.

Vì vậy, trong thuật toán có điều kiện chi phí không âm, **dừng khi đích được lấy ra khỏi hàng đợi ở bản ghi hợp lệ có ưu tiên nhỏ nhất**, không dừng lúc đích vừa được sinh hoặc lần đầu được đưa vào hàng đợi.

### 3.2. Trạng thái trùng lặp và cải thiện chi phí

Một trạng thái có thể được tìm đến bằng nhiều đường khác nhau. Ta dùng:

- `best_g[v]`: chi phí nhỏ nhất **đã phát hiện** để đến `v`.
- `parent[v]`: trạng thái đứng trước `v` trên đường đang tốt nhất.
- `expanded`: tập trạng thái đã được lấy ra và mở rộng hợp lệ.
- **Min-heap:** hàng đợi ưu tiên theo `g`.

Nếu dùng thư viện heap chỉ hỗ trợ thêm mục mới, có thể cập nhật `best_g` và **đẩy một mục mới** cho cùng trạng thái. Mục cũ vẫn ở heap nhưng bị bỏ qua khi lấy ra vì `g` của nó không còn bằng `best_g[v]`. Kỹ thuật này gọi là **lazy deletion**; nó tránh yêu cầu sửa ưu tiên trực tiếp (*decrease-key*).

Trong điều kiện chi phí không âm và chỉ cập nhật khi tìm được giá **nhỏ hơn hẳn**, việc mở rộng một trạng thái một lần giúp xử lý các chu trình có chi phí 0 trong đồ thị hữu hạn mà không lặp vô tận.

## 4. Ví dụ từng bước: ít cạnh hơn chưa chắc rẻ hơn

Cho đồ thị **có hướng** dưới đây. Con số trên mũi tên là chi phí cạnh:

```mermaid
flowchart LR
    S((S)) -->|2| A((A))
    S -->|8| B((B))
    S -->|15| G((G))
    A -->|2| C((C))
    A -->|5| D((D))
    C -->|1| B
    C -->|9| G
    B -->|3| G
    D -->|2| G
```

Mục tiêu: tìm đường chi phí nhỏ nhất từ **S** đến **G**.

| Lần xử lý hợp lệ | Trạng thái lấy ra | `g` | Cập nhật khi mở rộng |
|---:|---|---:|---|
| 1 | S | 0 | Phát hiện A: 2, B: 8, G: 15 |
| 2 | A | 2 | Phát hiện C: 4, D: 7 |
| 3 | C | 4 | Cải thiện B từ 8 xuống 5; cải thiện G từ 15 xuống 13 |
| 4 | B | 5 | Cải thiện G từ 13 xuống 8 |
| 5 | D | 7 | Đường qua D đến G có giá 9; không cải thiện G: 8 |
| 6 | G | 8 | Đích được lấy ra với chi phí tốt nhất; dừng |

Theo cách cài heap giữ lại mục cũ, trước khi lấy G: 8, heap có thể lấy ra mục **B: 8** đã lỗi thời và bỏ qua, vì `best_g[B]=5`. Mục cũ **G: 13** và **G: 15** không được dùng để quyết định kết quả.

Đường đi trả về:

\[
S\xrightarrow{2}A\xrightarrow{2}C
\xrightarrow{1}B\xrightarrow{3}G,
\qquad
g(G)=2+2+1+3=\boxed{8}.
\]

So sánh một số đường:

| Đường đi | Số cạnh | Tổng chi phí |
|---|---:|---:|
| S → G | 1 | 15 |
| S → B → G | 2 | 11 |
| S → A → D → G | 3 | 9 |
| S → A → C → G | 3 | 13 |
| **S → A → C → B → G** | **4** | **8** |

Tuyến tối ưu có **nhiều cạnh nhất** trong số các tuyến liệt kê. Đây là lý do số bước và chi phí đường đi phải được phân biệt từ lúc mô hình hóa.

## 5. Cài đặt Python bằng hàng đợi ưu tiên

Ví dụ dưới đây dùng `heapq` và đồ thị dạng danh sách kề. Hàm trả về `(tổng chi phí, đường đi)` hoặc `None` nếu không tìm thấy đích. Chi phí là số thực hữu hạn **không âm**; để bài ví dụ chính xác, ta dùng trọng số nguyên.

```python
from heapq import heappop, heappush
from itertools import count
from math import inf, isfinite


def uniform_cost_search(graph, start, goal):
    """Tìm đường chi phí nhỏ nhất trên đồ thị hữu hạn có trọng số không âm.

    graph: dict[node, list[tuple[next_node, edge_cost]]]
    Trả về (cost, [start, ..., goal]) hoặc None nếu không có đường đi.
    """
    # Kiểm tra trước toàn bộ cạnh: nếu có cạnh âm, UCS có thể trả lời sai.
    for outgoing in graph.values():
        for _, weight in outgoing:
            if not isfinite(weight) or weight < 0:
                raise ValueError("Chi phí cạnh phải hữu hạn và không âm")

    sequence = count()  # Tiebreak khi các trạng thái có cùng chi phí
    frontier = [(0, next(sequence), start)]
    best_g = {start: 0}
    parent = {start: None}
    expanded = set()

    while frontier:
        cost, _, current = heappop(frontier)

        # Bỏ các bản ghi cũ và những trạng thái đã chốt.
        if current in expanded or cost != best_g[current]:
            continue

        # Kiểm tra đích khi pop bản ghi hợp lệ, không phải khi push.
        if current == goal:
            path = []
            node = current
            while node is not None:
                path.append(node)
                node = parent[node]
            path.reverse()
            return cost, path

        expanded.add(current)

        for neighbor, edge_cost in graph.get(current, []):
            new_cost = cost + edge_cost
            if new_cost < best_g.get(neighbor, inf):
                best_g[neighbor] = new_cost
                parent[neighbor] = current
                heappush(
                    frontier, (new_cost, next(sequence), neighbor)
                )

    return None


graph = {
    "S": [("A", 2), ("B", 8), ("G", 15)],
    "A": [("C", 2), ("D", 5)],
    "B": [("G", 3)],
    "C": [("B", 1), ("G", 9)],
    "D": [("G", 2)],
    "G": [],
}

print(uniform_cost_search(graph, "S", "G"))
# (8, ['S', 'A', 'C', 'B', 'G'])

print(uniform_cost_search(graph, "G", "S"))
# None (đồ thị có hướng, G không có cạnh ra)
```

**Giải thích các quyết định cài đặt:**

- Phần kiểm tra trọng số đặt trước vòng tìm kiếm; không để cạnh âm ẩn trong đồ thị khiến thuật toán trả về lời giải sai chỉ vì gặp đích sớm.
- `sequence` bảo đảm heap có thể so sánh hai phần tử khi `g` bằng nhau ngay cả khi kiểu của `node` không hỗ trợ so sánh. Thứ tự phá hòa **không ảnh hưởng đến chi phí tối ưu** với các giả định của UCS.
- `best_g` cho phép thay một đường vừa tìm bằng đường rẻ hơn; `parent` ghi nhận đường hiện tốt nhất để truy vết.
- `expanded` chỉ chứa trạng thái đã được lấy ra hợp lệ. Nếu đánh dấu “đã thăm” ngay lúc **đưa** trạng thái vào heap, có thể chặn một đường tốt hơn được phát hiện sau đó.
- Khi có nhiều đích chấp nhận được, thay phép so sánh `current == goal` bằng vị từ `is_goal(current)`; vẫn kiểm tra sau khi lấy ra khỏi hàng đợi.

Trong hệ thống sản xuất dùng số đo thực, cần quyết định cách biểu diễn và so sánh chi phí nhất quán: có thể quy về số nguyên đơn vị nhỏ (ví dụ mili giây, xu), hoặc sử dụng kiểu số chính xác phù hợp. Việc cộng số thực dấu phẩy động có thể gây sai khác rất nhỏ giữa các tổng chi phí về mặt toán học bằng nhau; không thay điều kiện cập nhật một cách tùy tiện mà chưa xác định quy tắc so sánh.

### 5.1. Tự kiểm tra các trường hợp biên

| Đầu vào | Kết quả mong đợi | Lý do |
|---|---|---|
| `start == goal` | Chi phí 0, đường chỉ gồm `[start]` | Đã ở đích |
| Đích không thể tới | `None` | Heap rỗng mà chưa lấy ra đích |
| Hai đường bằng chi phí | Trả một đường tối ưu bất kỳ | UCS không bắt buộc liệt kê mọi đường đồng hạng |
| Cạnh chi phí 0, kể cả chu trình 0 trên đồ thị hữu hạn | Có thể tìm lời giải tối ưu | Chỉ cập nhật khi `new_cost < best_g`, trạng thái đã chốt không mở rộng lại |
| Cạnh chi phí âm | Báo lỗi | Giả định bảo đảm tính tối ưu không còn đúng |

## 6. Vì sao UCS tìm được đường tối ưu?

Giả sử đồ thị **hữu hạn**, chi phí của mọi cạnh **không âm**, kiểm tra đích được thực hiện khi **lấy ra khỏi hàng đợi bản ghi hợp lệ có `g` nhỏ nhất**, và thuật toán xử lý các trạng thái trùng lặp đúng như mô tả.

Ta có thể lập luận phản chứng:

1. Giả sử UCS lấy đích G ra với chi phí `C`, nhưng thực sự tồn tại đường đến một đích với chi phí `C^*<C`.
2. Xét đường tốt hơn đó. Trước khi lấy G: `C` ra, nếu đường này chưa được hoàn toàn mở rộng, trên đường sẽ có một trạng thái biên chưa xử lý mà **chi phí tiền tố không vượt quá `C^*`** (vì chi phí cạnh không âm). Nếu đường đã hoàn toàn xử lý, đích tương ứng phải đã được đưa vào heap với chi phí không lớn hơn `C^*`.
3. Như vậy hàng đợi vẫn có một ứng viên chi phí `\le C^*<C`. UCS phải lấy ứng viên ấy trước G: `C`, trái với cách chọn phần tử nhỏ nhất.
4. Mâu thuẫn cho thấy khi UCS dừng theo quy tắc trên, chi phí lời giải là tối ưu.

Với một **trạng thái bất kỳ**, lập luận tương tự cho thấy lần đầu trạng thái được chốt thì `g` của nó là nhỏ nhất. Đây cũng là trực giác nền tảng của thuật toán Dijkstra.

### 6.1. Tính đầy đủ và điều kiện về chi phí

- Trên **đồ thị hữu hạn**, nếu mỗi trạng thái có số cạnh ra hữu hạn, chi phí cạnh không âm, kiểm soát trùng lặp đúng, UCS sẽ kết thúc: hoặc tìm ra một đích tối ưu, hoặc xác định không còn trạng thái có thể tiếp cận để xét.
- Trên **không gian trạng thái vô hạn**, tính đầy đủ thường cần thêm **hệ số phân nhánh hữu hạn** và **chi phí mỗi bước có cận dưới dương** `c(s,a,s')\ge\varepsilon>0`. Khi đó, trước một nghiệm tối ưu có giá `C^*`, số mức chi phí cần xét bị chặn; lập luận đầy đủ còn dựa trên việc mỗi trạng thái có hữu hạn nhánh.
- Với **cạnh chi phí bằng 0**, UCS vẫn tối ưu trên đồ thị hữu hạn. Nhưng trong không gian vô hạn, có thể tồn tại vô số trạng thái khác nhau có chi phí 0, khiến thuật toán mãi mở rộng chúng mà chưa đến một đích giá dương.
- Với **cạnh chi phí âm**, thứ tự “đã chốt” không còn được bảo đảm. Ví dụ S → G giá 1, S → A giá 2, A → G giá −3: UCS có thể lấy G: 1 trước A: 2, dù đường S → A → G có tổng giá −1. Chu trình âm còn có thể làm cho bài toán **không có chi phí tối ưu hữu hạn**.

Nếu cần xử lý cạnh âm trên đồ thị hữu hạn, có thể xét thuật toán phù hợp hơn như Bellman–Ford (và phát hiện chu trình âm); không được áp dụng các bảo đảm tối ưu của UCS một cách máy móc.

### 6.2. Độ phức tạp

Với đồ thị hữu hạn có `|V|` đỉnh, `|E|` cạnh và danh sách kề đã có:

- Khi dùng heap nhị phân và cập nhật kiểu **lazy deletion**, mỗi đỉnh được mở rộng tối đa một lần, mỗi cạnh được xét tối đa một lần và mỗi lần cải thiện chi phí tạo một mục heap. Thời gian cận trên thường biểu diễn `O((|V|+|E|)\log(|E|+1))` và bộ nhớ phụ cho `best_g`, `parent`, `expanded` và heap là `O(|V|+|E|)`.
- Với cấu trúc hàng đợi hỗ trợ cập nhật ưu tiên thích hợp, cách biểu diễn độ phức tạp quen thuộc của Dijkstra là `O((|V|+|E|)\log|V|)` trong điều kiện thông dụng của đồ thị hữu hạn.

Nếu đồ thị không được cho sẵn mà các trạng thái được **sinh trong lúc tìm kiếm**, số trạng thái có tổng chi phí không lớn hơn `C^*` mới quyết định lượng mở rộng thực tế. Với hệ số phân nhánh `b` và chi phí mỗi bước ít nhất `\varepsilon>0`, mức mở rộng trong tình huống xấu có thể tăng theo hàm mũ của `C^*/\varepsilon`. Vì thế UCS có thể tốn nhiều bộ nhớ khi không gian tìm kiếm lớn, dù bảo đảm lời giải tối ưu.

## 7. Phân biệt UCS với các phương pháp tìm kiếm khác

| Thuật toán | Tiêu chí chọn tiếp | Điều kiện/đặc điểm quan trọng | Phù hợp khi |
|---|---|---|---|
| **BFS** (*breadth-first search*) | Số bước từ gốc nhỏ nhất | Tối ưu số cạnh; tối ưu chi phí nếu các cạnh cùng chi phí dương cố định | Mọi hành động có “giá” ngang nhau |
| **UCS** | Tổng chi phí đã đi `g(n)` nhỏ nhất | Tối ưu chi phí với cạnh không âm và điều kiện tìm kiếm phù hợp | Chi phí các bước khác nhau, chưa có heuristic |
| **Greedy best-first search** | Ước lượng còn lại `h(n)` nhỏ nhất | Có thể nhanh nhưng không bảo đảm tối ưu | Muốn ưu tiên hướng có vẻ gần đích và chấp nhận rủi ro đường tốn kém |
| **A*** | `f(n)=g(n)+h(n)` nhỏ nhất | Khi `h` phù hợp (đặc biệt nhất quán với cách chốt trạng thái), có bảo đảm tối ưu | Có heuristic hữu ích và đáng tin |
| **Dijkstra** | Khoảng cách ngắn nhất tạm thời từ gốc | Cùng nguyên lý mở rộng theo `g` với UCS trên đồ thị trọng số không âm | Tìm đường ngắn nhất đến nhiều đỉnh hoặc toàn bộ đỉnh |

**Quan hệ quan trọng:**

- Có thể xem UCS là tìm kiếm theo tiêu chí của Dijkstra, thường dừng khi gặp **một đích** thỏa yêu cầu; Dijkstra thường được trình bày để tính đường ngắn nhất từ một nguồn đến **mọi đỉnh** có thể đến.
- A* với `h(n)=0` cho mọi trạng thái hoạt động như UCS (nếu các quy tắc xử lý trùng và dừng tương ứng). Heuristic **không** phải chi phí cạnh; `h(n)` chỉ là ước lượng phần chi phí **chưa đi**.
- BFS có thể giải được trường hợp đặc biệt mà chi phí mọi cạnh bằng nhau, nhưng nếu cạnh có trọng số khác nhau, BFS tìm **ít bước nhất**, không nhất thiết là **rẻ nhất**.

## 8. Thiết kế chi phí đúng với bài toán thực tế

Thuật toán có thể trả về đường tối ưu **theo đúng hàm chi phí đã cung cấp**, nhưng nếu hàm đó không phản ánh mục tiêu nghiệp vụ, lời giải vẫn không phù hợp.

### 8.1. Ví dụ vận hành robot

Một robot kho hàng có thể di chuyển trên các ô lưới. Nếu mỗi bước chi phí 1, BFS là phương án đơn giản. Nhưng nếu đi qua vùng có sàn dốc tiêu hao 4 đơn vị năng lượng, còn ô bằng phẳng tiêu hao 1, hãy gán trọng số cạnh tương ứng và dùng UCS để tối thiểu hóa **tổng năng lượng**.

Một đường có 6 ô đều chi phí 1 sẽ tiêu hao 6, còn một đường 3 ô có chi phí lần lượt 1, 4 và 4 sẽ tiêu hao 9. UCS chọn tuyến 6 ô nếu các tuyến đều hợp lệ. Để áp dụng thực tế, phải xác định chi phí là năng lượng tiêu thụ dự kiến, đo và hiệu chỉnh theo điều kiện vận hành; đường ngắn nhất theo khoảng cách chưa chắc tiết kiệm pin nhất.

### 8.2. Tránh các sai lầm khi gán trọng số

1. **Không đặt trọng số âm chỉ để biểu diễn “được thưởng”.** UCS giả định chi phí cạnh không âm. Nếu có doanh thu, chiết khấu hoặc phần thưởng, hãy xem xét định nghĩa mục tiêu/ràng buộc hoặc dùng thuật toán phù hợp với tối ưu phần thưởng. Cộng cùng một hằng số vào mọi cạnh âm để làm chúng dương có thể **thay đổi đường tối ưu** nếu các đường có số cạnh khác nhau.
2. **Không trộn km, phút và đồng tiền bằng phép cộng thẳng.** Phải quy đổi đơn vị hoặc ước lượng hệ số phản ánh đánh đổi nghiệp vụ.
3. **Không bỏ qua trạng thái phụ ảnh hưởng đến hành động tương lai.** Nếu robot chỉ còn 20% pin, “ở nút A” chưa đủ mô tả trạng thái. Có thể cần `(A,\text{mức pin})` và cạnh tương ứng để bảo đảm các đường hợp lệ.
4. **Không dùng chi phí tĩnh khi thực tế thay đổi mạnh theo thời gian.** Nếu thời gian đi đường phụ thuộc giờ xuất phát, trạng thái có thể cần chứa thời điểm và phương pháp định tuyến phải bảo đảm giả định cho chi phí phụ thuộc thời gian. UCS tiêu chuẩn trong bài này áp dụng cho chi phí cạnh cố định, không âm.
5. **Không đồng nhất dự đoán với tối ưu quyết định.** Mô hình học máy có thể **ước lượng** thời gian đi đường, xác suất hỏng máy hoặc nhu cầu; thuật toán tìm kiếm dùng các ước lượng đó như đầu vào để chọn hành động. Nếu chi phí được dự đoán có sai số, lời giải chỉ tối ưu theo **chi phí ước tính**, chưa chắc tối ưu trên thực tế.

Đây chính là cầu nối giữa tìm kiếm và học máy: dữ liệu giúp tạo ra các ước lượng; định nghĩa trạng thái, cạnh và chi phí giúp biến các ước lượng ấy thành quyết định tối ưu theo một tiêu chí đã công bố.

## 9. Luyện tập

**Bài 1 — Xếp thứ tự ưu tiên.** Một heap UCS đang có ba ứng viên: `(A,g=4)`, `(B,g=9)`, `(C,g=6)`. Từ A có cạnh đến B chi phí 2. Hãy cho biết UCS cập nhật `best_g[B]` thành bao nhiêu và trạng thái nào được ưu tiên xử lý tiếp, nếu không phát sinh ứng viên khác.

**Bài 2 — Phát hiện lỗi kiểm tra đích.** Đồ thị S → G chi phí 10, S → A chi phí 1, A → G chi phí 1. Một chương trình dừng ngay khi duyệt cạnh S → G. Sai ở đâu? Tổng chi phí tối ưu là bao nhiêu?

**Bài 3 — Các chi phí không bằng nhau.** Có hai đường từ S đến G: `P_1` gồm hai cạnh giá 7 và 1; `P_2` gồm bốn cạnh giá 1, 1, 1 và 2. BFS và UCS ưu tiên lời giải nào nếu các đường đều hợp lệ và không có đường khác? Giải thích mục tiêu mỗi thuật toán.

**Bài 4 — Trọng số bằng 0 và âm.** Có đồ thị hữu hạn với chu trình A → B giá 0, B → A giá 0 và cạnh A → G giá 5. Vì sao UCS có `expanded` và chỉ cập nhật khi `new_cost<best_g` không cần mở rộng chu trình 0 vô hạn? Nếu thêm một cạnh giá −2, còn có thể áp dụng chứng minh tối ưu ở mục 6 không?

**Bài 5 — Thiết kế chi phí.** Một công ty vận tải muốn tối ưu đồng thời thời gian và tiền xăng, nhưng đường bị cấm không thể đi qua. Đề xuất trạng thái, cạnh, chi phí có đơn vị nhất quán và cách biểu diễn điều kiện đường cấm. Nếu phải tôn trọng giới hạn nhiên liệu, trạng thái cần mở rộng thế nào?

**Bài 6 — Tự mô phỏng.** Với đồ thị ở mục 4, hãy ghi lại `best_g` và `parent` sau khi xử lý xong C, rồi nêu thứ tự các trạng thái được mở rộng tiếp trước khi dừng. Chỉ rõ vì sao `B:8` là mục lỗi thời.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Từ A: 4 cộng 2 bằng 6 nên cập nhật `best_g[B]=6` (tốt hơn 9); các mục hợp lệ tiếp theo là B: 6 và C: 6, đồng hạng nên thứ tự xử lý phụ thuộc quy tắc phá hòa. Nếu vẫn còn B: 9 trong heap, mục đó phải bị bỏ qua khi lấy ra.
2. Đích phải được kiểm tra lúc pop hợp lệ khỏi hàng đợi ưu tiên. Đường S → A → G có giá `1+1=2`, rẻ hơn 10.
3. BFS hướng đến đường hai cạnh `P_1`; UCS chọn `P_2` vì tổng giá `1+1+1+2=5` nhỏ hơn `7+1=8`.
4. Các bước giá 0 không tạo ra một đường **rẻ hơn hẳn** đến trạng thái đã biết bằng 0; mỗi trạng thái hữu hạn được chốt tối đa một lần. Nếu có cạnh âm, không còn bảo đảm chi phí chốt là tối ưu, nên không được áp dụng chứng minh hiện có.
5. Có thể lấy trạng thái là giao lộ, cạnh là đoạn đường cho phép đi. Chi phí ví dụ `w=\alpha\cdot t+\beta\cdot f`, trong đó thời gian `t` và nhiên liệu `f` được quy đổi về một đơn vị giá trị qua các hệ số dương đã xác định; hoặc đặt một tiêu chí là mục tiêu và tiêu chí còn lại là ràng buộc. Đường cấm **không đưa vào danh sách cạnh hợp lệ**. Nếu mức nhiên liệu ảnh hưởng đến những bước tiếp theo, trạng thái cần ghi `(v,\text{nhiên liệu còn lại})` và kiểm tra lượng tiêu hao theo từng hành động.
6. Sau C: `best_g=\{S:0,A:2,B:5,G:13,C:4,D:7\}`, `parent[A]=S`, `parent[B]=C`, `parent[C]=A`, `parent[D]=A`, `parent[G]=C`. Các trạng thái mở rộng hợp lệ tiếp theo là B: 5, D: 7, G: 8 (đích). B: 8 đã được sinh trước đó từ S, nhưng `best_g[B]` đã giảm xuống 5, vì vậy B: 8 chỉ là mục heap cũ cần bỏ qua.

</details>

## 10. Tổng kết

UCS giải bài toán tìm kiếm theo **tổng chi phí của đường đi đã thực hiện** `g(n)`. Hàng đợi ưu tiên giúp nó mở rộng ứng viên rẻ nhất, còn cơ chế cập nhật `best_g` giúp thay một đường chưa tốt bằng đường rẻ hơn. **Chi phí cạnh không âm**, kiểm tra đích **khi pop**, và xử lý các trạng thái trùng lặp đúng là những điều kiện then chốt để hiểu bảo đảm tối ưu.

Trong một hệ thống AI thực tế, kết quả tìm kiếm chỉ có ý nghĩa nếu **đơn vị chi phí**, các hành động hợp lệ và cách biểu diễn trạng thái đúng với bài toán cần giải. Hãy xác định tiêu chí tối ưu trước, sau đó mới lựa chọn UCS, thuật toán khác hoặc mô hình học máy để ước lượng đầu vào cho quá trình ra quyết định.
