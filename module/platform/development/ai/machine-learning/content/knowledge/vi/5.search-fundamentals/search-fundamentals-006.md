# Tìm kiếm giới hạn độ sâu và iterative deepening

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Mô hình hóa một vấn đề thành **không gian trạng thái**, trạng thái ban đầu, phép chuyển trạng thái và điều kiện đích trước khi chọn thuật toán tìm kiếm.
2. Giải thích **Depth-Limited Search (DLS, tìm kiếm giới hạn độ sâu)** và **Iterative Deepening Depth-First Search (IDDFS, tìm kiếm sâu dần)**; phân biệt hai thuật toán với DFS và BFS.
3. Phân biệt ba kết quả **FOUND**, **CUTOFF** và **FAILURE**, đặc biệt khi chưa tìm thấy đích ở giới hạn hiện tại.
4. Tự cài đặt DLS và IDDFS trên một đồ thị hữu hạn, kiểm soát chu trình, đọc đường đi trả về và kiểm tra số lượt xét nút.
5. Phân tích tính đầy đủ, tính tối ưu theo **số bước**, thời gian, bộ nhớ và ảnh hưởng của thứ tự sinh nút.
6. Chọn phương pháp tìm kiếm phù hợp cho bài toán thực tế và hiểu khi nào cần chuyển sang tìm kiếm theo chi phí hoặc thuật toán có heuristic.

Bài thuộc chương **Tìm kiếm cơ bản** trong module **AI_MACHINE_LEARNING**. Một mục tiêu của module là chuyển vấn đề thực tế thành bài toán **tìm kiếm, suy luận hoặc học máy**. DLS và IDDFS giải bài toán tìm kiếm bằng cách khám phá trạng thái theo quy tắc cho trước; chúng **không cần dữ liệu huấn luyện**. Khi đánh giá giải pháp, ta vẫn áp dụng tư duy so sánh baseline, đo chi phí, kiểm tra trường hợp lỗi và khả năng hoạt động trên nhiều đầu vào khác nhau.

## 1. Đặt đúng bài toán tìm kiếm

Trước khi viết thuật toán, cần xác định năm thành phần:

| Thành phần | Câu hỏi cần trả lời | Ví dụ lộ trình học |
|---|---|---|
| **Trạng thái** | Điều gì mô tả đầy đủ tình huống hiện tại? | Tập các bài học đã hoàn thành |
| **Trạng thái đầu** | Hệ thống bắt đầu từ đâu? | Người học chưa hoàn thành bài nào |
| **Hành động / chuyển trạng thái** | Có thể làm gì tiếp theo và khi nào hợp lệ? | Hoàn thành một bài đã đủ điều kiện tiên quyết |
| **Kiểm tra đích** | Khi nào bài toán được giải quyết? | Đã hoàn thành bài mục tiêu |
| **Chi phí hoặc tiêu chuẩn tối ưu** | Muốn ít bước nhất, ít giờ nhất hay chỉ cần một lời giải? | Ít số bài bổ sung, hoặc ít tổng giờ học |

Ta có thể xem không gian tìm kiếm là một đồ thị \(G=(V,E)\), trong đó mỗi đỉnh là một trạng thái và mỗi cạnh là một hành động chuyển trạng thái. Khi tìm đường từ trạng thái \(s\) đến một trạng thái thỏa điều kiện đích, thuật toán duyệt những đường đi ứng viên.

**Độ sâu (depth)** của một nút trong **cây tìm kiếm** là số cạnh từ nút gốc đến nút đó: gốc ở độ sâu 0, con trực tiếp ở độ sâu 1. Cùng một **trạng thái đồ thị** có thể xuất hiện tại nhiều nút của cây tìm kiếm nếu có nhiều đường đi dẫn tới nó; vì vậy “nút tìm kiếm” và “trạng thái” không luôn đồng nghĩa.

Để học cơ chế DLS/IDDFS, ta dùng ví dụ đồ thị đơn giản trong các phần tiếp theo. Khi mô hình hóa điều kiện tiên quyết thật, cần lưu ý: nếu bài `ML` yêu cầu **cả Python và Toán**, việc dùng một đỉnh “ML” và một cạnh nối từ “Python” đến “ML” chưa biểu diễn đúng điều kiện **AND**. Một cách chính xác hơn là dùng trạng thái dạng tập những bài đã hoàn thành; hành động học `ML` chỉ hợp lệ khi cả hai điều kiện đều thỏa.

## 2. Từ DFS và BFS đến giới hạn độ sâu

Hai cách duyệt phổ biến:

- **Depth-First Search (DFS, tìm kiếm theo chiều sâu):** khám phá sâu theo một nhánh trước, sau đó quay lui để thử nhánh khác. Có thể dùng ngăn xếp hoặc đệ quy.
- **Breadth-First Search (BFS, tìm kiếm theo chiều rộng):** khám phá các nút theo từng mức độ sâu 0, 1, 2, ... bằng hàng đợi.

Với cây có nhiều nhánh, DFS thường giữ ít trạng thái trên đường đang xét hơn BFS. Nhưng DFS **không có giới hạn độ sâu** có thể đi mãi trên một nhánh vô hạn và không quay lại để khám phá một đích nông ở nhánh khác. BFS thường tìm đích có độ sâu nhỏ nhất trước khi đến các mức sâu hơn, nhưng cần nhiều bộ nhớ cho các nút chờ xét ở biên tìm kiếm.

**DLS** và **IDDFS** khai thác ưu điểm của DFS và bổ sung cách kiểm soát độ sâu:

| Phương pháp | Cách duyệt | Điểm cần lưu ý |
|---|---|---|
| DFS | Xuống sâu trước, không đặt độ sâu tối đa | Có thể lạc vào nhánh rất sâu; không đảm bảo đường ít cạnh nhất |
| BFS | Duyệt theo từng mức | Với chi phí cạnh bằng nhau, tìm được đường ít cạnh nhất; frontier có thể lớn |
| **DLS** | DFS nhưng không đi sâu hơn mức \(\ell\) | Tiết kiệm bộ nhớ; có thể bỏ lỡ đích nằm sâu hơn giới hạn |
| **IDDFS** | Chạy DLS nhiều lần với giới hạn tăng dần: 0, 1, 2, ... | Thường đạt đường ít cạnh nhất mà chỉ cần bộ nhớ kiểu DFS |

