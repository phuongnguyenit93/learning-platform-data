# Greedy best-first search và đánh đổi tốc độ với chất lượng nghiệm

## Mục tiêu học tập

Giả sử một hệ thống cần tìm đường đi qua mạng giao thông, lựa chọn chuỗi thao tác để hoàn thành công việc hoặc giải một bài toán trạng thái. Duyệt hết mọi nhánh có thể tốn rất nhiều thời gian. Nếu có một **ước lượng mức độ gần đích**, hệ thống có thể ưu tiên khám phá những trạng thái trông hứa hẹn nhất. Đó là ý tưởng của **Greedy Best-First Search (GBFS, tìm kiếm tốt nhất trước theo hướng tham lam)**.

Sau bài học, bạn có thể:

1. Mô hình hóa bài toán tìm kiếm bằng trạng thái, hành động, chi phí cạnh, điều kiện đích và hàm heuristic.
2. Giải thích vì sao GBFS ưu tiên **`h(n)`** và cách dùng hàng đợi ưu tiên để chọn trạng thái tiếp theo.
3. Tự mô phỏng từng bước một ví dụ GBFS, tính chi phí đường đi thực tế và nhận diện lời giải không tối ưu.
4. Phân biệt GBFS với BFS, Uniform-Cost Search (UCS), A* và hill climbing.
5. Phân tích các đánh đổi về tốc độ, bộ nhớ, tính đầy đủ và chất lượng nghiệm; đánh giá heuristic trên các tình huống chưa thấy.

Bài thuộc chương **Tìm kiếm heuristic** trong module **AI_MACHINE_LEARNING**. Việc lựa chọn thuật toán tìm kiếm là một phần của quá trình chuyển bài toán thực tế thành bài toán tìm kiếm hoặc suy luận. Khi heuristic được ước lượng từ dữ liệu, kiến thức về xây dựng đặc trưng, phân tích sai số và khả năng khái quát hóa cũng trở nên quan trọng.

## 1. Từ bài toán thực tế đến tìm kiếm có hướng dẫn

Một bài toán tìm kiếm đường đi thường được biểu diễn bằng:

| Thành phần | Ý nghĩa | Ví dụ về tìm đường |
| --- | --- | --- |
| Trạng thái `s` | Vị trí hoặc cấu hình hiện tại | Giao lộ đang đứng |
| Trạng thái đầu `s_0` | Điểm bắt đầu tìm kiếm | Kho hàng |
| Tập hành động `A(s)` | Những hành động được phép ở `s` | Đi qua một tuyến đường hợp lệ |
| Hàm chuyển `T(s,a)` | Trạng thái sau hành động | Giao lộ kế tiếp |
| Điều kiện đích | Cách nhận biết đã hoàn thành | Đến điểm nhận hàng |
| Chi phí `c(s,a,s')` | Giá phải trả cho một bước | Thời gian hoặc quãng đường đi |
| Heuristic `h(s)` | Ước lượng chi phí **còn lại** từ `s` tới đích | Quãng đường ước lượng từ giao lộ hiện tại |

Với một đường đi `P=(s_0,s_1,\ldots,s_k)`, tổng chi phí thực tế là:

\[
g(P)=\sum_{i=0}^{k-1}c(s_i,a_i,s_{i+1}).
\]

Trong thuật toán tìm kiếm, `g(n)` thường ký hiệu **chi phí đã đi từ trạng thái đầu tới nút tìm kiếm `n`**. Nếu nhiều đường dẫn đến cùng một trạng thái, giá trị `g` có thể khác nhau giữa các nút tìm kiếm đại diện cho trạng thái đó.

**Heuristic** `h(n)` là một phép ước lượng phần chi phí **từ nút `n` tới đích**; nó không tự động bao gồm chi phí đã đi. Chẳng hạn, khoảng cách đường thẳng từ một vị trí đến đích có thể là heuristic cho quãng đường còn lại, nhưng có thể thấp hơn quãng đường thực tế do đường vòng và chướng ngại.

Các heuristic hợp lý thường thỏa những nguyên tắc:

- Sử dụng **thông tin thực sự có tại thời điểm tìm kiếm**, không dùng lời giải đã biết sẵn trong tình huống triển khai.
- Có ý nghĩa nhất quán với mục tiêu: nếu tối thiểu hóa thời gian, dùng ước lượng thời gian hoặc quy đổi rõ ràng; không trộn điểm số và số phút khi chưa định nghĩa cách so sánh.
- Tính đủ nhanh so với chi phí mở rộng trạng thái; một heuristic rất tốn thời gian có thể làm thuật toán chậm dù giảm số đỉnh được xét.
- Phân biệt **ước lượng** với **bảo đảm**. Heuristic có sai số; việc nhỏ hơn giá trị thật có ý nghĩa với A*, nhưng không biến GBFS thành thuật toán tối ưu.

## 2. Greedy Best-First Search hoạt động như thế nào?

GBFS chọn trạng thái trên biên tìm kiếm (frontier) có **heuristic nhỏ nhất**:

\[
\boxed{f_{\mathrm{GBFS}}(n)=h(n)}.
\]

Ở đây, “best-first” nghĩa là chọn phần tử có **độ ưu tiên tốt nhất** trong những nút đã sinh nhưng chưa xử lý; “greedy” nghĩa là độ ưu tiên chỉ nhìn vào ước lượng **còn bao xa tới đích**, không cộng chi phí đã đi.

Trong bài toán tối thiểu hóa chi phí, nút có `h(n)` nhỏ hơn được ưu tiên. GBFS thường dùng **priority queue (hàng đợi ưu tiên)**, có thể triển khai bằng **min-heap**:

1. Đưa trạng thái đầu vào frontier với độ ưu tiên `h(s_0)`.
2. Lấy nút có `h` nhỏ nhất ra khỏi frontier.
3. Nếu đó là đích, dựng lại đường đi và trả về kết quả.
4. Nếu chưa là đích, sinh các trạng thái kề hợp lệ rồi thêm vào frontier với ưu tiên `h` tương ứng.
5. Lặp lại đến khi tìm thấy đích, frontier rỗng hoặc chạm giới hạn tính toán.

