# Chiến lược tìm kiếm theo chiều sâu với DFS

## Mục tiêu học tập

Trong AI_MACHINE_LEARNING, không phải mọi bài toán đều bắt đầu bằng một tập dữ liệu gán nhãn và một mô hình cần huấn luyện. Nhiều bài toán thực tế cần **tìm một chuỗi hành động** dẫn từ trạng thái ban đầu đến trạng thái mục tiêu: đi qua mê cung, tìm lộ trình trong mạng liên kết, kiểm tra một cấu hình hoặc thử các phương án phân công. **Depth-First Search (DFS, tìm kiếm theo chiều sâu)** là một chiến lược nền tảng để khám phá không gian trạng thái của những bài toán đó.

Sau bài học, bạn có thể:

1. Mô hình hóa bài toán tìm kiếm bằng **trạng thái, hành động, hàm chuyển trạng thái, trạng thái đầu và điều kiện đích**.
2. Giải thích DFS dùng **ngăn xếp (stack, LIFO)** như thế nào và lần theo thứ tự các trạng thái được thăm.
3. Cài đặt DFS có đánh dấu trạng thái đã phát hiện để tránh chu trình và **truy vết đường đi** đến đích.
4. Phân tích thời gian, bộ nhớ, tính đầy đủ (completeness) và tính tối ưu (optimality) theo đúng giả định.
5. So sánh DFS với BFS, tìm kiếm giới hạn độ sâu và tìm kiếm lặp sâu; nhận diện lúc DFS phù hợp hoặc không phù hợp.

## 1. Từ nhu cầu thực tế đến bài toán tìm kiếm

Giả sử một hệ thống cần tìm đường từ vị trí **A** đến vị trí **F** qua các điểm kết nối. Trước khi áp dụng thuật toán, cần xác định:

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| Trạng thái (`state`) | Đang ở đâu, hoặc cấu hình hiện tại là gì? | Vị trí `A`, `B`, ... |
| Trạng thái đầu (`start`) | Bắt đầu từ trạng thái nào? | `A` |
| Hành động (`action`) | Ở một trạng thái có thể làm gì? | Đi theo một cạnh hợp lệ |
| Hàm chuyển (`successors`) | Thực hiện hành động dẫn tới trạng thái nào? | Từ `A` có thể sang `B` hoặc `C` |
| Kiểm tra đích (`goal test`) | Khi nào được coi là tìm thấy lời giải? | Trạng thái hiện tại là `F` |
| Chi phí (`cost`) | Cần tối thiểu hóa điều gì, nếu có? | Số bước, thời gian hoặc quãng đường |

**Không gian trạng thái** là tập trạng thái có thể gặp cùng những phép chuyển giữa chúng. Biểu diễn thường dùng là **đồ thị**: mỗi đỉnh là một trạng thái, mỗi cạnh là một phép chuyển. Đồ thị có thể có hướng hoặc vô hướng. Một **cây tìm kiếm** là cách triển khai các chuỗi hành động bắt đầu từ trạng thái đầu; cùng một trạng thái của đồ thị có thể xuất hiện nhiều lần trong cây tìm kiếm nếu có nhiều đường dẫn tới nó.

Việc xác định đầy đủ trạng thái rất quan trọng. Ví dụ, nếu còn phải xét lượng nhiên liệu, hai lần đến cùng vị trí với lượng nhiên liệu khác nhau **có thể là hai trạng thái khác nhau**. Đánh dấu đã thăm chỉ bằng vị trí lúc đó có thể bỏ sót lời giải hợp lệ.

Trong chương **Tìm kiếm cơ bản**, ta giả định trước rằng có thể liệt kê các trạng thái kế tiếp và kiểm tra đích. DFS không cần học tham số từ dữ liệu; nó khám phá trực tiếp không gian trạng thái do bài toán cung cấp.

## 2. Ý tưởng cốt lõi: đi sâu trước khi quay lui

DFS bắt đầu từ trạng thái đầu, chọn một nhánh và tiếp tục **đi sâu nhất có thể** theo nhánh đó. Khi gặp trạng thái đích, thuật toán có thể dừng. Nếu nhánh hiện tại hết đường hoặc chỉ còn những trạng thái đã thăm, DFS **quay lui (backtrack)** để thử nhánh còn lại.

Ngăn xếp hoạt động theo nguyên tắc **vào sau, ra trước** (Last In, First Out, LIFO):