Tên **iterative deepening** có nghĩa là **tăng dần giới hạn độ sâu**, không phải huấn luyện mô hình qua nhiều epoch và cũng không phải tự động tìm đường có tổng chi phí thấp nhất.

## 3. DLS: tìm kiếm theo chiều sâu với ngưỡng \(\ell\)

**Depth-Limited Search** chạy tương tự DFS nhưng chỉ khám phá đến độ sâu tối đa \(\ell\). Nếu một nút đang ở độ sâu \(\ell\), thuật toán:

1. **Kiểm tra đích trước**; nếu chính nút đó là đích thì tìm thấy lời giải.
2. Nếu chưa phải đích, **không đi sang các nút con sâu hơn**.
3. Báo rằng việc xét nhánh đã bị giới hạn, nếu vẫn còn bước đi hợp lệ chưa khám phá dưới mức sâu hơn.

Quy ước trong bài:

- `FOUND`: đã tìm thấy đích; có thể trả về đường đi.
- `CUTOFF`: chưa thấy đích nhưng **ít nhất một nhánh bị chặn do giới hạn độ sâu**. Kết quả này chỉ nói tìm kiếm chưa đủ sâu để kết luận; **không khẳng định** có đích sâu hơn.
- `FAILURE`: đã khám phá hết các nhánh hợp lệ trong phạm vi mô hình và quy tắc tránh chu trình, không tìm thấy đích **và không còn nhánh nào bị cắt bởi giới hạn**.

Đây là sự khác biệt quan trọng giữa `CUTOFF` và `FAILURE`. Nếu giới hạn đang là 2 và có thể đi thêm một cạnh để kiểm tra trạng thái sâu 3, việc chưa thấy đích là **CUTOFF**, chưa phải bằng chứng rằng đích không tồn tại.

### 3.1. Giới hạn được tính từ gốc

Giả sử \(\ell=2\):

~~~text
S                 depth 0  ← có kiểm tra đích
├── A              depth 1  ← có kiểm tra đích
│   └── C          depth 2  ← có kiểm tra đích, không mở rộng xuống depth 3
└── B              depth 1
    └── D          depth 2
~~~

Giới hạn \(\ell=0\) **vẫn kiểm tra trạng thái gốc**. Nếu gốc đã là đích, DLS phải trả `FOUND`, kể cả không được mở rộng cạnh nào.

### 3.2. Cắt do giới hạn khác với nhánh cụt

Hai trường hợp tại độ sâu \(\ell\):

- Nút `C` có ít nhất một chuyển trạng thái hợp lệ sang trạng thái chưa nằm trên đường hiện tại: **CUTOFF** vì cần thử sâu hơn.
- Nút `D` không có bước đi hợp lệ nào khác: **FAILURE** cho nhánh này, vì dù tăng \(\ell\), nhánh vẫn không kéo dài được.

Một số trình bày DLS giản lược trả `CUTOFF` ngay khi chạm giới hạn, kể cả tại nút lá. Cách đó vẫn có thể mô tả giới hạn nhưng sẽ khó nhận ra lúc toàn bộ đồ thị hữu hạn đã được khám phá. Trong phần cài đặt dưới đây, ta chỉ báo `CUTOFF` nếu tồn tại **một bước đi hợp lệ** nằm ngoài giới hạn hiện tại.

## 4. Ví dụ đồ thị xuyên suốt

Xét đồ thị trạng thái hữu hạn với đỉnh bắt đầu `S` và đích `G`:

~~~mermaid
flowchart TD
    S((S)) --> A((A))
    S --> B((B))
    A --> C((C))
    A --> D((D))
    B --> E((E))
    B --> F((F))
    C --> G(((G)))
    E --> G
~~~

Danh sách kề xác định **thứ tự khám phá từ trái sang phải**:

~~~python
graph = {
    "S": ["A", "B"],
    "A": ["C", "D"],
    "B": ["E", "F"],
    "C": ["G"],
    "D": [],
    "E": ["G"],
    "F": [],
    "G": [],
}

start, goal = "S", "G"
~~~

Có hai đường đi từ `S` đến `G`:

\[
S\rightarrow A\rightarrow C\rightarrow G
\quad\text{và}\quad
S\rightarrow B\rightarrow E\rightarrow G.
\]

Cả hai đều dài **3 cạnh**. Với thứ tự kề trên, nhánh qua `A` được thử trước, nên khi tìm thấy đích lần đầu, đường đi trả về thường là `S → A → C → G`.

### 4.1. DLS với các giới hạn khác nhau

| Giới hạn \(\ell\) | Thứ tự xét nút (theo DFS) | Kết quả |
|---:|---|---|
| 0 | `S` | `CUTOFF`: còn bước từ S sang A/B |
| 1 | `S, A, B` | `CUTOFF`: có nút ở mức 2 chưa khám phá |
| 2 | `S, A, C, D, B, E, F` | `CUTOFF`: từ C/E còn có thể đi đến G |
| 3 | `S, A, C, G` | `FOUND`: đường đi `S → A → C → G` |

Khi \(\ell=2\), `G` **không được kiểm tra** vì nằm ở độ sâu 3. Khi \(\ell=3\), kiểm tra `G` **trước** điều kiện cắt sẽ tìm ra lời giải. Trong bảng, “số nút xét” sẽ tính mỗi lần hàm duyệt được gọi, không phải số trạng thái duy nhất của đồ thị qua mọi lần chạy.

## 5. Cài đặt DLS bằng Python

Một bản cài đặt có thể kiểm tra được cần:

1. Theo dõi độ sâu hiện tại và giới hạn tối đa.
2. Kiểm tra đích tại mỗi lần thăm.
3. Phân biệt `FOUND`, `CUTOFF` và `FAILURE`.
4. Tránh lặp một trạng thái **trên đường đi hiện tại** để không đi vòng quanh chu trình.
5. Trả lại đường đi và số lượt thăm để kiểm thử, so sánh phương án.

### 5.1. Mã DLS hoàn chỉnh

~~~python
FOUND = "FOUND"
CUTOFF = "CUTOFF"
FAILURE = "FAILURE"


def depth_limited_search(graph, start, goal, limit):
    """DLS trên đồ thị hữu hạn biểu diễn bằng danh sách kề.

    Trả (status, path_or_none, visits).
    visits là số lần xét nút, tính cả lần xét cùng trạng thái
    qua các đường khác nhau; không phải số trạng thái phân biệt.
    """
    if limit < 0:
        raise ValueError("limit phải không âm")

    path = [start]
    on_path = {start}
    visits = 0

    def visit(node, depth):
        nonlocal visits
        visits += 1

        # Phải xét đích trước khi áp dụng giới hạn.
        if node == goal:
            return FOUND

        # Ở giới hạn: chỉ báo CUTOFF nếu còn bước đi hợp lệ.
        if depth == limit:
            has_deeper_move = any(
                nxt not in on_path
                for nxt in graph.get(node, [])
            )
            return CUTOFF if has_deeper_move else FAILURE

        saw_cutoff = False
        for nxt in graph.get(node, []):
            if nxt in on_path:
                # Tránh chu trình trên đường đang duyệt.
                continue

            path.append(nxt)
            on_path.add(nxt)
            status = visit(nxt, depth + 1)

            if status == FOUND:
                # Giữ nguyên đường đi từ gốc đến đích.
                return FOUND

            on_path.remove(nxt)
            path.pop()
            if status == CUTOFF:
                saw_cutoff = True

        return CUTOFF if saw_cutoff else FAILURE

    status = visit(start, 0)
    result_path = path.copy() if status == FOUND else None
    return status, result_path, visits
~~~

### 5.2. Gọi hàm và đọc kết quả

~~~python
for limit in range(4):
    status, path, visits = depth_limited_search(
        graph, start="S", goal="G", limit=limit
    )
    print(limit, status, path, visits)

# 0 CUTOFF None 1
# 1 CUTOFF None 3
# 2 CUTOFF None 7
# 3 FOUND ['S', 'A', 'C', 'G'] 4
~~~

Giải thích mã:

- `path` là đường đi đang thử; `on_path` là tập trạng thái **trên đúng đường đang thử**. Sau khi quay lui từ một nhánh không thành công, cả hai được hoàn tác.
- Nếu dùng một tập `visited` **toàn cục** và giữ trạng thái đó xuyên suốt các lần chạy DLS, ta có thể loại bỏ nhầm những đường đi phải xét lại ở giới hạn mới. Trong đồ thị có nhiều đường cùng đến một trạng thái ở độ sâu khác nhau, đánh dấu toàn cục quá đơn giản còn có thể bỏ qua đường hợp lệ ngắn hơn.
- `graph.get(node, [])` coi trạng thái không có trong danh sách kề là nút lá; với hệ thống thật cần phân biệt “nút lá hợp lệ” và “dữ liệu đồ thị bị thiếu” trong bước kiểm tra đầu vào.
- `visits` tính **lượt xét nút**; nếu đồ thị có nhiều đường đến cùng một trạng thái, trạng thái đó có thể được xét nhiều lần.

Kiểu cài đặt này giả định **trạng thái có thể hash** để lưu trong `set`, việc kiểm tra đích bằng phép bằng phù hợp với định nghĩa trạng thái, và việc sinh láng giềng không thay đổi giữa các lần duyệt. Với trạng thái có thêm thời gian, năng lượng, tập bài đã học hoặc điều kiện khác, những thông tin ảnh hưởng bước đi tương lai phải được đưa vào **biểu diễn trạng thái**, tránh coi hai tình huống khác nhau là một.

### 5.3. Kiểm tra các trường hợp biên

~~~python
# Gốc đã là đích.
assert depth_limited_search(graph, "S", "S", 0) == (
    FOUND, ["S"], 1
)

# Đích không có trong đồ thị; giới hạn đủ lớn để khám phá hết
# các đường đơn hợp lệ, nên trả FAILURE.
status, path, _ = depth_limited_search(
    graph, "S", "NOT_IN_GRAPH", limit=10
)
assert status == FAILURE and path is None

# Thêm chu trình: A -> S. Tránh lặp S trên đường S -> A.
graph_with_cycle = {
    **graph,
    "A": ["S", "C", "D"],
}
status, path, _ = depth_limited_search(
    graph_with_cycle, "S", "G", limit=3
)
assert status == FOUND
assert path == ["S", "A", "C", "G"]
~~~

Đối với đồ thị rất sâu, đệ quy Python có giới hạn ngăn xếp và có thể phát sinh `RecursionError`. Khi triển khai ở quy mô lớn, có thể thay bằng ngăn xếp tường minh và kiểm soát tài nguyên; việc chỉ tăng giới hạn đệ quy không phải cách sửa tổng quát.

## 6. IDDFS: tăng giới hạn từng bước

**Iterative Deepening Depth-First Search (IDDFS)** gọi lại DLS với các giới hạn:

\[
\ell = 0,1,2,3,\ldots
\]

cho đến khi thấy đích. Ý tưởng:

~~~text
IDDFS(start, goal):
    limit = 0
    lặp:
        result = DLS(start, goal, limit)
        nếu result == FOUND: trả đường đi
        nếu result == FAILURE: kết luận không có đường đi
        nếu result == CUTOFF: tăng limit lên 1 và thử lại
~~~