```mermaid
flowchart TD
    A["Bắt đầu: frontier chứa trạng thái đầu"] --> B{"Frontier còn nút?"}
    B -->|"Không"| F["Không tìm thấy đích trong phần đồ thị đã duyệt"]
    B -->|"Có"| C["Lấy nút có h nhỏ nhất"]
    C --> D{"Nút là đích?"}
    D -->|"Có"| G["Truy vết và trả đường đi"]
    D -->|"Không"| E["Sinh hàng xóm hợp lệ và thêm vào frontier"]
    E --> B
```

**Hai tập thường gặp:** `frontier` lưu các nút đã sinh nhưng chưa mở rộng; `closed` hoặc `explored` lưu các trạng thái đã mở rộng. Trên đồ thị có chu trình, việc tránh mở rộng lại những trạng thái đã xử lý giúp thuật toán dừng trong không gian trạng thái hữu hạn.

Một trạng thái có thể được phát hiện qua nhiều đường. Nếu mục tiêu là tái dựng **đường đi đã thực sự dẫn tới một phần tử frontier**, cần lưu thông tin cha đi kèm **từng nút tìm kiếm**, hoặc có chính sách cập nhật cha nhất quán. Không nên ghi đè `parent[state]` tùy tiện mỗi lần thấy lại một trạng thái: khi đó chuỗi cha có thể không tương ứng với chi phí của nút đã lấy ra.

### GBFS không phải hill climbing

Cả hai đều dùng ý tưởng ưu tiên đánh giá có vẻ tốt hơn, nhưng cơ chế khác nhau:

- **Hill climbing** chuyển từ **trạng thái hiện tại** sang một hàng xóm cải thiện và thường bỏ các nhánh khác. Nó có thể dừng ở cực trị cục bộ khi không còn hàng xóm tốt hơn.
- **GBFS** duy trì **frontier gồm các trạng thái ở nhiều nhánh**. Khi một nhánh cụt hoặc có heuristic xấu, nó vẫn có thể quay sang các nút chờ thuộc nhánh khác.

GBFS vẫn có thể bị heuristic dẫn vào vùng rất rộng hoặc đường đi đắt, nhưng việc giữ frontier làm cho cơ chế tìm kiếm khác với local search chỉ giữ một cấu hình hiện tại.

## 3. Ví dụ tính tay: chọn gần đích nhưng đường đi lại đắt

Giả sử đồ thị có hướng gồm bốn trạng thái **S, A, B, G**. S là điểm xuất phát; G là đích. Các cạnh và chi phí (đơn vị giả định) như sau:

```mermaid
flowchart LR
    S["S: h=4"] -->|"chi phí 9"| A["A: h=1"]
    S -->|"chi phí 1"| B["B: h=3"]
    A -->|"chi phí 1"| G["G: h=0"]
    B -->|"chi phí 3"| G
```

| Trạng thái | `h(n)` | Ý nghĩa |
| --- | ---: | --- |
| S | 4 | Ước lượng còn 4 đơn vị chi phí tới G |
| A | 1 | Có vẻ rất gần đích |
| B | 3 | Có vẻ xa đích hơn A |
| G | 0 | Đã đến đích |

Lưu ý: đây là ví dụ được thiết kế để làm rõ sự khác biệt giữa hai loại chi phí. Các số là **giả định học tập**, không phải dữ liệu giao thông.

### 3.1. Truy vết GBFS theo từng lần lấy nút khỏi frontier

Giả sử mọi lần lấy nút ra đều kiểm tra đích ngay sau đó và frontier ưu tiên `h` nhỏ nhất. Khi hai nút cùng `h`, chọn nút được thêm vào trước.

| Bước | Nút lấy ra | Chi phí đã đi tới nút `g` | Xử lý và frontier sau bước |
| --- | --- | ---: | --- |
| Khởi tạo | — | — | `[S:h4]` |
| 1 | S | 0 | Sinh A (`h=1,g=9`) và B (`h=3,g=1`). Frontier: `[A:h1, B:h3]` |
| 2 | A | 9 | Sinh G (`h=0,g=10`). Frontier: `[G:h0, B:h3]` |
| 3 | G | 10 | G là đích nên dừng; B còn chờ nhưng chưa được mở rộng |

GBFS trả về:

\[
\boxed{S\rightarrow A\rightarrow G,\qquad C_{\mathrm{GBFS}}=9+1=10}.
\]

Tuy nhiên, còn một đường khác:

\[
S\rightarrow B\rightarrow G,\qquad C=1+3=\boxed{4}.
\]

Vậy GBFS đã tìm thấy **lời giải hợp lệ** nhưng **không tối ưu về tổng chi phí**. Nguyên nhân: A có `h(A)=1` thấp hơn `h(B)=3`, nhưng để đi tới A đã mất tới 9 đơn vị, trong khi đi tới B chỉ mất 1.

### 3.2. Một chi tiết quan trọng: heuristic ở đây còn là *chính xác*

Gọi `h^\*(n)` là chi phí thật sự nhỏ nhất từ trạng thái `n` đến G. Trên đồ thị này:

\[
\begin{aligned}
h^\*(G)&=0,\\
h^\*(A)&=1,\\
h^\*(B)&=3,\\
h^\*(S)&=\min(9+1,\;1+3)=4.
\end{aligned}
\]

Do đó, `h(n)=h^\*(n)` ở **mọi trạng thái**. Heuristic này vừa là ước lượng đúng, vừa **admissible** (không đánh giá quá chi phí còn lại tối ưu), vừa **consistent** (với mọi cạnh `u\to v`, `h(u)\le c(u,v)+h(v)`).