- Trạng thái mới được đưa lên đỉnh ngăn xếp.
- Mỗi vòng lặp lấy trạng thái ở đỉnh ra xử lý.
- Những lựa chọn chưa xử lý được giữ lại để quay về sau.

Hai cách triển khai phổ biến là **đệ quy** (ngăn xếp lời gọi hàm ngầm định) và **ngăn xếp tường minh**. Với đồ thị có chu trình, cần quản lý trạng thái đã thăm để không lặp vô hạn trên cùng các đỉnh.

```mermaid
flowchart TD
    A["A: bắt đầu"] --> B["B"]
    A --> C["C"]
    B --> D["D"]
    B --> E["E"]
    C --> F["F: đích"]
    E --> F
```

Trong ví dụ này, danh sách đỉnh kề có **thứ tự ưu tiên từ trái sang phải**:

```text
A -> [B, C]
B -> [D, E]
C -> [F]
D -> []
E -> [F]
F -> []
```

Đây là đồ thị có hướng. Nếu DFS ưu tiên con bên trái, thứ tự **lấy trạng thái ra để xử lý** cho đến khi thấy đích là:

**A → B → D → E → F**.

Đường đi lời giải được truy vết từ trạng thái đích lại là:

**A → B → E → F**.

Phải phân biệt **thứ tự thăm** với **đường đi được trả về**: D được thăm, nhưng không nằm trên đường đi từ A đến F.

### Theo dõi ngăn xếp từng bước

Với thuật toán ngăn xếp ở phần 4, đánh dấu trạng thái **ngay khi đưa vào ngăn xếp** và thêm các hàng xóm theo thứ tự đảo ngược. Trong bảng dưới, phần tử bên phải là **đỉnh ngăn xếp**:

| Bước | Lấy ra | Thêm vào ngăn xếp | Ngăn xếp sau bước |
| --- | --- | --- | --- |
| Khởi tạo | — | A | `[A]` |
| 1 | A | C rồi B | `[C, B]` |
| 2 | B | E rồi D | `[C, E, D]` |
| 3 | D | Không có | `[C, E]` |
| 4 | E | F | `[C, F]` |
| 5 | F | Nhận ra đích và dừng | `[C]` (không xử lý tiếp) |

Vì **B** được đưa vào sau **C**, B được lấy ra trước. Vì **D** được đưa vào sau **E**, D được xét trước E. Trạng thái C vẫn nằm trong ngăn xếp khi tìm thấy F; thuật toán có thể dừng sớm mà không cần duyệt hết đồ thị.

> **Lưu ý về thứ tự:** DFS là một *chiến lược*, không quy định duy nhất thứ tự duyệt. Thứ tự hàng xóm, cách đánh dấu đã thăm và thời điểm kiểm tra đích có thể làm thứ tự các trạng thái được xử lý khác nhau. Khi mô tả hoặc kiểm thử DFS, cần nêu rõ các quy ước này.

## 3. Thuật toán DFS trên đồ thị

Một phiên bản DFS tìm **một đường đi** tới đích sử dụng ba cấu trúc:

1. `stack`: các trạng thái được phát hiện nhưng chưa xử lý.
2. `discovered`: tập trạng thái đã phát hiện, kể cả những trạng thái còn chờ trong ngăn xếp.
3. `parent`: nút cha tạo ra đường dẫn đến một trạng thái, dùng truy vết lời giải.

Quy trình:

```text
DFS(graph, start, goal):
    stack = [start]
    discovered = {start}
    parent[start] = None

    trong khi stack không rỗng:
        current = lấy phần tử cuối của stack
        nếu current là goal:
            trả về đường đi truy vết từ parent

        với neighbor trong các hàng xóm của current theo thứ tự đảo ngược:
            nếu neighbor chưa thuộc discovered:
                thêm neighbor vào discovered
                parent[neighbor] = current
                đưa neighbor vào stack

    trả về "không có đường đi"
```

Việc đánh dấu **ngay khi phát hiện/đưa vào ngăn xếp** bảo đảm mỗi trạng thái được thêm tối đa một lần trong phiên bản này. Duyệt hàng xóm theo thứ tự đảo ngược là cách khiến lựa chọn được liệt kê trước sẽ nằm trên đỉnh ngăn xếp khi có nhiều con mới.