Không **tiếp tục** DFS từ lần trước theo đúng nghĩa giữ nguyên ngăn xếp. IDDFS **khởi động lại DLS từ gốc** ở mỗi giới hạn, nên các nút nông bị duyệt lại. Sự đánh đổi này thường chấp nhận được trong cây có hệ số phân nhánh lớn hơn 1 vì số nút ở tầng sâu áp đảo số nút ở tầng nông.

### 6.1. Cài đặt IDDFS sử dụng DLS

~~~python
def iterative_deepening_search(
    graph, start, goal, max_depth=None
):
    """Trả (status, path, depth_used, total_visits).

    max_depth=None: tiếp tục tăng giới hạn đến FOUND/FAILURE.
    max_depth=k: chỉ chạy các giới hạn từ 0 đến k.
    """
    if max_depth is not None and max_depth < 0:
        raise ValueError("max_depth phải không âm hoặc None")

    total_visits = 0
    depth = 0

    while max_depth is None or depth <= max_depth:
        status, path, visits = depth_limited_search(
            graph, start, goal, limit=depth
        )
        total_visits += visits

        if status == FOUND:
            return FOUND, path, depth, total_visits
        if status == FAILURE:
            # Không còn nhánh bị cắt: đã hết khả năng tìm đích.
            return FAILURE, None, depth, total_visits

        depth += 1

    # Đã dừng theo ngân sách max_depth, không được nói FAILURE.
    return CUTOFF, None, max_depth, total_visits
~~~

Ví dụ:

~~~python
status, path, depth, total_visits = iterative_deepening_search(
    graph, "S", "G"
)
print(status)        # FOUND
print(path)          # ['S', 'A', 'C', 'G']
print(depth)         # 3
print(total_visits)  # 15 = 1 + 3 + 7 + 4

limited_result = iterative_deepening_search(
    graph, "S", "G", max_depth=2
)
print(limited_result)
# ('CUTOFF', None, 2, 11)
~~~

`total_visits=15` ở lần chạy tìm thành công gồm các lượt:

- Giới hạn 0: xét 1 nút.
- Giới hạn 1: xét 3 nút.
- Giới hạn 2: xét 7 nút.
- Giới hạn 3: xét 4 nút rồi gặp đích, dừng sớm.

Nếu đặt `max_depth=2`, thuật toán chưa thể kiểm tra `G` nên trả `CUTOFF`; **không được diễn giải là “không có đường tới G”**.

### 6.2. Vì sao phải giữ ba trạng thái kết quả?

Ví dụ một đồ thị chỉ có đỉnh `S`, không có cạnh, và cần tìm đỉnh `G`:

~~~python
isolated = {"S": []}

print(iterative_deepening_search(isolated, "S", "G"))
# ('FAILURE', None, 0, 1)
~~~

Sau lần chạy độ sâu 0, thuật toán nhận `FAILURE` vì **không có bước đi nào**. Không cần thử các giới hạn lớn hơn.

Ngược lại, nếu có cạnh `S → A` mà giới hạn đang là 0, cần trả `CUTOFF` vì còn một nhánh có thể thử ở độ sâu 1. Phân biệt hai trường hợp giúp IDDFS kết thúc được trên **đồ thị hữu hạn không có lời giải**, miễn là quy tắc kiểm soát chu trình và phát hiện nhánh cụt hoạt động đúng.

Nếu đồ thị có thể **vô hạn** và không tồn tại đích ở độ sâu hữu hạn, IDDFS không có bảo đảm tự dừng khi `max_depth=None`. Trong sản phẩm, nên đặt giới hạn số nút xét, độ sâu, thời gian hoặc ngân sách nếu không gian tìm kiếm có thể rất lớn.

## 7. Độ phức tạp, tính đầy đủ và tính tối ưu

Đặt:

- \(b\): số nhánh tối đa hoặc hệ số phân nhánh đại diện (branching factor).
- \(d\): độ sâu của lời giải nông nhất.
- \(\ell\): giới hạn độ sâu dùng bởi DLS.
- \(m\): độ sâu lớn nhất của cây tìm kiếm (có thể vô hạn).

### 7.1. Thời gian và bộ nhớ

Trong **mô hình cây tìm kiếm** có phân nhánh xấp xỉ \(b>1\), các ước lượng thông dụng là:

| Phương pháp | Thời gian trường hợp xấu | Bộ nhớ frontier/đường đi | Tìm lời giải ở độ sâu \(d\)? |
|---|---|---|---|
| DFS | \(O(b^m)\) nếu độ sâu tối đa \(m\) hữu hạn | Theo chiều sâu; thường ghi \(O(bm)\) khi giữ các nút anh em chờ xét | Có thể bỏ lỡ đích nông nếu gặp nhánh vô hạn |
| BFS | \(O(b^d)\) | \(O(b^d)\) | Có, nếu \(b\) hữu hạn và đích ở độ sâu hữu hạn |
| **DLS** | \(O(b^\ell)\) | Thường \(O(b\ell)\) cho cấu trúc DFS lưu frontier; có thể \(O(\ell)\) với sinh láng giềng theo yêu cầu | Chỉ đảm bảo khi \(d\le\ell\) và điều kiện khác phù hợp |
| **IDDFS** | \(O(b^d)\) | Thường \(O(bd)\); có thể \(O(d)\) với đường đi/ngăn xếp phù hợp | Có, nếu \(b\) hữu hạn và không đặt ngưỡng dưới \(d\) |

Ký hiệu \(O(b^d)\) bỏ qua các hằng số và giả định \(b>1\). Nếu cây chỉ có **một nhánh duy nhất** (\(b=1\)), IDDFS phải duyệt lại các tiền tố độ dài tăng dần, nên tổng số lần xét trước độ sâu \(d\) là \(O(d^2)\), không phải \(O(1)\).

Với Python ở mục 5, đường hiện tại, tập `on_path` và các khung đệ quy chiếm bộ nhớ phụ trợ **\(O(\ell)\)** nếu xem đồ thị đầu vào và danh sách kề là dữ liệu có sẵn, không tính trong frontier. Một hiện thực DFS lưu toàn bộ các nút con chưa xét có thể cần **\(O(b\ell)\)**. Cả hai vẫn tiết kiệm hơn biên BFS trong cây phân nhánh rộng.