**Vậy mà GBFS vẫn trả đường chi phí 10 thay vì 4.** Vấn đề không nằm ở một heuristic dự đoán sai; vấn đề là **GBFS cố ý bỏ qua `g(n)` khi xếp ưu tiên**. Điều này chứng minh rằng ngay cả heuristic lý tưởng cũng không tự khiến GBFS tối ưu tổng chi phí.

### 3.3. A* đưa ra quyết định khác

A* ưu tiên tổng chi phí đã đi và chi phí còn lại ước lượng:

\[
\boxed{f_{\mathrm{A^\*}}(n)=g(n)+h(n)}.
\]

Sau khi mở rộng S:

| Nút | `g(n)` | `h(n)` | `f_{\mathrm{A^\*}}(n)` |
| --- | ---: | ---: | ---: |
| A | 9 | 1 | 10 |
| B | 1 | 3 | **4** |

A* ưu tiên B, sau đó sinh G với `g(G)=4` và `h(G)=0`. Khi G được lấy ra khỏi frontier, A* trả lời giải có chi phí **4**. Trong bài toán đồ thị hữu hạn với chi phí cạnh không âm và heuristic consistent, cách thực thi A* graph search phù hợp có bảo đảm tìm đường tối ưu.

Trong cùng ví dụ:

- GBFS mở rộng **S, A, G** và trả chi phí **10**.
- A* mở rộng **S, B, G** và trả chi phí **4**.

Không thể từ ví dụ này kết luận GBFS luôn mở rộng ít nút hơn A*; hai thuật toán cùng lấy ra ba nút. Đánh đổi **tốc độ** và **chất lượng** phải được đo trên nhiều bài toán, không suy ra từ tên “greedy”.

## 4. Pseudocode và cài đặt Python

Một phiên bản đơn giản dành cho **đồ thị hữu hạn** có trọng số không âm:

```text
GREEDY_BEST_FIRST(start, goal):
    frontier = hàng_đợi_ưu_tiên((h(start), nút_bắt_đầu))
    closed = tập_rỗng

    trong khi frontier còn phần tử:
        node = lấy_nút_có_h_nhỏ_nhất(frontier)
        nếu trạng_thái(node) đã thuộc closed:
            bỏ qua node
        thêm trạng_thái(node) vào closed
        nếu node là đích:
            truy_vết_đường_đi_và_trả_kết_quả
        với mỗi hàng xóm hợp lệ:
            nếu hàng xóm chưa thuộc closed:
                đưa nút mới vào frontier với ưu tiên h(hàng_xóm)

    trả về không tìm thấy
```

Đoạn mã dưới đây lưu **nút cha trong từng phần tử được đưa vào heap**. Cách này giúp truy vết đúng đường đã chọn, ngay cả khi có nhiều đường khác nhau dẫn tới một trạng thái. Dùng bộ đếm để phá hòa khi các nút có cùng độ ưu tiên, tránh việc heap phải so sánh hai đối tượng nút.

```python
from dataclasses import dataclass
from heapq import heappop, heappush
from itertools import count
from math import isfinite


@dataclass
class SearchNode:
    state: str
    g: float
    parent: "SearchNode | None" = None


def greedy_best_first(
    graph: dict[str, list[tuple[str, float]]],
    heuristic: dict[str, float],
    start: str,
    goal: str,
) -> tuple[list[str] | None, float | None, list[str]]:
    """Trả (đường đi, tổng chi phí, thứ tự mở rộng).

    Ưu tiên chỉ theo h(state). Mỗi trạng thái được mở rộng nhiều nhất một lần.
    """
    if start not in heuristic:
        raise ValueError("Thiếu heuristic cho trạng thái đầu")

    sequence = count()
    first = SearchNode(state=start, g=0.0)
    frontier = [(heuristic[start], next(sequence), first)]
    closed: set[str] = set()
    expanded: list[str] = []

    while frontier:
        _, _, node = heappop(frontier)
        if node.state in closed:
            continue  # Một đường khác tới cùng trạng thái đã được xử lý.

        closed.add(node.state)
        expanded.append(node.state)

        if node.state == goal:
            reversed_path: list[str] = []
            current: SearchNode | None = node
            while current is not None:
                reversed_path.append(current.state)
                current = current.parent
            return list(reversed(reversed_path)), node.g, expanded

        for neighbor, cost in graph.get(node.state, []):
            if not isfinite(cost) or cost < 0:
                raise ValueError("Chi phí cạnh phải hữu hạn, không âm")
            if neighbor not in heuristic or not isfinite(heuristic[neighbor]):
                raise ValueError("Thiếu heuristic hữu hạn của hàng xóm")

            if neighbor not in closed:
                child = SearchNode(
                    state=neighbor,
                    g=node.g + cost,
                    parent=node,
                )
                heappush(
                    frontier,
                    (heuristic[neighbor], next(sequence), child),
                )

    return None, None, expanded


graph = {
    "S": [("A", 9), ("B", 1)],
    "A": [("G", 1)],
    "B": [("G", 3)],
    "G": [],
}
heuristic = {"S": 4, "A": 1, "B": 3, "G": 0}

path, cost, expanded = greedy_best_first(graph, heuristic, "S", "G")
print("Đường đi:", path)
print("Chi phí:", cost)
print("Thứ tự mở rộng:", expanded)
```

Kết quả mong đợi:

```text
Đường đi: ['S', 'A', 'G']
Chi phí: 10.0
Thứ tự mở rộng: ['S', 'A', 'G']
```

Lưu ý ba đặc điểm của đoạn mã:

1. **Ưu tiên heap chỉ bằng `heuristic[neighbor]`.** Biến `g` được cộng để trả chi phí và truy vết, không tham gia quyết định lấy nút nào trước. Nếu đổi thành `g+h`, đó là một chiến lược kiểu A*, đòi hỏi quy tắc cập nhật chi phí tốt hơn để bảo đảm tính tối ưu.
2. **Đánh dấu `closed` khi lấy nút ra để mở rộng**, không phải khi sinh. Nếu một trạng thái có nhiều nút tìm kiếm đại diện, chỉ nút đầu tiên được mở rộng; phần tử trùng về sau sẽ bị bỏ qua. Các nút cha tách biệt được lưu trong từng `SearchNode`, nên đường trả về khớp với chi phí của nút đích đã lấy ra.
3. **Tính đầy đủ có điều kiện**: với đồ thị hữu hạn, liệt kê hàng xóm đầy đủ và không dừng vì ngân sách, nếu đích có thể tới thì phiên bản này sẽ lấy được một nút đích. Nó không tối ưu tổng chi phí và có thể sinh nhiều phần tử heap trùng trạng thái.

### Các ca kiểm tra quan trọng

| Tình huống | Kết quả mong đợi |
| --- | --- |
| `start == goal` | Đường một trạng thái, chi phí 0 |
| Đồ thị có chu trình như `S→A→S` | Không mở rộng lại trạng thái đã `closed` |
| Đích không thể tới trong đồ thị hữu hạn | Trả `(None, None, expanded)` |
| Có nhiều đường đến cùng trạng thái | Truy vết đúng chuỗi cha của phần tử được lấy ra |
| Các nút có heuristic bằng nhau | Xử lý theo thứ tự thêm vào heap do `sequence` |
| Thiếu giá trị heuristic hoặc chi phí không hợp lệ ở cạnh đã duyệt | Báo lỗi, không âm thầm suy đoán |

Đoạn mã minh họa giả định các trạng thái là chuỗi dùng được làm khóa `dict` và `set`, graph nằm sẵn trong bộ nhớ, các cạnh có chi phí không âm. Trong hệ thống thực, hàm sinh hàng xóm có thể được tính theo yêu cầu, còn việc đọc heuristic có thể cần cache vì chi phí dự đoán cao.

## 5. Tính đầy đủ, tính tối ưu và độ phức tạp

### 5.1. Tính đầy đủ (completeness)

Một thuật toán **đầy đủ** nếu nó bảo đảm tìm ra một lời giải khi lời giải tồn tại, dưới những giả định đã nêu.

Với **đồ thị hữu hạn**, số trạng thái có thể tới là hữu hạn; dùng `closed` để mỗi trạng thái chỉ được mở rộng một lần và liệt kê đúng mọi cạnh, GBFS sẽ tiếp tục lấy nút tới khi gặp đích hoặc hết frontier. Vì thế, phiên bản graph search này **đầy đủ trong đồ thị hữu hạn** nếu không bị cắt bởi giới hạn tài nguyên.

Với **không gian trạng thái vô hạn**, GBFS nói chung **không bảo đảm đầy đủ**. Ví dụ, một nhánh vô hạn liên tục sinh trạng thái có `h=0`, trong khi một nhánh khác chứa đích nhưng bắt đầu từ nút có `h=1`. GBFS có thể mãi mở rộng nhánh `h=0` mà không chọn nhánh tới đích.

Nếu không có cơ chế nhận diện trạng thái lặp trên đồ thị có chu trình, thuật toán cũng có thể sinh và xử lý vô hạn các biến thể của cùng một đường đi. Tính đầy đủ phụ thuộc vào cách biểu diễn trạng thái và cách xử lý trùng lặp, không chỉ vào công thức `f(n)=h(n)`.

### 5.2. Tính tối ưu (optimality)

GBFS **không có bảo đảm tìm đường có tổng chi phí nhỏ nhất**, ngay cả khi heuristic admissible hoặc consistent. Mục 3 đã cho một phản ví dụ còn mạnh hơn: `h=h^\*` chính xác nhưng GBFS vẫn chọn đường chi phí 10 thay vì 4.

Heuristic chính xác về chi phí **từ trạng thái hiện tại tới đích** không thể thay thế thông tin về **chi phí đã bỏ ra để đến trạng thái hiện tại**. Đó chính là lý do `g(n)` có vai trò trong A*.

Không nên đánh giá một thuật toán chỉ bằng câu hỏi “có tìm thấy đích không?”. Với bài toán tối ưu, còn cần kiểm tra **chi phí lời giải**, tỷ lệ chênh với tối ưu (nếu biết), tính hợp lệ và thời gian chạy.

### 5.3. Độ phức tạp trong đồ thị hữu hạn

Gọi:

- `V`: số trạng thái có thể tới từ điểm đầu.
- `E`: số cạnh đi ra từ những trạng thái đó.
- `C_h`: chi phí tính một giá trị heuristic.

Với **phiên bản Python ở mục 4**, mỗi trạng thái được **mở rộng tối đa một lần**, nên có tối đa `O(V)` lần duyệt danh sách kề và `O(E)` lần sinh nút. Do heap có thể chứa nhiều nút đến cùng một trạng thái, số phần tử đẩy vào tối đa bậc `O(E+1)`.

Nếu `h` có sẵn trong bảng tra cứu `O(1)`, thời gian cận trên:

\[
\boxed{O\!\left(V+E+(E+1)\log(E+1)\right)}.
\]

Với heuristic cần tính thực sự, cộng thêm tổng chi phí đánh giá chúng; nếu mỗi nút được sinh cần `C_h` đơn vị thời gian, phần này có thể là `O((E+1)C_h)`. Nếu dùng cache cho heuristic theo trạng thái, có thể giảm số lần tính xuống mức liên quan tới `V`, đổi lại bộ nhớ cache.

**Bộ nhớ phụ trợ** của phiên bản lưu từng `SearchNode` và các phần tử heap có thể đạt `O(V+E)` trong trường hợp xấu nhất, chưa tính đồ thị đầu vào và bảng heuristic. Nếu dùng cấu trúc chỉ giữ một phần tử frontier cho mỗi trạng thái và quản lý khóa/cha đúng cách, có thể giảm không gian lưu frontier xuống `O(V)`, nhưng phải nêu rõ chính sách xử lý khi một trạng thái được phát hiện nhiều lần.