Nếu một đỉnh có thể được đi tới bằng nhiều đường, `parent` được thiết lập **lúc phát hiện lần đầu** và không bị ghi đè. Nhờ vậy, chuỗi cha vẫn là đường đi hợp lệ. Tuy nhiên, trên đồ thị có cạnh chéo hoặc trạng thái chung, cách đánh dấu lúc **đưa vào ngăn xếp** có thể cho thứ tự thăm và cây cha khác DFS đệ quy đánh dấu lúc **bước vào nút**; cả hai đều triển khai chính sách đi sâu và đều tìm được đích trong đồ thị hữu hạn, nhưng cần thống nhất quy ước khi so sánh kết quả.

### Tại sao cần tập đã thăm?

Ví dụ đồ thị có chu trình `A → B → C → A`. Nếu chỉ đi theo cạnh mà không nhận diện trạng thái đã gặp, thuật toán có thể đi vòng **A, B, C, A, B, C, ...** mãi mãi. Đánh dấu đã phát hiện cho phép mỗi đỉnh được đưa vào ngăn xếp một lần, bảo đảm quá trình dừng với **đồ thị hữu hạn có thể liệt kê**.

Nếu chỉ đang duyệt một **cây thực sự** (không có cạnh quay lại tổ tiên và không có trạng thái trùng lặp), việc đánh dấu toàn cục có thể không cần. Với đồ thị tổng quát, bỏ qua cơ chế này thường là lỗi nghiêm trọng.

## 4. Cài đặt DFS bằng Python và truy vết đường đi

Đoạn mã sau hoạt động trên đồ thị biểu diễn bằng **danh sách kề**, dừng khi tìm thấy đích và trả về cả đường đi lẫn thứ tự xử lý trạng thái:

```python
from typing import Optional


def dfs_path(
    graph: dict[str, list[str]],
    start: str,
    goal: str,
) -> tuple[Optional[list[str]], list[str]]:
    stack = [start]             # LIFO: pop() lấy phần tử cuối
    discovered = {start}       # Đánh dấu khi đưa vào stack
    parent: dict[str, Optional[str]] = {start: None}
    visit_order: list[str] = []

    while stack:
        current = stack.pop()
        visit_order.append(current)

        if current == goal:
            path: list[str] = []
            node: Optional[str] = goal
            while node is not None:
                path.append(node)
                node = parent[node]
            path.reverse()
            return path, visit_order

        # Đảo ngược để ưu tiên phần tử bên trái trong danh sách kề.
        for neighbor in reversed(graph.get(current, [])):
            if neighbor not in discovered:
                discovered.add(neighbor)
                parent[neighbor] = current
                stack.append(neighbor)

    return None, visit_order


graph = {
    "A": ["B", "C"],
    "B": ["D", "E"],
    "C": ["F"],
    "D": [],
    "E": ["F"],
    "F": [],
}

path, order = dfs_path(graph, "A", "F")
print("Thứ tự xử lý:", order)
print("Đường đi:", path)
```

Kết quả dự kiến:

```text
Thứ tự xử lý: ['A', 'B', 'D', 'E', 'F']
Đường đi: ['A', 'B', 'E', 'F']
```

**Những trường hợp cần thử:**

- Nếu `start == goal`, hàm trả về đường đi chỉ gồm nút đầu.
- Nếu không tồn tại đường từ `start` tới `goal` trong đồ thị hữu hạn, hàm trả về `None` cho đường đi và thứ tự những đỉnh đã xử lý.
- Nếu một đỉnh không xuất hiện như khóa trong `graph`, `graph.get(current, [])` coi nó là đỉnh không có cạnh đi ra.
- Nếu đồ thị có chu trình, `discovered` ngăn việc thêm lại những đỉnh đã phát hiện.
- Nếu danh sách kề trùng phần tử, mỗi đỉnh vẫn chỉ được phát hiện một lần.

Hàm này giả định tên trạng thái là chuỗi, có thể so sánh bằng nhau và dùng làm khóa của `set`/`dict`. Khi trạng thái là một cấu trúc phức tạp, cần tạo **khóa trạng thái** ổn định, chứa đầy đủ thông tin ảnh hưởng tới các hành động và mục tiêu.

### Phiên bản DFS đệ quy

Đệ quy thể hiện trực quan quy tắc “thử sâu, rồi quay lui”:

```python
def dfs_recursive(graph: dict[str, list[str]], start: str, goal: str):
    visited = set()
    parent = {start: None}
    order = []

    def visit(node: str) -> bool:
        visited.add(node)
        order.append(node)
        if node == goal:
            return True
        for neighbor in graph.get(node, []):
            if neighbor not in visited:
                parent[neighbor] = node
                if visit(neighbor):
                    return True
        return False

    if not visit(start):
        return None, order

    path = []
    node = goal
    while node is not None:
        path.append(node)
        node = parent[node]
    return list(reversed(path)), order
```

Trong phiên bản này, một nút được đánh dấu khi hàm `visit` bắt đầu xử lý nút đó, và lần gọi con hoàn thành trước khi xử lý hàng xóm tiếp theo. Đó là DFS đệ quy thường dùng để xác định thời điểm vào/ra đỉnh, phát hiện chu trình, duyệt thành phần liên thông hoặc sắp xếp topo (với những điều kiện thích hợp). Đệ quy ngắn gọn nhưng có thể chạm **giới hạn độ sâu lời gọi** hoặc tràn ngăn xếp trên đồ thị rất sâu; ngăn xếp tường minh giúp kiểm soát đường đi và bộ nhớ theo cách khác.

## 5. Độ phức tạp và những giả định cần nói rõ

### 5.1. Duyệt **đồ thị hữu hạn** bằng danh sách kề

Gọi:

- `V`: số đỉnh có thể truy cập từ trạng thái đầu (hoặc số đỉnh toàn đồ thị nếu cần duyệt tất cả).
- `E`: số cạnh liên quan đến những đỉnh này.

Với cả hai phiên bản ở trên, khi tập đã thăm ngăn mỗi đỉnh được xử lý quá một lần và mỗi danh sách kề được duyệt tối đa một lần:

\[
\boxed{T(V,E)=O(V+E)}.
\]

Thuật toán phải xem mỗi cạnh của đỉnh được xử lý tối đa một lần; nếu dừng sớm tại đích, công việc thực tế có thể ít hơn.

**Bộ nhớ phụ trợ** cho phiên bản ngăn xếp đánh dấu lúc thêm:

\[
\boxed{S(V)=O(V)}
\]

gồm `discovered`, `parent`, `visit_order`, ngăn xếp và đường đi khi trả kết quả. Bộ nhớ chứa **chính đồ thị đầu vào** `O(V+E)` không tính trong bộ nhớ phụ trợ này.

Với bản đệ quy, tập `visited` và `parent` tốn `O(V)`; ngăn xếp gọi hàm có độ sâu tối đa `O(V)` trên đường đi không lặp, nên tổng bộ nhớ phụ trợ vẫn `O(V)`.

Nếu biểu diễn đồ thị bằng **ma trận kề** và phải quét toàn bộ hàng để lấy hàng xóm của một đỉnh, DFS có thể mất `O(V^2)` thời gian. Vì vậy khi nêu độ phức tạp, luôn chỉ rõ biểu diễn dữ liệu.

### 5.2. Phân tích theo cây tìm kiếm của AI

Trong các bài toán AI, đồ thị trạng thái có thể không được liệt kê sẵn. Thay vào đó, một hàm sinh trạng thái kế tiếp tạo ra **cây tìm kiếm** với:

- `b`: hệ số phân nhánh tối đa (mỗi nút có tối đa `b` con).
- `m`: độ sâu tối đa của không gian tìm kiếm hữu hạn.
- `d`: độ sâu của một lời giải nông nhất (nếu có).

Trong trường hợp xấu nhất, số nút của cây đến mức `m` là:

\[
1+b+b^2+\cdots+b^m=O(b^m)\quad\text{khi }b>1.
\]

Do đó DFS trên cây tìm kiếm có **thời gian tệ nhất `O(b^m)`**. Khi lưu các nhánh còn chờ tại mỗi độ sâu, **bộ nhớ frontier** thường được ghi là **`O(bm)`**, nhỏ hơn đáng kể so với frontier của BFS ở cây phân nhánh rộng. Đây là phân tích *theo cây tìm kiếm*, **không đồng nhất** với `O(V+E)` của DFS trên đồ thị hữu hạn đã loại các trạng thái lặp.

Phân tích `O(bm)` giả định mỗi mức giữ nhiều nhất `O(b)` lựa chọn đang chờ; nếu các trạng thái được sinh và lưu toàn bộ theo cách khác, chi phí thực tế còn phụ thuộc cấu trúc dữ liệu. Nếu thêm tập đã thăm toàn cục để loại trạng thái lặp trong đồ thị lớn, bộ nhớ có thể tăng theo **số trạng thái khác nhau đã phát hiện**, không còn chỉ phụ thuộc `b m`.