Đồ thị hữu hạn biểu diễn tường minh có thêm chi phí lưu trữ **\(O(|V|+|E|)\)**. Các ước lượng cây \(O(b^d)\) không đồng nghĩa độ phức tạp luôn đúng bằng số đỉnh đồ thị; khi nhiều đường đi hội tụ một trạng thái, IDDFS và DLS theo đường đi có thể **xét lại cùng trạng thái nhiều lần**.

### 7.2. Vì sao duyệt lại nút nông thường chấp nhận được?

Trong cây nhị phân đầy đủ có độ sâu 3:

| Mức sâu | Số nút ở mức |
|---|---:|
| 0 | 1 |
| 1 | 2 |
| 2 | 4 |
| 3 | 8 |

Nếu mỗi lượt DLS xét hết các nút đến giới hạn, số lượt xét của IDDFS khi thử lần lượt 0, 1, 2, 3 là:

\[
1+3+7+15=26.
\]

Một lần duyệt hết cây đến độ sâu 3 chỉ xét:

\[
1+2+4+8=15\text{ nút}.
\]

Vậy IDDFS có xét lặp, nhưng các tầng nông ít nút. Khi \(b>1\), tổng số nút xét lặp vẫn có bậc \(O(b^d)\), tương tự BFS trong mô hình cây. Đổi lại, IDDFS không cần giữ toàn bộ một tầng rộng trong bộ nhớ.

Các con số trên mô tả **trường hợp duyệt hết mức**; ở ví dụ đồ thị của mục 4, IDDFS dừng ngay khi gặp `G` và chỉ xét 15 lượt nút tính trên tất cả các vòng, không phải 26.

### 7.3. Có chắc tìm được đường ít bước nhất?

**IDDFS** tìm một lời giải ở **độ sâu nhỏ nhất** khi:

1. Mỗi bước trong cây tìm kiếm làm độ sâu tăng đúng 1.
2. Các mức 0, 1, 2, ... được xét theo thứ tự tăng.
3. Hệ số phân nhánh hữu hạn và một lời giải hữu hạn có thể được tìm thấy.
4. Không áp dụng cách loại trạng thái sai làm mất những đường đi hợp lệ.

Nếu mỗi cạnh có **cùng chi phí**, độ sâu nhỏ nhất cũng là **tổng chi phí nhỏ nhất**. Nếu các cạnh có chi phí khác nhau, tìm ít cạnh **không bảo đảm** tìm đường rẻ nhất.

Ví dụ:

| Đường đi | Số cạnh | Tổng chi phí |
|---|---:|---:|
| `S → G` | 1 | 100 |
| `S → A → G` | 2 | 2 |

IDDFS tìm `S → G` ở độ sâu 1 và dừng, dù đường hai cạnh rẻ hơn nhiều. Nếu mục tiêu thực sự là **tối thiểu tổng chi phí** với chi phí cạnh không âm, cần cân nhắc **Uniform-Cost Search (UCS)** hoặc **Dijkstra**; với heuristic phù hợp có thể dùng **A\***. Không thể sửa khác biệt này chỉ bằng cách tăng giới hạn độ sâu.

### 7.4. Khi nào thuật toán được gọi là đầy đủ?

**Đầy đủ (complete)** nghĩa là nếu bài toán có một lời giải trong phạm vi giả định, thuật toán cuối cùng sẽ tìm được lời giải đó.

- **DLS:** chỉ đầy đủ trong phạm vi giới hạn đã đủ sâu để chứa lời giải, với điều kiện nhánh tìm kiếm hữu hạn và không loại nhầm đường đi.
- **IDDFS:** đầy đủ khi số nhánh tại từng nút hữu hạn, có lời giải ở độ sâu hữu hạn, và thuật toán được phép tiếp tục tăng giới hạn.
- Trên **đồ thị hữu hạn**, nếu ta không lặp lại một trạng thái trên cùng đường đi, một đường đi hợp lệ tới đích có thể chọn là đường đơn; độ dài đường đơn tối đa là \(|V|-1\) cạnh. Vì vậy có một giới hạn hữu hạn để khám phá hết khả năng **trong bài toán reachability tĩnh, với trạng thái đầy đủ và phép chuyển đúng**.

Không nên mở rộng kết luận này vô điều kiện sang không gian trạng thái có thời gian, tài nguyên, hành động xác suất hoặc khả năng sinh vô hạn. Trong những bài toán đó, thiết kế trạng thái và tiêu chuẩn kiểm tra đích quyết định đường nào hợp lệ.

## 8. Chu trình, trạng thái trùng và thứ tự sinh nhánh

### 8.1. Vì sao chỉ số độ sâu không đủ để xử lý chu trình?

Giả sử thêm cạnh `A → S`:

~~~text
S → A → S → A → S → ...
~~~

DLS với giới hạn \(\ell\) vẫn kết thúc vì không đi sâu quá \(\ell\), nhưng có thể tốn công xét những vòng lặp vô ích. Trong cài đặt đã cho, `on_path` cấm lặp lại một trạng thái **đang nằm trên đường hiện tại**.

Làm vậy không loại mọi lượt xét lại: nếu `G` có thể đi từ `C` và `E`, thuật toán có thể xét `G` qua hai đường khác nhau khi chưa dừng. Điều này khác với BFS theo đồ thị thường dùng `visited` toàn cục để duyệt mỗi trạng thái một lần trong **một lần tìm kiếm**.

### 8.2. Vì sao `visited` toàn cục có thể nguy hiểm với DLS?

Xét hai đường đi từ `S` đến trạng thái `X`:

- `S → A → B → X` (độ sâu 3).
- `S → C → X` (độ sâu 2).