Trong **cây tìm kiếm không liệt kê sẵn**, hệ số phân nhánh `b` và độ sâu tối đa `m` có thể khiến số nút tăng theo `O(b^m)` trong trường hợp xấu nhất; frontier của best-first cũng có thể rất lớn. Do heuristic có thể dẫn lạc sang nhánh sâu, không được dùng độ sâu của lời giải nông nhất `d` để tự suy ra GBFS luôn có cận tốt như BFS hoặc A* theo `d`.

**Điều cần nhớ:** chi phí lý thuyết phụ thuộc vào **biểu diễn đồ thị, cấu trúc heap, chính sách chống trùng và chi phí tính heuristic**. Trong thực tế, nên đo số nút đã mở rộng, thời gian và bộ nhớ trên dữ liệu bài toán cụ thể.

## 6. So sánh GBFS với các chiến lược khác

| Thuật toán | Ưu tiên khám phá | Mục tiêu được trực tiếp phản ánh | Bảo đảm tối ưu thông thường |
| --- | --- | --- | --- |
| Breadth-First Search (BFS) | Độ sâu nhỏ nhất, theo từng tầng | Ít bước nhất | Có, theo số cạnh nếu chi phí mỗi cạnh bằng nhau và điều kiện tìm kiếm phù hợp |
| Uniform-Cost Search (UCS) | `g(n)` nhỏ nhất | Chi phí đường đi đã tích lũy | Có, với điều kiện chi phí phù hợp (chẳng hạn chi phí bước ít nhất một lượng dương trong không gian tổng quát) và triển khai đúng |
| **Greedy Best-First Search (GBFS)** | **`h(n)` nhỏ nhất** | Trạng thái trông gần đích nhất theo heuristic | **Không**, kể cả khi `h` chính xác |
| A* | `g(n)+h(n)` nhỏ nhất | Kết hợp chi phí đã đi và ước lượng còn lại | Có, dưới các điều kiện của heuristic, chi phí và cách xử lý trạng thái |
| Hill climbing | Hàng xóm cải thiện điểm của **trạng thái hiện tại** | Cải thiện cục bộ cấu hình | Không, thường dừng ở cực trị cục bộ |

### Nên chọn khi nào?

**Chọn GBFS** khi ưu tiên tìm **một đường đi hợp lệ tương đối nhanh** và có heuristic hữu ích, còn chi phí đường đi không phải yêu cầu tối ưu nghiêm ngặt. Ví dụ: điều hướng sơ bộ trong không gian trạng thái lớn, tìm đường ứng viên để tiếp tục cải thiện hoặc cung cấp lời giải khởi tạo cho thuật toán khác.

**Chọn BFS** khi cần số bước ít nhất trên đồ thị không trọng số/đơn vị chi phí và không gian tìm kiếm vừa phải. **Chọn UCS** khi cần chi phí nhỏ nhất nhưng không có heuristic hữu ích. **Chọn A*** khi cần lời giải chi phí tối ưu và có heuristic đáp ứng điều kiện bảo đảm, đồng thời tài nguyên đủ để mở rộng và lưu trữ trạng thái.

Điều kiện cần nói rõ cho **A* graph search sử dụng closed set không mở lại trạng thái** là heuristic **consistent** cùng các giả định chuẩn (chi phí cạnh không âm và xử lý đích đúng). Với heuristic chỉ **admissible nhưng có thể inconsistent**, thường phải hỗ trợ cập nhật giá `g` và **mở lại trạng thái** khi tìm được đường rẻ hơn, hoặc dùng quy trình tương đương, để giữ bảo đảm tối ưu.

Một số tài liệu nêu **weighted A*** với ưu tiên `f_w(n)=g(n)+w\,h(n)` khi `w>1`. Đây là một cách điều chỉnh trực tiếp sự đánh đổi giữa độ tham lam và chất lượng nghiệm, nhưng **không đồng nhất với GBFS** (GBFS bỏ hẳn `g`). Những giới hạn tỷ lệ chi phí của weighted A* chỉ áp dụng khi có đủ giả định về heuristic, chi phí và triển khai.

## 7. Đánh đổi giữa tốc độ và chất lượng nghiệm

### 7.1. Khi GBFS có thể tiết kiệm thời gian

Nếu heuristic thường **hướng tới các vùng thực sự có đường đến đích**, GBFS có thể mở rộng ít trạng thái hơn những phương pháp không dùng heuristic. Việc ưu tiên mạnh `h` hữu ích khi nhánh dẫn về đích nằm gần đỉnh bảng ưu tiên, đặc biệt lúc cần một lời giải ban đầu dưới giới hạn thời gian.

Tuy nhiên, **không có định lý chung** nói GBFS luôn nhanh hơn BFS, UCS hoặc A*. Heuristic kém có thể dồn thuật toán vào vô số trạng thái hấp dẫn nhưng không dẫn tới đích; tính heuristic quá đắt cũng có thể làm tăng thời gian thực, dù giảm số lần mở rộng.

### 7.2. Vì sao chất lượng nghiệm có thể giảm mạnh?

GBFS bỏ `g(n)`, nên một trạng thái “còn rất gần đích” vẫn được ưu tiên cho dù đường đi tới đó đã cực đắt. Trường hợp ở mục 3 có tỷ lệ:

\[
\text{Tỷ lệ chi phí}=
\frac{C_{\mathrm{GBFS}}}{C^\*}
=\frac{10}{4}=2{,}5,
\]

nghĩa là lời giải GBFS tốn **2,5 lần** chi phí tối ưu trong ví dụ.

Không tồn tại cận tỷ lệ hữu hạn tổng quát cho GBFS chỉ từ giả định heuristic admissible: có thể làm cạnh `S\to A` đắt tùy ý nhưng vẫn giữ `h(A)<h(B)`; GBFS tiếp tục ưu tiên A và có thể trả đường với tỷ lệ chi phí so với tối ưu ngày càng lớn.