### 5.3. Tính đầy đủ và tính tối ưu

**Tính đầy đủ (completeness)** hỏi: “Nếu tồn tại lời giải, thuật toán có chắc chắn tìm ra không?”

- **Có**, với đồ thị trạng thái **hữu hạn**, hàm sinh hàng xóm đầy đủ và việc đánh dấu đã thăm chính xác: DFS có thể duyệt hết các đỉnh truy cập được, rồi tìm thấy đích nếu đích nằm trong số đó.
- **Không bảo đảm**, trong một không gian tìm kiếm **vô hạn theo chiều sâu**: DFS có thể đi mãi theo một nhánh vô hạn dù có đích ở nhánh khác. Nếu bỏ đánh dấu đã thăm trên đồ thị có chu trình, DFS cũng có thể không dừng.
- Nếu áp dụng **giới hạn độ sâu**, thuật toán chỉ bảo đảm tìm thấy đích trong phạm vi được xét theo các giả định thích hợp; đích sâu hơn giới hạn có thể bị bỏ qua.

**Tính tối ưu (optimality)** hỏi: “Lời giải tìm được có chắc là lời giải tốt nhất theo chi phí cần tối thiểu hóa không?”

**Không.** DFS dừng ở lời giải đầu tiên bắt gặp; thứ tự mở rộng không được sắp theo độ dài đường đi hay tổng chi phí. Ngay cả khi mọi cạnh có cùng chi phí, DFS vẫn có thể trả về đường đi dài hơn đường đi ngắn nhất.

Trong ví dụ ở phần 2:

- DFS ưu tiên B tìm ra `A → B → E → F`: **3 cạnh**.
- Trong khi đó `A → C → F` chỉ có **2 cạnh**.

Nếu mục tiêu là **ít bước nhất** trên đồ thị không trọng số, nên xem xét BFS. Nếu muốn **chi phí nhỏ nhất** với các cạnh có trọng số không âm, có thể dùng uniform-cost search hoặc Dijkstra; nếu có heuristic phù hợp, có thể dùng A* với điều kiện bảo đảm tương ứng.

## 6. So sánh DFS với các chiến lược tìm kiếm khác

| Chiến lược | Cách chọn nút tiếp theo | Tìm được lời giải nông nhất? | Thế mạnh và lưu ý |
| --- | --- | --- | --- |
| **DFS** | Nút ở đỉnh stack (đi sâu trước) | **Không** bảo đảm | Bộ nhớ frontier thấp trong cây tìm kiếm, hợp bài toán cần tìm *một* lời giải hoặc duyệt cấu trúc sâu |
| **BFS** | Nút đầu queue (duyệt theo tầng) | **Có**, theo số cạnh trong đồ thị không trọng số nếu kiểm tra đích đúng | Tốt khi cần ít bước nhất, nhưng frontier có thể rất lớn |
| **Depth-limited search (DLS)** | DFS nhưng ngừng mở rộng sau độ sâu `L` | Không bảo đảm | Chặn việc xuống quá sâu, nhưng có thể bỏ qua đích nằm sâu hơn `L` |
| **Iterative deepening DFS (IDDFS)** | Chạy DLS lần lượt với giới hạn `0,1,2,\ldots` | **Có**, theo độ sâu khi hệ số phân nhánh hữu hạn và các giả định tìm kiếm phù hợp | Kết hợp thứ tự theo độ sâu với bộ nhớ frontier kiểu DFS, đổi lại một số nút được duyệt lặp |
| **Uniform-cost search / Dijkstra** | Nút có chi phí đường đi tích lũy nhỏ nhất | Tối ưu theo tổng chi phí với điều kiện phù hợp | Dùng khi cạnh có chi phí khác nhau; với Dijkstra, trọng số cần không âm |

Đối với **cây tìm kiếm** có hệ số phân nhánh `b>1` và lời giải nông nhất ở độ sâu `d`, BFS thường cần `O(b^d)` thời gian và bộ nhớ theo số nút ở các tầng gần `d`. IDDFS trong giả định phân nhánh hữu hạn và phí sinh nút tương đương có thời gian `O(b^d)` và bộ nhớ frontier `O(bd)`, mặc dù các tầng nông được tìm lại trong nhiều vòng. Đó là lý do IDDFS hữu ích khi chưa biết trước `d` và không muốn lưu frontier lớn của BFS.