Nếu đánh dấu `X` toàn cục khi chạm tới nó ở độ sâu 3, một thuật toán DLS hạn chế mức sâu có thể không thử lại `X` qua đường ngắn hơn ở độ sâu 2. Trong trường hợp đích nằm sau `X` một bước, việc thử lại qua đường ngắn hơn là rất quan trọng.

Có những kỹ thuật ghi nhận **độ sâu tốt nhất đã gặp** hoặc sử dụng bảng trạng thái có kiểm soát để giảm xét trùng; tuy nhiên phải chứng minh chúng không làm hỏng tính đầy đủ và cách xử lý giới hạn của từng vòng IDDFS. Đối với bài học cơ bản, tránh chu trình **trên đường hiện tại** là lựa chọn dễ hiểu và an toàn hơn về mặt tính đúng trong bài toán tĩnh.

### 8.3. Thứ tự nút ảnh hưởng tốc độ, không đổi độ sâu tối ưu

Với danh sách kề `S: [A, B]`, thuật toán xét nhánh `A` trước. Đổi thành `S: [B, A]` có thể làm đường đích đầu tiên trở thành `S → B → E → G` và thay đổi số nút xét.

Trong điều kiện IDDFS đầy đủ, đổi thứ tự sinh nút không làm thuật toán bỏ qua các mức nông hơn; tuy nhiên có thể thay đổi **đường đi nào được chọn nếu nhiều đường có cùng độ sâu**, cùng với thời gian chạy thực tế. Khi so sánh các phương án, hãy cố định và ghi rõ thứ tự sinh nhánh.

## 9. Chọn DLS, IDDFS hay thuật toán khác

| Bối cảnh | Hướng cân nhắc | Lý do |
|---|---|---|
Đã biết giới hạn số bước tối đa hợp lệ, chỉ cần lời giải trong giới hạn | **DLS** | Chặn ngay tìm kiếm vượt phạm vi được phép |
Chưa biết độ sâu lời giải, muốn ít bước nhất và bộ nhớ hạn chế | **IDDFS** | Thử lần lượt mọi giới hạn từ nông đến sâu |
Đồ thị hữu hạn tương đối nhỏ, cần đường ít cạnh nhất | **BFS** | Dễ hiểu, một lần duyệt theo mức |
Đồ thị có cạnh với chi phí khác nhau, cần đường tổng chi phí thấp | **UCS / Dijkstra** | Xếp ưu tiên theo chi phí tích lũy, không theo số bước |
Có heuristic đánh giá khoảng cách/chi phí còn lại phù hợp | **A\*** | Có thể ưu tiên trạng thái hứa hẹn, cần kiểm tra điều kiện bảo đảm tối ưu |
Không gian trạng thái quá lớn, có hạn mức thời gian hoặc bộ nhớ cứng | **Giới hạn tài nguyên, thiết kế trạng thái và cơ chế dừng rõ ràng** | Không thuật toán nào bảo đảm giải mọi bài toán trong ngân sách hữu hạn |

Không có thuật toán nào “tốt nhất cho mọi bài toán”. Những câu hỏi nên trả lời trước khi chọn:

1. **“Tốt nhất” nghĩa là gì?** Ít bước, ít giờ, ít tiền, hay chỉ cần một đường đi hợp lệ?
2. **Có biết giới hạn độ sâu tự nhiên không?** Ví dụ quy định tối đa 5 bước có thể dùng DLS với \(\ell=5\).
3. **Đồ thị là cây hay có nhiều trạng thái hội tụ?** Càng nhiều đường trùng, việc xét lặp ở IDDFS càng đáng chú ý.
4. **Có chu trình hoặc trạng thái vô hạn không?** Cần quy định trạng thái, hạn mức và phép tránh chu trình.
5. **Có thể đo hiệu năng trên tập bài toán đại diện không?** Nên đo số nút xét, đường đi tìm được, tỷ lệ tìm thành công, thời gian và bộ nhớ thay vì chỉ nhìn một ví dụ.

## 10. Ví dụ ứng dụng: lộ trình học có điều kiện tiên quyết

Trong một nền tảng học, các khóa học có thể có điều kiện:

| Bài | Điều kiện phải hoàn thành trước |
|---|---|
| `Python` | Không |
| `Toán cơ bản` | Không |
| `ML căn bản` | `Python` **và** `Toán cơ bản` |
| `Triển khai ML` | `ML căn bản` |

Để tìm **số bài tối thiểu** cần hoàn thành từ trạng thái ban đầu chưa học gì, một trạng thái có thể là tập:

\[
s=\{\text{những bài đã hoàn thành}\}.
\]

Hành động hợp lệ là **thêm đúng một bài** mà mọi điều kiện tiên quyết đều nằm trong tập đã hoàn thành. Trạng thái đích thỏa:

\[
\text{“Triển khai ML”}\in s.
\]

Khi đó IDDFS theo số bước sẽ lần lượt tìm:

- Độ sâu 0: chưa học bài nào.
- Độ sâu 1: có thể học `Python` **hoặc** `Toán cơ bản`.
- Độ sâu 2: đã có cả hai bài nền tảng nếu chọn hai hành động thích hợp.
- Độ sâu 3: đủ điều kiện học `ML căn bản`.
- Độ sâu 4: hoàn thành `Triển khai ML`.

Một đường đi hợp lệ theo **hành động** là:

~~~text
Học Python
→ Học Toán cơ bản
→ Học ML căn bản
→ Học Triển khai ML
~~~

Đường ngược thứ tự hai bài đầu cũng hợp lệ. Cả hai cần **4 hành động**. Nếu mỗi bài có thời lượng khác nhau, số hành động tối thiểu không đủ để kết luận tổng giờ học tối thiểu.

Trong triển khai thực tế, cần bổ sung lịch mở lớp, tình trạng miễn học phần, giới hạn số tín chỉ hoặc điều kiện năng lực vào **trạng thái và phép chuyển** nếu chúng ảnh hưởng đến quyết định. Tránh chọn “chỉ tên bài đang học” làm trạng thái khi quyết định hợp lệ còn phụ thuộc vào toàn bộ các bài đã hoàn thành.