### 7.3. Kết quả phụ thuộc vào thiết kế heuristic và cách phá hòa

Thứ tự mở rộng phụ thuộc vào:

- **Độ phân biệt của `h`**: nếu mọi trạng thái cùng `h=0`, GBFS mất tín hiệu dẫn đường; thứ tự lấy nút chủ yếu do cơ chế phá hòa.
- **Sai số của heuristic**: một heuristic đánh giá quá thấp các nhánh cụt có thể khiến thuật toán mất nhiều thời gian khám phá chúng.
- **Quy tắc phá hòa**: với các nút có `h` bằng nhau, chọn theo thứ tự sinh, theo `g` hoặc theo chiều sâu có thể cho kết quả khác nhau. Cần ghi lại quy ước để tái hiện thử nghiệm.
- **Đồ thị và cách chống trùng**: giữ nhiều nút đến cùng trạng thái có thể tăng bộ nhớ; đóng trạng thái từ quá sớm theo một đường có chi phí cao có thể dẫn tới đường trả về đắt hơn.
- **Giới hạn tài nguyên**: thuật toán bị dừng vì hết thời gian hoặc bộ nhớ có thể không tìm được đích, dù đích tồn tại.

Thiết kế heuristic cần được đo trên những trường hợp thực tế, không chỉ nhìn vào một ví dụ minh họa thuận lợi.

## 8. Thiết kế và kiểm tra heuristic trong dự án AI

### 8.1. Ví dụ với bài toán tìm đường trên lưới

Trong lưới hai chiều cho phép di chuyển **bốn hướng** (lên, xuống, trái, phải), mỗi bước có chi phí đúng bằng 1, heuristic **khoảng cách Manhattan** là:

\[
h(x,y)=|x-x_{\mathrm{goal}}|+|y-y_{\mathrm{goal}}|.
\]

Nó không tính chướng ngại, nên là **cận dưới** số bước còn lại trong giả định này. Ví dụ từ `(1,1)` tới `(4,3)`, ta có `h=|4-1|+|3-1|=5`. Chướng ngại có thể buộc đường thật đi vòng và tốn nhiều hơn 5 bước.

Nếu cho phép đi **chéo** với chi phí 1, Manhattan có thể **ước lượng quá** chi phí ngắn nhất (chẳng hạn từ `(0,0)` tới `(1,1)` có đường chéo chi phí 1 nhưng Manhattan bằng 2). Vì vậy không được tuyên bố heuristic admissible mà không nói rõ **hành động và chi phí bước**.

Với GBFS, admissibility không tạo bảo đảm tối ưu, nhưng định nghĩa heuristic phù hợp với chuyển động thật vẫn có thể giúp giảm số trạng thái cần xét.

### 8.2. Heuristic được học từ dữ liệu

Khi không có công thức hình học đơn giản, ta có thể học một mô hình ước lượng thời gian hoặc chi phí **còn lại** từ các đường đi lịch sử. Quy trình cần phân biệt:

1. **Dữ liệu đầu vào:** những đặc trưng có sẵn khi ra quyết định như tọa độ, loại địa hình, thời tiết dự báo, thời điểm và điều kiện di chuyển hiện tại.
2. **Nhãn mục tiêu:** chi phí còn lại thực tế của một đường đã đi hoặc ước lượng tối ưu có cơ sở. Chi phí một **đường đi lịch sử** không tự động là **chi phí tối ưu còn lại**; cần xác định đúng đại lượng muốn học.
3. **Huấn luyện và kiểm tra:** dùng các phép chia dữ liệu theo tuyến/địa bàn/thời gian khi phù hợp, tránh rò rỉ thông tin từ kết quả tương lai.
4. **Đánh giá sai số:** xem MAE/RMSE của ước lượng thời gian, sai số theo khu vực và nhóm khó, đồng thời đo **chất lượng đường đi thực tế** khi heuristic dẫn thuật toán.
5. **Theo dõi triển khai:** dữ liệu mới có thể khác lịch sử do đường đóng, quy định vận hành thay đổi hoặc tình trạng giao thông; cần kiểm tra lại độ chính xác của heuristic.

Một mô hình học máy có MAE thấp chưa chắc giúp GBFS trả đường đi tốt. Sai số ở **những nút cạnh tranh trên frontier** có thể quyết định thứ tự mở rộng, và sai lệch nhỏ gần một ngã rẽ quan trọng đôi khi ảnh hưởng lớn tới chất lượng lời giải.

**Lưu ý khi dùng heuristic học được với A*:** nếu cần bảo đảm tối ưu, chỉ “dự đoán khá chính xác” chưa đủ để khẳng định admissibility hoặc consistency. Phải có cơ sở bảo đảm toán học hoặc một cơ chế khác đáp ứng các điều kiện của thuật toán. Một dự đoán học từ dữ liệu có thể **vượt** chi phí tối ưu còn lại.

## 9. Đo lường đánh đổi một cách công bằng

Để chọn giữa GBFS và A*/UCS/BFS, nên đánh giá trên **một tập bài toán đại diện** với cùng cấu trúc dữ liệu và giới hạn tài nguyên. Với mỗi trường hợp, ghi:

| Chỉ số | Đo điều gì? | Cách diễn giải |
| --- | --- | --- |
| Tỷ lệ tìm thấy đích | Bao nhiêu bài được giải trong ngân sách | Phản ánh mức độ hoàn thành, có xét timeout |
| Số trạng thái mở rộng | Bao nhiêu trạng thái được lấy ra và phát triển hàng xóm | Ước lượng công việc duyệt đồ thị |
| Số nút sinh / phép tính `h` | Khối lượng công việc bổ sung | Heuristic đắt có thể chiếm nhiều thời gian |
| Thời gian thực tế | Thời gian từ lúc bắt đầu tới khi có kết quả | Nên đo trên cùng môi trường, nhiều lượt phù hợp |
| Bộ nhớ cực đại | Kích thước frontier, closed và các cấu trúc đi kèm | Quan trọng trong bài toán trạng thái lớn |
| Chi phí đường đi `C` | Chất lượng lời giải được trả về | Cần cùng đơn vị và điều kiện hợp lệ |
| Tỷ lệ `C/C^\*` | So sánh với chi phí tối ưu `C^\*` khi biết | Bằng 1 là tối ưu; lớn hơn 1 là đắt hơn |
| Độ lệch `(C-C^\*)/C^\*` | Tổn thất tương đối so với tối ưu | Chỉ dùng khi `C^\*>0` |