Không nên kết luận “DFS luôn nhanh hơn BFS” hoặc ngược lại. Thứ tự hàng xóm, vị trí đích, số nhánh, độ sâu, ràng buộc bộ nhớ và yêu cầu tối ưu sẽ quyết định phương pháp phù hợp.

## 7. Ứng dụng thực tế và các biến thể đáng biết

### 7.1. Những ứng dụng của DFS

- **Kiểm tra khả năng đi tới:** có đường từ một trang/nút/trạng thái sang đích hay không?
- **Thành phần liên thông:** trong đồ thị vô hướng, duyệt DFS từ một đỉnh để xác định toàn bộ đỉnh thuộc cùng thành phần.
- **Phát hiện chu trình:** trong đồ thị có hướng, kết hợp trạng thái `chưa thăm / đang trên ngăn xếp đệ quy / đã xử lý` để phát hiện cạnh ngược; trong đồ thị vô hướng, xét quan hệ với cha khi gặp đỉnh đã thăm.
- **Sắp xếp topo:** dùng thời điểm hoàn tất DFS trên **đồ thị có hướng không chu trình (DAG)**; nếu có chu trình, không thể có thứ tự topo hợp lệ.
- **Backtracking:** thử gán giá trị, nếu vi phạm ràng buộc thì quay lui và thử lựa chọn khác, chẳng hạn tô màu bản đồ hoặc giải Sudoku.

Các bài toán trên cùng dùng nguyên tắc đi sâu và quay lui nhưng **không nhất thiết dùng nguyên xi** hàm `dfs_path`. Ví dụ, phát hiện chu trình cần phân biệt đỉnh đã thăm nhưng đang hoạt động với đỉnh đã hoàn tất; tìm *tất cả* lời giải có thể cần duy trì ràng buộc riêng theo **đường đi hiện tại** thay vì khóa mọi trạng thái bằng một tập `visited` toàn cục.

### 7.2. Khi cần tìm tất cả đường đi hoặc tất cả cấu hình

Hàm trong phần 4 dừng ngay khi tìm thấy một đích và dùng `discovered` toàn cục, vì thế **không liệt kê tất cả đường đi** đến đích.

Giả sử tồn tại `A → B → F` và `A → C → F`. Sau khi trạng thái F đã được phát hiện qua một nhánh, nhánh còn lại có thể bị bỏ qua. Điều này hợp lý khi mục tiêu chỉ là *tìm một đường đi tới một trạng thái*; nó **không** phù hợp với yêu cầu liệt kê mọi đường đi đơn (không lặp đỉnh) hoặc mọi cách gán biến.

Để tìm các đường đi đơn, một cách là duy trì `on_path` (các đỉnh trên đường đi đang xét), thêm trước khi xuống sâu và loại khi quay lui. Trong bài toán tổ hợp, cần xác định đầy đủ **trạng thái gán** và các quy tắc cắt tỉa để không gộp nhầm những nhánh còn khả năng cho lời giải khác nhau. Số lời giải hoặc đường đi có thể tăng theo hàm mũ; không thể mong một thuật toán liệt kê tất cả chạy nhanh như DFS tìm một đích.

### 7.3. DFS có giới hạn độ sâu

Đặt một ngưỡng `L` và không sinh trạng thái con khi đã ở mức `L`. Cách này tránh đi mãi xuống sâu nhưng phải phân biệt:

- **Tìm thấy đích**: thành công.
- **Không có lời giải trong phạm vi đã xét**: chưa chứng minh không có lời giải ở độ sâu lớn hơn.
- **Đụng giới hạn**: đã cắt một nhánh, có thể cần tăng `L`.

**Iterative deepening** lặp DLS với `L=0,1,2,\ldots` cho đến khi tìm thấy đích hoặc đạt tiêu chí dừng đã xác định. Khi triển khai trên đồ thị, phải cẩn thận với tập đã thăm và độ sâu còn lại: nếu một trạng thái được tới lần đầu qua đường dài hơn, việc cấm thăm lại có thể bỏ qua đường ngắn hơn trong cùng vòng giới hạn. Cách đơn giản là dùng tập trạng thái trên **đường đi hiện tại**, hoặc một cơ chế ghi nhận độ sâu tốt nhất/còn lại được phép, thay vì áp dụng vô điều kiện `discovered` của hàm tìm một đường đi.