Đây là ví dụ **tìm kiếm hoặc lập kế hoạch**, không phải học máy. Nếu hệ thống dùng mô hình ML để **ước lượng thời gian học mỗi bài**, phần tìm đường vẫn có thể dùng thuật toán tìm kiếm, nhưng chi phí ước lượng phải được kiểm tra và khi cần tối ưu theo thời gian có thể chọn thuật toán theo chi phí.

## 11. Lỗi thường gặp và cách phát hiện

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
Đặt gốc ở độ sâu 1 thay vì 0 | Lệch tất cả giới hạn | Quy ước gốc ở 0, con trực tiếp ở 1 |
Kiểm tra giới hạn trước khi kiểm tra đích | Bỏ sót đích đúng tại độ sâu \(\ell\) | Kiểm tra đích **trước** cắt độ sâu |
Trả `FAILURE` mỗi khi chạm giới hạn | Kết luận sai rằng đích không tồn tại | Dùng `CUTOFF` khi còn nhánh chưa khám phá |
Trả `CUTOFF` vô điều kiện ở mọi lá | Có thể lặp IDDFS không cần thiết trên đồ thị hữu hạn không có đích | Kiểm tra còn bước đi hợp lệ hay không |
Không xử lý chu trình | Nhiều lượt duyệt lặp vô ích | Theo dõi trạng thái **trên đường hiện tại** |
Giữ `visited` toàn cục qua các vòng IDDFS | Làm mất cơ hội khám phá trạng thái khi giới hạn tăng | Khởi tạo lại trạng thái mỗi vòng hoặc dùng kỹ thuật khử trùng đã được chứng minh |
Nhầm độ sâu với chi phí | Tìm đường ít bước nhưng tốn thời gian/tiền | Chọn UCS/Dijkstra/A* khi tối ưu chi phí |
Tính “số trạng thái duy nhất” bằng số lần gọi hàm | Báo cáo sai khối lượng khám phá | Tách `visits` và số trạng thái phân biệt nếu cần |
Không xác định thứ tự sinh nhánh | Khó tái lập đường đi khi có nhiều lời giải | Sắp xếp láng giềng, ghi chính sách phá hòa |
Mô hình hóa trạng thái thiếu điều kiện | Thuật toán cho đường đi không hợp lệ trong nghiệp vụ | Đưa mọi thông tin ảnh hưởng hành động vào trạng thái |
Không đặt ngân sách cho không gian tìm kiếm vô hạn | Quá thời gian hoặc bộ nhớ | Giới hạn độ sâu/nút/thời gian, báo `CUTOFF` chính xác |

### 11.1. Checklist kiểm tra cài đặt

- Nếu `start == goal`, thuật toán trả `FOUND` với đường đi chỉ chứa gốc.
- Nếu `max_depth < d` và còn nhánh sâu hơn, IDDFS báo `CUTOFF`.
- Nếu đồ thị hữu hạn không có đường đến đích và đã xét hết các đường hợp lệ, IDDFS báo `FAILURE`.
- Nếu có chu trình `S → A → S`, thuật toán không lặp vô ích trên một đường.
- Nếu có hai lời giải cùng độ sâu, thuật toán tôn trọng thứ tự sinh nhánh đã công bố.
- Mọi cặp nút liên tiếp của đường đi trả về đều có cạnh hợp lệ trong đồ thị.
- Số cạnh bằng `len(path) - 1`, không phải số đỉnh trong `path`.
- Khi tối ưu theo số bước, so sánh với BFS trên các bài toán nhỏ để phát hiện lỗi cài đặt.

## 12. Bài tập tự luyện

### Bài tập 1 — Truy vết giới hạn

Cho danh sách kề theo thứ tự:

~~~python
graph1 = {
    "M": ["A", "B"],
    "A": ["C"],
    "B": ["D"],
    "C": [],
    "D": ["G"],
    "G": [],
}
~~~

Gốc `M`, đích `G`. Hãy:

1. Vẽ hoặc liệt kê các nút theo độ sâu.
2. Với DLS giới hạn 2, ghi chính xác thứ tự xét và kết quả `FOUND/CUTOFF/FAILURE`.
3. Với DLS giới hạn 3, ghi đường đi đến đích và số lượt xét.
4. Với IDDFS, tính tổng lượt xét từ giới hạn 0 cho đến khi gặp `G`, giả sử cài đặt đúng như mục 5.

### Bài tập 2 — Chu trình và kết quả không tìm thấy

Xét:

~~~python
graph2 = {
    "S": ["A"],
    "A": ["S", "B"],
    "B": [],
}
~~~

Gốc `S`, đích `X` không xuất hiện trong đồ thị. Dùng tránh chu trình trên đường đang xét:

1. DLS với giới hạn 0 và 1 trả kết quả gì?
2. DLS với giới hạn 2 trả kết quả gì?
3. IDDFS không đặt `max_depth` có kết thúc không? Giải thích.
4. Nếu bỏ kiểm soát chu trình nhưng vẫn đặt `max_depth`, có đảm bảo kết thúc từng lần DLS không?

### Bài tập 3 — Đường ít bước khác đường ít chi phí

Cho các cạnh có trọng số:

~~~text
S --(10)--> G
S --(1)---> A --(1)---> G
~~~

1. IDDFS trả đường nào trước? Vì sao?
2. Đường nào có chi phí nhỏ hơn?
3. Nên đổi thuật toán thành gì nếu mọi chi phí cạnh đều không âm?

### Bài tập 4 — Mô hình hóa có điều kiện AND

Bài `C` yêu cầu đã hoàn thành **cả A và B**; bài `D` yêu cầu C; A và B không có điều kiện tiên quyết.

1. Vì sao đồ thị với các cạnh `A → C` và `B → C` không đủ để biểu diễn yêu cầu AND?
2. Hãy nêu một trạng thái, hành động hợp lệ và điều kiện đích nếu người học bắt đầu từ chưa hoàn thành gì và muốn đạt D.
3. Độ sâu nhỏ nhất của lời giải là bao nhiêu nếu mỗi hành động hoàn thành một bài?