Nếu không biết `C^\*` cho bài toán lớn, có thể so sánh với **nghiệm tốt nhất đã được chứng minh**, **cận dưới** từ bộ giải, hoặc baseline mạnh; cần ghi rõ chỉ số có phải là tỷ lệ so với tối ưu thật hay không.

### Ví dụ ra quyết định

Giả sử hai thuật toán đều tìm được đường đi hợp lệ cho một lô bài toán:

- GBFS chạy trung vị 0,2 giây, chi phí đường trung vị 130 đơn vị.
- A* chạy trung vị 0,8 giây, chi phí đường trung vị 100 đơn vị.

Đây chỉ là số giả định để minh họa cách diễn giải. Nếu hệ thống cần **phản hồi rất nhanh** và chấp nhận chi phí đường tăng, GBFS có thể phù hợp. Nếu hệ thống phải tối thiểu hóa quãng đường hoặc chi phí vận hành, cần ưu tiên thuật toán có bảo đảm hoặc kết quả chất lượng hơn. Không thể so sánh **một số trung vị về thời gian** với **một số trung vị về chi phí** rồi kết luận phổ quát; còn cần tỷ lệ thất bại, chi phí ngoại lệ, phân phối các trường hợp khó và ngân sách xử lý.

Trong sản phẩm thật, có thể dùng **GBFS tìm lời giải ban đầu** để cung cấp phương án khả thi, sau đó tiếp tục đánh giá/cải thiện bằng một phương pháp khác nếu còn thời gian. Cần tránh gọi bước đó là bảo đảm tối ưu khi chưa có chứng minh.

## 10. Những lỗi và ngộ nhận thường gặp

**“Heuristic càng nhỏ thì đường đi từ đầu tới đích càng rẻ.”** Không nhất thiết. `h(n)` ước lượng phần **còn lại** từ `n` tới đích; `g(n)` có thể đã rất lớn. Ví dụ S–A–G và S–B–G đã chứng minh điều này.

**“Dùng heuristic admissible thì GBFS tối ưu.”** Sai. Admissibility có ý nghĩa khi chứng minh những tính chất của các chiến lược như A*; GBFS bỏ `g` nên không được bảo đảm tương tự.

**“Bỏ tập đã thăm luôn tiết kiệm bộ nhớ hơn.”** Có thể giảm bộ nhớ một phần nhưng lại sinh lại vô hạn hoặc quá nhiều trạng thái, đặc biệt trên đồ thị có chu trình. Cần thiết kế theo đặc tính của không gian trạng thái.

**“Thứ tự duyệt và đường đi trả về là một.”** Sai. Thứ tự mở rộng có thể gồm các trạng thái không nằm trên đường đi kết quả. Cần truy vết cha của **nút đích đã lấy ra**.

**“Lấy đích ngay lúc mới sinh sẽ luôn giống kiểm tra lúc lấy ra.”** Không nhất thiết. Một nút đích vừa sinh có thể được trả về trước khi xem các nút frontier khác; thay đổi thời điểm kiểm tra có thể thay đổi thứ tự xử lý và kết quả. Phải ghi rõ quy ước trong thực nghiệm.

**“GBFS là một dạng hill climbing.”** Cả hai dùng heuristic/đánh giá nhưng GBFS lưu frontier của nhiều nhánh còn hill climbing thường chỉ cập nhật cấu hình hiện tại. Không nên dùng lẫn tên hai thuật toán.

**“Số nút ít hơn luôn đồng nghĩa chạy nhanh hơn.”** Không nếu việc tính heuristic, sao chép trạng thái, cập nhật heap hoặc truy cập dữ liệu tốn nhiều thời gian. Hãy đo cả thời gian và bộ nhớ thực tế.

**“Heuristic học từ dữ liệu luôn đánh giá đúng trên bài mới.”** Sai. Cần kiểm tra ngoài mẫu, sai số theo từng loại trường hợp và độ lệch phân phối sau triển khai.

## 11. Bài tập tự luyện

### Bài 1 — Truy vết GBFS và A*

Cho đồ thị có hướng:

```text
S -> A (9), B (1)
A -> G (1)
B -> G (3)
G -> không có cạnh đi ra

h(S)=4, h(A)=1, h(B)=3, h(G)=0
```

1. Ghi frontier, thứ tự mở rộng và đường đi của GBFS.
2. Tính chi phí đường đi được GBFS trả về.
3. Ghi các giá trị `f=g+h` ở A, B sau khi mở rộng S trong A*; cho biết A* sẽ chọn trạng thái nào.
4. Heuristic này có phải `h^\*` chính xác không? Vì sao GBFS vẫn không tối ưu?

### Bài 2 — Heuristic bằng nhau và phá hòa

Giả sử S có hai hàng xóm X và Y với `h(X)=h(Y)=2`; cả hai đều có đường đến G. Nếu cài heap có thứ tự phá hòa **vào trước, lấy trước**, hãy mô tả điều gì có thể xảy ra khi đổi thứ tự danh sách kề từ `[X,Y]` thành `[Y,X]`. Có thể kết luận GBFS luôn trả về cùng đường đi không?

### Bài 3 — Tính đầy đủ