## 8. Các lỗi thường gặp và cách kiểm tra

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Không đánh dấu trạng thái đã thăm trong đồ thị có chu trình | Lặp vô hạn hoặc xử lý lại nhiều lần | Dùng tập đã phát hiện/đã thăm với khóa trạng thái đúng |
| Nghĩ `stack` giống `queue` | Duyệt theo tầng thay vì chiều sâu | Dùng `append` và `pop()` ở cùng một đầu của danh sách |
| Đưa hàng xóm vào stack sai thứ tự | Thứ tự duyệt khác ví dụ mong muốn | Xác định quy tắc ưu tiên rồi đẩy theo thứ tự đảo ngược nếu cần |
| Chỉ lưu thứ tự thăm, coi đó là đường đi | Kết quả có các đỉnh không nằm trên lời giải | Lưu `parent` hoặc đường đi tương ứng cho mỗi trạng thái |
| Dùng DFS để tìm đường ngắn/đường rẻ nhất | Trả kết quả hợp lệ nhưng không tối ưu | Dùng BFS, Dijkstra/UCS hoặc A* theo loại chi phí |
| Đánh dấu hai trạng thái khác nhau là một | Bỏ sót lời giải | Xây dựng khóa trạng thái bao gồm thông tin ảnh hưởng tới tính hợp lệ |
| Dùng `visited` toàn cục khi cần liệt kê mọi đường đi | Mất các lời giải khác | Sử dụng visited theo nhánh và quy tắc quay lui phù hợp |
| Dùng đệ quy với đường đi rất sâu | Chạm giới hạn lời gọi, có thể lỗi runtime | Ưu tiên ngăn xếp tường minh hoặc giới hạn độ sâu |

**Checklist kiểm thử** cho một hàm DFS tìm đường đi:

1. Đích chính là trạng thái đầu: có trả về đường đi một nút không?
2. Đồ thị có nhánh cụt: thuật toán có quay lui và tiếp tục nhánh khác không?
3. Đồ thị có chu trình: có dừng không?
4. Đích không thể tới: có trả về không tìm thấy sau khi duyệt hết vùng có thể tới không?
5. Có nhiều đường tới cùng một đỉnh: đường truy vết có thật sự dùng các cạnh có trong đồ thị không?
6. Thứ tự hàng xóm thay đổi: kết quả có còn là một đường hợp lệ, dù có thể là đường khác không?
7. Có yêu cầu tối ưu hoặc giới hạn bộ nhớ/thời gian: DFS có còn là chiến lược phù hợp không?

## 9. Bài tập thực hành và tự đối chiếu

### Bài 1 — Mô phỏng ngăn xếp

Cho đồ thị có hướng:

```text
A -> [B, C]
B -> [D, E]
C -> [F]
D -> []
E -> [F]
F -> []
```

Chạy DFS từ A để tìm F. Giả sử hàng xóm được ưu tiên theo thứ tự trái sang phải, đánh dấu `discovered` khi đưa vào stack và chỉ kiểm tra đích khi lấy ra xử lý.

1. Viết thứ tự xử lý các đỉnh cho đến khi tìm thấy F.
2. Viết đường đi được trả về bằng cách truy vết `parent`.
3. Giải thích vì sao C không được xử lý trước F.

### Bài 2 — Thêm chu trình

Bổ sung cạnh `F → A` vào đồ thị của Bài 1. Nếu bắt đầu tại A và tìm đỉnh không tồn tại tên Z, thuật toán DFS có `discovered` sẽ dừng không? Nêu thứ tự xử lý các đỉnh trong trường hợp này.

### Bài 3 — Phân tích độ phức tạp

Một đồ thị có hướng biểu diễn bằng danh sách kề gồm 100 đỉnh và 250 cạnh, mọi đỉnh đều có thể tới từ đỉnh bắt đầu.

1. Hãy phát biểu độ phức tạp thời gian và bộ nhớ phụ trợ của phiên bản DFS dùng `discovered` khi thêm vào stack.
2. Vì sao không nên kết luận thời gian chạy bằng chính xác `100 + 250 = 350` phép toán?
3. Nếu đồ thị này được lưu bằng ma trận kề, thay đổi nào có thể xảy ra với cận thời gian?

### Bài 4 — Lựa chọn chiến lược