### Bài tập 5 — Phát hiện lỗi giả mã

Một người viết:

~~~python
def wrong_dls(node, depth, limit):
    if depth >= limit:
        return "FAILURE"
    if node == goal:
        return "FOUND"
    for child in successors(node):
        if wrong_dls(child, depth + 1, limit) == "FOUND":
            return "FOUND"
    return "FAILURE"
~~~

Chỉ ra ít nhất **ba lỗi thiết kế** so với DLS đúng và nêu một đầu vào nhỏ làm lộ một lỗi.

## 13. Gợi ý tự đối chiếu

### Đáp án Bài tập 1

- Các mức: 0: `M`; 1: `A, B`; 2: `C, D`; 3: `G`.
- DLS giới hạn 2: xét `M, A, C, B, D`; tại `D` còn cạnh sang `G` nên trả `CUTOFF`; có 5 lượt xét.
- DLS giới hạn 3: xét `M, A, C, B, D, G`; trả `FOUND` với đường `M → B → D → G`; có 6 lượt xét.
- IDDFS thử 0, 1, 2, 3: lượt xét lần lượt **1, 3, 5, 6**, cộng **15**. Mỗi vòng bắt đầu lại từ `M`.

### Đáp án Bài tập 2

- Giới hạn 0: `CUTOFF` vì từ `S` còn có thể sang `A`.
- Giới hạn 1: `CUTOFF` vì từ `A` còn sang `B`; cạnh quay về `S` bị chặn do `S` đang ở trên đường.
- Giới hạn 2: `FAILURE` vì sau `S → A → B` không còn nhánh mới và không có đích.
- IDDFS kết thúc khi nhận `FAILURE` ở giới hạn 2, với điều kiện biểu diễn trạng thái chính xác và tránh lặp trên đường.
- DLS vẫn kết thúc cho mỗi giới hạn hữu hạn nếu số nhánh hữu hạn, ngay cả khi đi vòng trong chu trình; nhưng có thể xét nhiều nhánh vô ích. Nếu không tránh chu trình và IDDFS tăng mãi giới hạn trên đồ thị có chu trình không có đích, nó có thể tiếp tục `CUTOFF` mãi.

### Đáp án Bài tập 3

IDDFS trả `S → G` vì đó là lời giải độ sâu 1. Đường `S → A → G` có tổng chi phí **2**, nhỏ hơn chi phí **10** của đường một cạnh. Với chi phí cạnh **không âm**, UCS hoặc Dijkstra phù hợp để tối thiểu hóa tổng chi phí; điều kiện về heuristic cần được kiểm tra riêng nếu dùng A*.

### Đáp án Bài tập 4

Nếu chỉ xem mỗi đỉnh là tên một bài, có cạnh `A → C` có thể bị hiểu rằng chỉ học A đã đủ để học C; tương tự với B. Cần mô tả trạng thái là tập các bài đã hoàn thành, chẳng hạn `frozenset({"A", "B"})`. Hành động thêm C hợp lệ **chỉ nếu** cả A và B thuộc tập. Đích là trạng thái chứa D. Đường ngắn nhất gồm 4 bước: A, B, C, D (có thể đổi thứ tự A và B).

### Đáp án Bài tập 5

Các vấn đề chính:

1. Kiểm tra giới hạn trước kiểm tra đích nên **bỏ sót đích tại chính độ sâu `limit`**, ví dụ `start == goal` với `limit=0`.
2. Trả `FAILURE` khi chạm giới hạn dù còn con hợp lệ, làm mất phân biệt với `CUTOFF`; IDDFS sẽ không biết cần thử sâu hơn.
3. Không theo dõi trạng thái trên đường hiện tại, gây khám phá chu trình không cần thiết.
4. Không trả lại đường đi hoặc lý do giới hạn, khó đối chiếu kết quả.

Có thể sửa bằng ba trạng thái kết quả, kiểm tra đích đầu tiên, theo dõi `on_path` và quay lui đúng cách như cài đặt ở mục 5.

## 14. Checklist chọn thuật toán cho bài toán mới

1. **Viết trạng thái đầy đủ:** lưu các biến ảnh hưởng hành động tương lai.
2. **Định nghĩa đích rõ:** phép kiểm tra đích phải có nghĩa với cả trạng thái gốc và trạng thái tại giới hạn.
3. **Xác định mục tiêu tối ưu:** số bước hay tổng chi phí? Không nhầm hai đại lượng.
4. **Xác định giới hạn:** DLS phù hợp khi có ngưỡng tự nhiên; IDDFS khi chưa biết độ sâu lời giải.
5. **Quy định tránh chu trình:** ít nhất cần kiểm soát lặp trên đường hiện tại trong các đồ thị có vòng.
6. **Phân biệt kết quả:** `FOUND`, `CUTOFF` và `FAILURE` dẫn đến những hành động khác nhau.
7. **Đo trên dữ liệu đại diện:** số lượt xét nút, độ dài lời giải, thời gian, bộ nhớ, tỷ lệ giải thành công.
8. **Đánh giá giả định:** tính đầy đủ và tối ưu chỉ đúng khi điều kiện đi kèm được thỏa.
9. **Thiết kế điểm dừng:** có hạn mức độ sâu, thời gian hoặc tài nguyên cho không gian tìm kiếm lớn/vô hạn.

**DLS** dùng DFS với giới hạn rõ ràng, hữu ích khi có ràng buộc số bước. **IDDFS** tăng dần giới hạn để tìm lời giải nông nhất trong khi giữ yêu cầu bộ nhớ tương đối thấp. Chìa khóa để áp dụng đúng không chỉ là vòng lặp tăng \(\ell\), mà còn là **mô hình hóa trạng thái, kiểm tra đích trước khi cắt, phân biệt CUTOFF/FAILURE và lựa chọn tiêu chí tối ưu phù hợp**.