Một cây tìm kiếm vô hạn có hai nhánh xuất phát từ S. Nhánh trái liên tục sinh ra nút con có `h=0` và không chứa đích; nhánh phải có `h=1` ở trạng thái đầu nhánh và dẫn tới đích sau vài bước. GBFS sẽ diễn biến ra sao nếu không có giới hạn độ sâu? Tại sao trường hợp này không mâu thuẫn với tính đầy đủ trên đồ thị **hữu hạn**?

### Bài 4 — Chọn chiến lược

Với mỗi yêu cầu, hãy chọn một thuật toán và nêu lý do:

1. Tìm đường có **ít cạnh nhất** trên đồ thị không trọng số.
2. Tìm đường có **chi phí thấp nhất** với các cạnh chi phí dương, nhưng không có heuristic.
3. Tìm một đường **bất kỳ** đến đích trong bài toán lớn, ưu tiên phản hồi sớm và chấp nhận lời giải không tối ưu.
4. Tìm đường chi phí thấp nhất với heuristic consistent, có đủ tài nguyên để tìm kiếm.

### Bài 5 — Đánh giá heuristic học từ dữ liệu

Nhóm A huấn luyện mô hình dự đoán chi phí còn lại bằng các cặp đặc trưng–nhãn từ tuyến đường lịch sử. Kết quả MAE thấp trên tập huấn luyện. Nhóm kết luận rằng GBFS dùng mô hình này sẽ luôn cho đường đi ngắn và A* sẽ luôn giữ tính tối ưu.

Hãy chỉ ra **ít nhất ba điểm chưa được chứng minh** và đề xuất các phép kiểm tra phù hợp.

### Bài 6 — Phân tích mã Python

Sửa ví dụ ở mục 4 để:

1. Đổi `start="G"`, `goal="G"`; dự đoán kết quả.
2. Đổi `goal="Z"` nhưng không thêm cạnh tới Z; dự đoán kết quả tìm kiếm.
3. Tạo thêm một cạnh từ B về S để tạo chu trình; giải thích vai trò của `closed`.
4. Nêu lý do vì sao không thể biến chương trình thành A* tối ưu chỉ bằng cách thay khóa heap thành `g+h` nhưng giữ nguyên mọi xử lý trùng trạng thái.

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1:** GBFS mở rộng `S, A, G`, trả `S→A→G` với chi phí `9+1=10`. A* có `f(A)=9+1=10` và `f(B)=1+3=4`, nên ưu tiên B; lời giải tối ưu là `S→B→G` với chi phí 4. Heuristic bằng `h^\*` ở cả bốn trạng thái, nhưng GBFS không cộng chi phí đã đi `g`.

**Bài 2:** Khi hai nút có cùng `h`, nút được đưa vào heap trước được lấy ra trước theo quy ước đã cho. Đổi thứ tự hàng xóm có thể đổi thứ tự khám phá và đường đi đầu tiên tới đích. Không có bảo đảm đường trả về giống nhau nếu chỉ dựa vào `h`.

**Bài 3:** GBFS có thể liên tục chọn nút mới trên nhánh trái do `h=0` luôn ưu tiên hơn nút đầu nhánh phải có `h=1`; nó có thể không bao giờ tìm được đích. Trong đồ thị hữu hạn, với việc đánh dấu đã mở rộng và frontier hợp lệ, số trạng thái khác nhau là hữu hạn nên nhánh không có đích không thể kéo dài vô hạn bằng các trạng thái chưa xử lý.

**Bài 4:** (1) BFS; (2) UCS; (3) GBFS nếu có heuristic hữu ích, hoặc tìm kiếm khác phù hợp ngân sách; (4) A* graph search với cách xử lý trạng thái và các điều kiện tối ưu tương ứng.

**Bài 5:** MAE thấp ở tập huấn luyện không chứng minh khái quát tốt; cần đo trên dữ liệu chưa thấy. Chi phí tuyến lịch sử không nhất thiết là **chi phí tối ưu còn lại**; phải kiểm tra định nghĩa nhãn. MAE tốt không bảo đảm GBFS trả đường tối ưu vì GBFS bỏ `g`; cần đo chi phí đường thật, thời gian, số nút mở rộng và tỷ lệ thất bại. Với A*, dự đoán học từ dữ liệu chưa bảo đảm admissible/consistent; nếu cần tính tối ưu, phải chứng minh các tính chất phù hợp hoặc dùng phương pháp có bảo đảm khác.

**Bài 6:** (1) `path=['G']`, chi phí 0, thứ tự mở rộng `['G']`. (2) Trả `(None, None, ['S', 'A', 'G', 'B'])` theo thứ tự ưu tiên của ví dụ; Z không thể tới. (3) `closed` ngăn mở rộng lại S, tránh lặp vô hạn theo chu trình. (4) A* cần quản lý **chi phí tốt nhất đến mỗi trạng thái** và cập nhật/mở lại trạng thái khi cần; closed theo lần gặp đầu mà không cân nhắc `g` có thể khóa một đường đắt, đặc biệt với heuristic inconsistent.

</details>

## Tổng kết

**Greedy Best-First Search** mở rộng nút có `h(n)` nhỏ nhất trong frontier. Cơ chế tham lam này có thể nhanh chóng tìm một lời giải khi heuristic dẫn đường tốt, nhưng **không bảo đảm chi phí tối ưu** vì bỏ qua `g(n)`. Phản ví dụ ngay cả với heuristic chính xác `h=h^\*` cho thấy lựa chọn “trông gần đích” có thể dẫn tới đường đi đắt.

Khi thiết kế một hệ thống tìm kiếm thực tế, cần đo cả **tỷ lệ tìm thấy lời giải, thời gian, số nút mở rộng, bộ nhớ, chi phí lời giải và chất lượng heuristic**. Nếu chi phí tối ưu là yêu cầu bắt buộc, hãy chọn chiến lược có điều kiện bảo đảm phù hợp; nếu ưu tiên phản hồi nhanh và chấp nhận kết quả chưa tối ưu, GBFS có thể là phương án hữu ích trong phạm vi tài nguyên và độ tin cậy của heuristic đã kiểm chứng.