Với mỗi yêu cầu sau, chọn DFS, BFS hoặc một chiến lược phù hợp hơn và giải thích ngắn:

1. Tìm **bất kỳ đường đi nào** trong một mê cung nhỏ có số trạng thái hữu hạn.
2. Tìm đường đi có **ít cạnh nhất** trong đồ thị không trọng số.
3. Tìm đường đi có **tổng chi phí thấp nhất** trong đồ thị trọng số không âm.
4. Duyệt các nhánh gán biến trong một bài toán thỏa ràng buộc và quay lui khi vi phạm.

### Bài 5 — Kiểm chứng bằng mã

Thay `goal="F"` bằng `goal="Z"` trong hàm ở phần 4. Giữ nguyên đồ thị đã cho. Dự đoán:

- Hàm trả về đường đi nào?
- `visit_order` chứa các đỉnh theo thứ tự nào?
- Cần thay đổi gì nếu muốn liệt kê **tất cả đường đi đơn** từ A tới F?

<details>
<summary>Gợi ý đáp án để tự kiểm tra</summary>

**Bài 1:** (1) `A, B, D, E, F`. (2) `A → B → E → F`. (3) Ngăn xếp sau khi xử lý E là `[C, F]`; F ở đỉnh stack nên được lấy ra trước C và đồng thời là đích, vì vậy quá trình kết thúc.

**Bài 2:** Có, vì đồ thị hữu hạn và mỗi đỉnh được đưa vào ngăn xếp tối đa một lần. Khi đích Z không tồn tại, thứ tự xử lý là `A, B, D, E, F, C`; cạnh F → A không làm A được thêm lại.

**Bài 3:** (1) `O(V+E)` thời gian và `O(V)` bộ nhớ phụ trợ, theo giả định danh sách kề và đánh dấu khi phát hiện. (2) Đó là **cận tiệm cận**, phụ thuộc số thao tác cho từng đỉnh/cạnh, việc tra cứu tập, biểu diễn và thời điểm dừng; không phải số bước thực tế chính xác. (3) Việc quét hàng ma trận kề có thể dẫn tới `O(V^2)` thời gian.

**Bài 4:** (1) DFS là lựa chọn đơn giản nếu chỉ cần một đường và bộ nhớ phù hợp. (2) BFS. (3) Dijkstra/UCS với điều kiện chi phí thích hợp. (4) DFS kết hợp backtracking và cắt tỉa ràng buộc.

**Bài 5:** `path=None`, `visit_order=['A', 'B', 'D', 'E', 'F', 'C']`. Nếu muốn tất cả đường đi đơn, dùng cơ chế theo dõi các đỉnh trên **đường đi hiện tại**, loại chúng khi quay lui; tiếp tục tìm sau khi gặp F thay vì dừng ở lời giải đầu tiên. Cần quản lý trạng thái theo nhánh để không lặp chu trình và không bỏ sót các đường khác.

</details>

## Tổng kết

DFS khám phá **một nhánh đến sâu trước**, sau đó quay lui để thử các nhánh khác. Nó có thể được cài bằng đệ quy hoặc ngăn xếp LIFO; khi tìm kiếm trên đồ thị hữu hạn, đánh dấu trạng thái đã thăm giúp thuật toán tránh chu trình và dừng sau khi xử lý vùng truy cập được.

Trong biểu diễn **đồ thị bằng danh sách kề**, DFS có độ phức tạp `O(V+E)` về thời gian và `O(V)` về bộ nhớ phụ trợ. Trong phân tích **cây tìm kiếm** với hệ số phân nhánh `b` và độ sâu tối đa `m`, thời gian tệ nhất có thể tăng đến `O(b^m)`, còn frontier kiểu DFS thường tốn `O(bm)` bộ nhớ. Cần giữ rõ hai hệ quy chiếu khi phân tích thuật toán.

DFS phù hợp để tìm một lời giải hợp lệ, duyệt cấu trúc sâu, phát hiện các tính chất đồ thị và làm nền tảng cho backtracking. Nếu yêu cầu là **đường đi ngắn nhất hoặc chi phí tối thiểu**, hãy chọn chiến lược tìm kiếm đáp ứng trực tiếp tiêu chí tối ưu đó. Việc mô hình hóa đúng **trạng thái, quan hệ chuyển và điều kiện đích** luôn quan trọng hơn lựa chọn một cấu trúc dữ liệu đơn lẻ.
