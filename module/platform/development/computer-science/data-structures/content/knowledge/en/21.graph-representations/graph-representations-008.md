# Biểu diễn cạnh ngược và đỉnh đi vào cho đồ thị có hướng

Trong đồ thị có hướng, cạnh \(u \to v\) cho biết ta có thể đi từ u tới v. Danh sách kề thông thường của u lưu các đỉnh **đi ra** từ u. Nhưng nhiều bài toán lại cần biết những đỉnh nào có cạnh đi **vào** v: các đỉnh tiền nhiệm, nguồn gửi tới v hoặc các đỉnh có thể đi trực tiếp tới v.

Ta có thể lưu thêm **danh sách kề ngược** (*incoming adjacency list*). Với mỗi đỉnh v, cấu trúc này lưu mọi u sao cho \(u \to v\) là một cạnh. Đây chính là danh sách kề của v trong **đồ thị đảo cạnh** (*transpose/reverse graph*). Biểu diễn này giúp duyệt ngược quan hệ phụ thuộc, tìm mọi đỉnh có thể đi tới một đích, chạy thuật toán trên đồ thị chuyển vị và xử lý đồ thị có hướng hiệu quả.

Bài học dùng quy ước cạnh \(u \to v\) nghĩa là đi từ u sang v. Ta sẽ phân biệt out-neighbors với in-neighbors, xây dựng đồ thị đảo cạnh, so sánh danh sách kề với ma trận và CSR/CSC, phân tích chi phí lưu trữ và cập nhật, rồi cài đặt bằng Python.

Sau bài học, bạn có thể:

1. Phân biệt đỉnh kề đi ra, đỉnh kề đi vào, out-degree và in-degree.
2. Xây dựng danh sách kề ngược từ danh sách cạnh hoặc danh sách kề đi ra.
3. Giải thích quan hệ giữa đồ thị gốc G và đồ thị đảo cạnh \(G^R\).
4. Chọn giữa lưu một chiều, hai chiều, ma trận kề hoặc CSR/CSC.
5. Phân tích chi phí bộ nhớ và các thao tác truy vấn đỉnh tiền nhiệm.
6. Áp dụng duyệt ngược cho reachability, đường đi tới đích và Kosaraju.
7. Cài đặt đồ thị có hướng hỗ trợ truy vấn cả cạnh đi ra lẫn cạnh đi vào.

## 1. Cạnh đi ra và cạnh đi vào

Đồ thị có hướng được biểu diễn bởi:

\[
G=(V,E)
\]

trong đó V là tập đỉnh và E là tập cạnh có thứ tự. Một cạnh \((u,v)\) biểu diễn hướng \(u \to v\); nói cách khác, u là nguồn và v là đích của cạnh.

Với một đỉnh v, định nghĩa:

- **Out-neighbors** \(N^+(v)\): các đỉnh w sao cho \(v \to w\).
- **In-neighbors** \(N^-(v)\): các đỉnh u sao cho \(u \to v\).
- **Out-degree** \(deg^+(v)\): số cạnh đi ra từ v.
- **In-degree** \(deg^-(v)\): số cạnh đi vào v.

Ví dụ:

~~~text
       A ─────▶ B ─────▶ D
       │        ▲
       ▼        │
       C ───────┘
       │
       └──────────────▶ D
~~~

Các cạnh là:

\[
E=\{A\to B,\ A\to C,\ C\to B,\ B\to D,\ C\to D\}.
\]

Với đỉnh B:

- Out-neighbors: \(N^+(B)=\{D\}\).
- In-neighbors: \(N^-(B)=\{A,C\}\).
- Out-degree: \(deg^+(B)=1\).
- In-degree: \(deg^-(B)=2\).

Danh sách kề đi ra trả lời “B đi tới đâu?”. Danh sách kề đi vào trả lời “Những đỉnh nào đi tới B?”.

### Hai tổng bậc bằng nhau

Mỗi cạnh có đúng một đầu nguồn và một đầu đích. Vì vậy, khi cộng out-degree trên mọi đỉnh, mỗi cạnh được đếm đúng một lần; điều tương tự đúng với in-degree:

\[
\sum_{v\in V}deg^+(v)=|E|
\]

\[
\sum_{v\in V}deg^-(v)=|E|.
\]

Do đó:

\[
\sum_{v\in V}deg^+(v)=\sum_{v\in V}deg^-(v)=|E|.
\]

Đây là một phép kiểm tra hữu ích khi xây dựng hai chiều adjacency.

## 2. Danh sách kề đi ra

Biểu diễn phổ biến nhất cho đồ thị thưa là danh sách kề đi ra. Mỗi đỉnh u lưu danh sách các đỉnh v mà u có cạnh tới:

~~~text
A: [B, C]
B: [D]
C: [B, D]
D: []
~~~

Trong Python có thể dùng list-of-lists hoặc dictionary-of-lists. Nếu đỉnh được đánh số liên tiếp từ 0 đến V−1, list-of-lists thường gọn và nhanh.

Với danh sách kề đi ra:

- Liệt kê các đỉnh mà u đi tới: O(\(deg^+(u)\)).
- Duyệt toàn bộ cạnh: O(V+E).
- Kiểm tra có cạnh u→v bằng cách quét danh sách của u: O(\(deg^+(u)\)).
- BFS/DFS từ một đỉnh: O(V+E) trong trường hợp duyệt toàn bộ phần đồ thị có thể tới được.

Nhưng nếu cần liệt kê mọi đỉnh đi vào v, chỉ có out-adjacency thì phải quét tất cả cạnh để tìm những cạnh có đích v, tốn O(V+E). Danh sách kề ngược giải quyết truy vấn này trực tiếp.

## 3. Danh sách kề ngược (incoming adjacency)

Danh sách kề ngược lưu theo **đích** của cạnh. Với mỗi cạnh \(u \to v\), ta thêm u vào danh sách incoming của v:

~~~text
Outgoing adjacency:       Incoming adjacency:

A: [B, C]                 A: []
B: [D]                    B: [A, C]
C: [B, D]                 C: [A]
D: []                     D: [B, C]
~~~

Đọc cột incoming:

- Những đỉnh đi vào A: không có.
- Những đỉnh đi vào B: A và C.
- Những đỉnh đi vào C: A.
- Những đỉnh đi vào D: B và C.

Với incoming adjacency:

- Liệt kê các đỉnh có cạnh đi vào v: O(\(deg^-(v)\)).
- Duyệt tất cả cạnh theo chiều ngược: O(V+E).
- Duyệt ngược từ một đích bằng BFS/DFS: O(V+E) trên phần đồ thị được thăm.
- Nếu không lưu incoming adjacency, một truy vấn tìm toàn bộ tiền nhiệm trực tiếp có thể phải quét O(V+E).

### Cách xây dựng

Nếu đã có out-adjacency, duyệt mỗi cạnh u→v rồi thêm u vào incoming[v]:

~~~text
for each vertex u:
    for each v in outgoing[u]:
        incoming[v].append(u)
~~~

Thời gian xây dựng là O(V+E); bộ nhớ bổ sung O(V+E), trong đó O(V) dành cho các danh sách rỗng ban đầu và O(E) cho các mục cạnh.

### Cẩn thận với hướng cạnh

Với cạnh \(u \to v\):

- outgoing[u] chứa v.
- incoming[v] chứa u.

Không thêm v vào incoming[u]; thao tác đó vẫn lưu cạnh theo nguồn chứ chưa đảo hướng.

## 4. Đồ thị đảo cạnh (transpose graph)

Đồ thị đảo cạnh của G, ký hiệu \(G^R\) hoặc \(G^T\), giữ nguyên tập đỉnh và đảo hướng mọi cạnh:

\[
G^R=(V,E^R),\qquad
E^R=\{(v,u)\mid (u,v)\in E\}.
\]

Một cạnh \(u \to v\) trong G trở thành \(v \to u\) trong \(G^R\).

Vì vậy:

\[
N^+_{G^R}(v)=N^-_G(v)
\]

và:

\[
deg^+_{G^R}(v)=deg^-_G(v).
\]

Nói cách khác, **outgoing adjacency của đồ thị đảo chính là incoming adjacency của đồ thị gốc**.

Ví dụ:

~~~text
Đồ thị gốc G:              Đồ thị đảo G^R:

A ─────▶ B                 A ◀───── B
│         ▲                ▲         │
▼         │                │         ▼
C ────────┘                C ◀───────┘
~~~

Với các cạnh gốc A→B, A→C và C→B, đồ thị đảo có B→A, C→A và B→C.

### Đảo cạnh không đảo tên đỉnh

Transpose chỉ đổi hướng cạnh. Nó không đổi ID, nhãn, tọa độ hay thuộc tính của đỉnh. Nếu cạnh có trọng số hoặc metadata, cạnh đảo thường giữ nguyên trọng số và metadata, trừ khi mô hình bài toán định nghĩa phép biến đổi khác.

### Đồ thị vô hướng

Với đồ thị vô hướng, mỗi cạnh thường được biểu diễn như hai cung đối xứng u→v và v→u trong adjacency list. Đảo hướng không làm thay đổi đồ thị; incoming và outgoing neighbors của một đỉnh trùng nhau theo mô hình này.

## 5. Lưu cả hai chiều trong một cấu trúc

Nếu ứng dụng thường xuyên hỏi cả “đi tới đâu?” và “ai đi tới đây?”, ta có thể giữ đồng thời:

- outgoing[u]: các đỉnh v sao cho u→v.
- incoming[v]: các đỉnh u sao cho u→v.

Mỗi cạnh được lưu hai lần trong hai danh sách. Đây là đánh đổi bộ nhớ để có truy vấn theo cả hai hướng nhanh.

~~~text
             cạnh u → v
                  │
          ┌───────┴────────┐
          ▼                ▼
 outgoing[u]          incoming[v]
 thêm v                thêm u
~~~

### Bất biến khi lưu hai chiều

Với mỗi cạnh u→v:

1. v xuất hiện đúng một lần trong outgoing[u] (nếu đồ thị đơn).
2. u xuất hiện đúng một lần trong incoming[v] (nếu đồ thị đơn).
3. Số mục trong toàn bộ outgoing bằng E.
4. Số mục trong toàn bộ incoming bằng E.
5. Tổng out-degree và tổng in-degree đều bằng E.

Nếu thêm hoặc xóa cạnh, phải cập nhật cả hai danh sách. Chỉ cập nhật một chiều sẽ làm cấu trúc không còn nhất quán.

### Đồ thị đơn và đa đồ thị

Trong **đồ thị đơn**, giữa một cặp có hướng (u,v) chỉ có tối đa một cạnh. Có thể dùng set để tránh cạnh trùng.

Trong **đa đồ thị** (*multigraph*), có thể có nhiều cạnh song song từ u tới v. Khi đó phải lưu mỗi cạnh hoặc edge ID tương ứng trong cả outgoing và incoming. Không được tự ý chuyển sang set nếu cần giữ số lượng cạnh, trọng số hoặc danh tính từng cạnh.

Với self-loop u→u, đỉnh u xuất hiện trong cả outgoing[u] và incoming[u]. Nếu là đồ thị đơn thì mỗi danh sách có một mục; nếu đa đồ thị có nhiều self-loop thì số mục phản ánh số cạnh đó.

## 6. Ma trận kề và phép chuyển vị

Với ma trận kề A theo quy ước hàng là nguồn, cột là đích:

\[
A[u][v]=
\begin{cases}
1 & \text{nếu có cạnh }u\to v\\
0 & \text{nếu không có cạnh}
\end{cases}
\]

Khi đó:

- Hàng u biểu diễn cạnh đi ra từ u.
- Cột v biểu diễn cạnh đi vào v.
- Ma trận đồ thị đảo là ma trận chuyển vị:

\[
A^R[v][u]=A[u][v],\qquad A^R=A^\mathsf{T}.
\]

Ví dụ:

~~~text
Thứ tự đỉnh: A B C D

Ma trận A (hàng = nguồn, cột = đích):
    A B C D
A [ 0 1 1 0 ]
B [ 0 0 0 1 ]
C [ 0 1 0 1 ]
D [ 0 0 0 0 ]

Ma trận chuyển vị A^T:
    A B C D
A [ 0 0 0 0 ]
B [ 1 0 1 0 ]
C [ 1 0 0 0 ]
D [ 0 1 1 0 ]
~~~

Ma trận chuyển vị biến cột của A thành hàng của \(A^\mathsf{T}\), nên hàng v trong \(A^\mathsf{T}\) chính là các đỉnh đi vào v trong G.

### Chi phí ma trận

- Bộ nhớ: O(V²), kể cả khi đồ thị rất thưa.
- Kiểm tra cạnh u→v: O(1).
- Liệt kê out-neighbors của u: O(V) bằng cách quét hàng.
- Liệt kê in-neighbors của v: O(V) bằng cách quét cột.
- Tạo ma trận chuyển vị: O(V²) thời gian và O(V²) bộ nhớ nếu tạo bản sao.

Ma trận thuận tiện cho đồ thị dày hoặc khi cần kiểm tra cạnh rất thường xuyên. Với đồ thị thưa, danh sách kề thường tiết kiệm hơn.

## 7. Danh sách cạnh và CSR/CSC

### Danh sách cạnh

Một edge list lưu mọi cạnh dưới dạng cặp (u,v), có thể kèm trọng số:

~~~text
[(A, B), (A, C), (B, D), (C, B), (C, D)]
~~~

Edge list gọn, dễ đọc/ghi và thuận tiện cho thuật toán cần duyệt mọi cạnh. Tuy nhiên, để tìm toàn bộ cạnh đi vào một đỉnh v, ta thường phải quét toàn bộ E cạnh: O(E).

Có thể xây incoming adjacency một lượt từ edge list trong O(V+E).

### CSR: Compressed Sparse Row

CSR lưu adjacency theo từng hàng liên tiếp trong các mảng:

- row_ptr: vị trí bắt đầu của danh sách mỗi đỉnh.
- col_idx: các đỉnh kề đi ra.
- values (tùy chọn): trọng số hoặc thuộc tính cạnh.

CSR phù hợp cho outgoing adjacency khi cần quét nhanh các cạnh đi ra. Để truy cập incoming adjacency hiệu quả, cấu trúc tương ứng thường là **CSC (Compressed Sparse Column)**, trong đó mỗi cột lưu các nguồn đi vào đỉnh đó.

Với ma trận kề A:

- CSR của A lưu các hàng, tức outgoing neighbors.
- CSC của A lưu các cột, tức incoming neighbors.
- CSR của \(A^\mathsf{T}\) tương đương cách tổ chức dữ liệu với CSC của A (có thể khác chi tiết sắp xếp/metadata).

### Chi phí tổng quát

Với V đỉnh, E cạnh:

| Biểu diễn | Bộ nhớ | Liệt kê outgoing của u | Liệt kê incoming của v |
| --- | --- | --- | --- |
| Out-adjacency list | O(V+E) | O(deg⁺(u)) | O(V+E) nếu quét toàn đồ thị |
| Incoming list | O(V+E) | O(V+E) nếu quét toàn đồ thị | O(deg⁻(v)) |
| Lưu cả hai list | O(V+E) với khoảng 2E mục cạnh | O(deg⁺(u)) | O(deg⁻(v)) |
| Adjacency matrix | O(V²) | O(V) | O(V) |
| Edge list | O(V+E) | O(E) nếu lọc theo nguồn | O(E) nếu lọc theo đích |
| CSR của A | O(V+E) | O(deg⁺(u)) | Không trực tiếp; cần quét/chuyển vị |
| CSC của A | O(V+E) | Không trực tiếp; cần quét/chuyển vị | O(deg⁻(v)) |

Các cận trên giả định danh sách/CSR/CSC đã được xây dựng và không tính chi phí sắp xếp nếu cần thứ tự đỉnh kề cụ thể.

## 8. Xây dựng đồ thị đảo từ edge list

Đây là cách đơn giản và thường gặp nhất. Với mỗi cạnh u→v, thêm v vào outgoing[u] và u vào incoming[v].

~~~python
def build_directed_graph(vertex_count, edges):
    outgoing = [[] for _ in range(vertex_count)]
    incoming = [[] for _ in range(vertex_count)]

    for source, target in edges:
        if not (0 <= source < vertex_count):
            raise ValueError("source nằm ngoài phạm vi đỉnh")
        if not (0 <= target < vertex_count):
            raise ValueError("target nằm ngoài phạm vi đỉnh")

        outgoing[source].append(target)
        incoming[target].append(source)

    return outgoing, incoming


edges = [
    (0, 1),  # A -> B
    (0, 2),  # A -> C
    (1, 3),  # B -> D
    (2, 1),  # C -> B
    (2, 3),  # C -> D
]

outgoing, incoming = build_directed_graph(4, edges)

assert outgoing[0] == [1, 2]
assert incoming[1] == [0, 2]
assert outgoing[3] == []
assert incoming[3] == [1, 2]
~~~

Mỗi cạnh được xử lý đúng một lần, nên thời gian là O(V+E) nếu tính cả việc khởi tạo V danh sách. Hai cấu trúc có tổng cộng 2E mục tham chiếu cạnh.

### Xây riêng đồ thị đảo

Nếu chỉ cần đồ thị đảo, không cần giữ out và in đồng thời:

~~~python
def reverse_graph(vertex_count, outgoing):
    reversed_outgoing = [[] for _ in range(vertex_count)]

    for source, neighbors in enumerate(outgoing):
        for target in neighbors:
            reversed_outgoing[target].append(source)

    return reversed_outgoing
~~~

Kết quả reversed_outgoing[v] chính là incoming neighbors của v trong đồ thị gốc. Thời gian O(V+E), bộ nhớ O(V+E) cho đồ thị đảo.

## 9. Duyệt ngược từ một đích

Một ứng dụng trực tiếp của incoming adjacency là tìm mọi đỉnh có thể đi tới đích t. Thay vì bắt đầu từ mọi đỉnh và tìm đường tới t, ta bắt đầu tại t và duyệt các cạnh ngược.

Nếu t có incoming neighbors A và C, ta có thể đi ngược từ t tới A và C. Tiếp tục mở rộng incoming neighbors của các đỉnh đó sẽ tìm được toàn bộ tổ tiên có đường đi tới t trong đồ thị gốc.

~~~text
Đồ thị gốc:

A ─────▶ B ─────▶ T
│                 ▲
└─────▶ C ────────┘

Duyệt ngược bắt đầu từ T:

T ─────▶ B ─────▶ A
│
└──────▶ C ─────▶ A

Các đỉnh tìm được: T, B, C, A
~~~

Ví dụ BFS trên incoming adjacency:

~~~python
from collections import deque


def vertices_that_can_reach(target, incoming):
    visited = {target}
    queue = deque([target])

    while queue:
        vertex = queue.popleft()
        for predecessor in incoming[vertex]:
            if predecessor not in visited:
                visited.add(predecessor)
                queue.append(predecessor)

    return visited
~~~

Mỗi đỉnh được đưa vào hàng đợi tối đa một lần và mỗi cạnh đi vào một đỉnh đã thăm được xét tối đa một lần. Độ phức tạp là O(V+E), bộ nhớ phụ O(V).

### Duyệt ngược không có nghĩa là đường đi xuôi bị đảo kết quả

Nếu BFS từ t trên incoming adjacency tìm được u, điều đó có nghĩa là trong đồ thị gốc tồn tại đường đi từ u tới t. Thứ tự duyệt và parent pointer trong BFS ngược mô tả đường đi từ t về u theo cạnh đảo; muốn xuất đường đi xuôi từ u tới t, cần đảo thứ tự chuỗi đỉnh hoặc lưu/diễn giải predecessor phù hợp.

## 10. Ứng dụng trong các thuật toán

### Tìm mọi đỉnh có thể tới một đích

Chạy DFS/BFS từ đích trên đồ thị đảo sẽ tìm các đỉnh có đường đi tới đích trong đồ thị gốc. Đây là kỹ thuật hữu ích cho phân tích luồng điều khiển, phụ thuộc dịch vụ và khả năng tới trạng thái kết thúc.

### Đường đi ngắn nhất tới một đích

Với đồ thị có trọng số không âm, muốn tính khoảng cách từ mọi đỉnh tới đích t:

1. Đảo mọi cạnh, giữ nguyên trọng số.
2. Chạy Dijkstra từ t trên đồ thị đảo.
3. Khoảng cách từ t tới u trong đồ thị đảo bằng khoảng cách từ u tới t trong đồ thị gốc.

Không được đảo dấu trọng số. Ta đảo hướng cạnh và giữ nguyên trọng số của cạnh tương ứng; Dijkstra vẫn cần trọng số không âm.

### Kosaraju tìm thành phần liên thông mạnh

Thuật toán Kosaraju dùng cả G và \(G^R\):

1. DFS trên G để ghi thứ tự hoàn tất.
2. Đảo cạnh hoặc dùng incoming adjacency để duyệt trên \(G^R\).
3. Xử lý đỉnh theo thứ tự hoàn tất giảm dần; mỗi DFS ở đồ thị đảo tìm một strongly connected component.

Incoming adjacency giúp bước thứ hai mà không cần xây một bản sao riêng nếu cấu trúc đã lưu cả hai chiều.

### Kahn topological sort và in-degree

Thuật toán Kahn bắt đầu với các đỉnh có in-degree bằng 0. Khi loại một đỉnh u, ta duyệt outgoing[u] để giảm in-degree của các đỉnh đích. Ở đây ta cần lưu hoặc tính in-degree; incoming adjacency còn hữu ích nếu cần truy vấn những phụ thuộc trực tiếp dẫn vào một đỉnh.

### Phân tích phụ thuộc

Trong đồ thị tác vụ, cạnh u→v có thể nghĩa là v phụ thuộc vào u. Khi cần biết “những tác vụ nào đang cấp dữ liệu cho v?”, incoming adjacency trả lời trực tiếp. Khi cần tìm các tác vụ có thể bị ảnh hưởng từ u, outgoing adjacency phù hợp hơn.

## 11. Cập nhật động: thêm và xóa cạnh

Nếu lưu cả hai chiều, thao tác thêm cạnh u→v phải cập nhật:

~~~python
outgoing[u].append(v)
incoming[v].append(u)
~~~

Với đồ thị đơn, trước khi thêm có thể cần kiểm tra cạnh đã tồn tại chưa. Dùng set giúp kiểm tra membership trung bình O(1), nhưng thứ tự duyệt không được đảm bảo theo ID. Có thể kết hợp set và list nếu cần cả kiểm tra nhanh lẫn thứ tự ổn định, đổi lại phải đồng bộ hai cấu trúc.

### Xóa một cạnh

Với list thuần, xóa một mục bằng remove có thể tốn O(deg⁺(u)) ở outgoing[u] và O(deg⁻(v)) ở incoming[v], do cần tìm và dịch phần tử. Nếu đa đồ thị có nhiều cạnh u→v, cần xác định xóa một cạnh cụ thể hay xóa tất cả cạnh song song.

Với set, xóa một cạnh thường O(1) kỳ vọng ở mỗi chiều. Với cấu trúc lưu edge ID, có thể xóa đúng cạnh tương ứng và duy trì metadata.

### Bất biến khi cập nhật

Sau mỗi thao tác:

- Nếu u→v tồn tại trong outgoing[u], mục tương ứng phải tồn tại trong incoming[v].
- Nếu xóa u→v khỏi một chiều, phải xóa khỏi chiều còn lại.
- In-degree và out-degree phải phản ánh số cạnh hiện tại.
- Với đa đồ thị, số bản sao hoặc edge ID phải khớp ở hai chiều.

Một cách giảm lỗi là đóng gói hai danh sách trong một lớp và chỉ cho phép cập nhật thông qua add_edge/remove_edge, không để caller sửa trực tiếp từng danh sách.

## 12. Cài đặt Python: đồ thị có hướng lưu cả hai chiều

Lớp dưới đây dùng list-of-lists và cho phép cạnh song song. Mỗi lần gọi add_edge(u, v) tạo một cạnh mới; nếu cần đồ thị đơn, hãy kiểm tra trùng hoặc thay list bằng set theo yêu cầu.

~~~python
from collections import deque


class DirectedGraph:
    def __init__(self, vertex_count):
        if vertex_count < 0:
            raise ValueError("vertex_count không được âm")

        self.vertex_count = vertex_count
        self.outgoing = [[] for _ in range(vertex_count)]
        self.incoming = [[] for _ in range(vertex_count)]
        self.out_degree = [0] * vertex_count
        self.in_degree = [0] * vertex_count
        self.edge_count = 0

    def _check_vertex(self, vertex):
        if not 0 <= vertex < self.vertex_count:
            raise IndexError("đỉnh nằm ngoài phạm vi đồ thị")

    def add_edge(self, source, target):
        self._check_vertex(source)
        self._check_vertex(target)

        self.outgoing[source].append(target)
        self.incoming[target].append(source)
        self.out_degree[source] += 1
        self.in_degree[target] += 1
        self.edge_count += 1

    def predecessors(self, vertex):
        self._check_vertex(vertex)
        return list(self.incoming[vertex])

    def successors(self, vertex):
        self._check_vertex(vertex)
        return list(self.outgoing[vertex])

    def reverse(self):
        reversed_graph = DirectedGraph(self.vertex_count)
        for source, neighbors in enumerate(self.outgoing):
            for target in neighbors:
                reversed_graph.add_edge(target, source)
        return reversed_graph

    def vertices_that_can_reach(self, target):
        self._check_vertex(target)
        visited = {target}
        queue = deque([target])

        while queue:
            vertex = queue.popleft()
            for predecessor in self.incoming[vertex]:
                if predecessor not in visited:
                    visited.add(predecessor)
                    queue.append(predecessor)

        return visited

    def validate(self):
        if sum(self.out_degree) != self.edge_count:
            return False
        if sum(self.in_degree) != self.edge_count:
            return False

        for source, neighbors in enumerate(self.outgoing):
            if len(neighbors) != self.out_degree[source]:
                return False
            for target in neighbors:
                if source not in self.incoming[target]:
                    return False

        for target, neighbors in enumerate(self.incoming):
            if len(neighbors) != self.in_degree[target]:
                return False
            for source in neighbors:
                if target not in self.outgoing[source]:
                    return False

        return True


graph = DirectedGraph(5)
for source, target in [
    (0, 1),
    (0, 2),
    (1, 3),
    (2, 1),
    (2, 3),
]:
    graph.add_edge(source, target)

assert graph.predecessors(1) == [0, 2]
assert graph.successors(0) == [1, 2]
assert graph.in_degree[3] == 2
assert graph.out_degree[0] == 2
assert graph.edge_count == 5
assert graph.validate()

can_reach_3 = graph.vertices_that_can_reach(3)
assert can_reach_3 == {0, 1, 2, 3}

reversed_graph = graph.reverse()
assert reversed_graph.successors(3) == [1, 2]
assert reversed_graph.validate()
~~~

### Chi phí của lớp

- add_edge: O(1) thời gian và thêm một mục vào mỗi chiều.
- predecessors(v): O(deg⁻(v)) để sao chép danh sách trả về; nếu trả trực tiếp danh sách nội bộ thì O(1) nhưng caller có thể làm hỏng bất biến.
- successors(v): O(deg⁺(v)) để sao chép.
- reverse(): O(V+E).
- vertices_that_can_reach(t): O(V+E) worst-case.
- validate(): đoạn minh họa dùng membership trên list, nên có thể tốn hơn O(V+E) khi bậc lớn; chỉ dùng để kiểm tra dữ liệu nhỏ hoặc thay bằng bộ đếm/multiset nếu cần kiểm tra hiệu quả.

Lớp cho phép cạnh song song; validate() kiểm tra membership chứ không so khớp số lần xuất hiện, nên phù hợp để phát hiện nhiều lỗi cơ bản nhưng chưa phải validator đầy đủ cho multigraph. Trong hệ thống cần kiểm chứng nghiêm ngặt, nên gắn edge ID hoặc so sánh tần suất từng cặp có hướng.

## 13. Chọn có lưu incoming adjacency hay không?

Không phải ứng dụng nào cũng cần lưu hai chiều.

| Nhu cầu | Lựa chọn phù hợp |
| --- | --- |
| Chỉ duyệt từ nguồn theo chiều cạnh | Out-adjacency list hoặc CSR |
| Thường xuyên hỏi ai trỏ tới một đỉnh | Incoming adjacency hoặc CSC |
| Thường xuyên duyệt cả xuôi lẫn ngược | Lưu cả hai chiều |
| Cần kiểm tra cạnh u→v rất nhanh và đồ thị dày | Adjacency matrix |
| Chủ yếu sắp xếp/xử lý toàn bộ cạnh | Edge list |
| Đồ thị lớn, thưa, xử lý theo batch | CSR cho outgoing, CSC cho incoming |
| Cần đảo cạnh một lần rồi chạy thuật toán | Xây transpose O(V+E), sau đó giải phóng nếu không cần |

### Chi phí bộ nhớ của hai chiều

Nếu lưu outgoing và incoming bằng hai list, mỗi cạnh chiếm hai mục tham chiếu thay vì một. Phần bộ nhớ vẫn là O(V+E), nhưng hằng số của phần cạnh gần gấp đôi. Với đồ thị rất lớn, chênh lệch này có thể đáng kể.

Hãy cân nhắc:

- Tần suất truy vấn incoming so với outgoing.
- Chi phí có thể chấp nhận để xây transpose khi cần.
- Giới hạn bộ nhớ và cách lưu CSR/CSC compact.
- Đồ thị có cập nhật liên tục hay chủ yếu đọc.

Nếu incoming query hiếm, có thể chỉ xây đồ thị đảo theo yêu cầu rồi bỏ sau khi dùng. Nếu truy vấn hai chiều diễn ra thường xuyên, lưu song song thường đơn giản và nhanh hơn.

## 14. Lỗi thường gặp

| Lỗi | Hậu quả | Cách tránh |
| --- | --- | --- |
| Nhầm incoming[v] với outgoing[v] | Duyệt sai hướng cạnh | Với u→v, thêm v vào out[u] và u vào in[v] |
| Đảo tên nguồn/đích khi xây transpose | Đồ thị đảo sai | Với u→v trong G, thêm v→u trong G^R |
| Chỉ cập nhật một chiều | Out và in adjacency không nhất quán | Đóng gói add/remove trong một API |
| Cho rằng incoming[v] là mọi đỉnh có đường tới v | Bỏ sót tổ tiên nhiều bước | Incoming chỉ là tiền nhiệm trực tiếp; dùng BFS/DFS ngược để tìm mọi đỉnh có thể tới |
| Quên cạnh song song | Mất số lượng hoặc metadata cạnh | Dùng list/edge ID cho multigraph |
| Xử lý self-loop như cạnh hai chiều khác nhau | Đếm bậc sai | Với u→u, tăng cả in-degree và out-degree của u một lần |
| Dùng ma trận cho đồ thị rất thưa | Lãng phí O(V²) bộ nhớ | Dùng adjacency list hoặc CSR/CSC |
| Nghĩ CSR của A tự cho incoming neighbors nhanh | Phải quét toàn bộ ma trận/cạnh | Dùng CSC của A hoặc CSR của transpose |
| Dijkstra trên đồ thị đảo nhưng đổi dấu trọng số | Kết quả sai hoặc vi phạm giả định | Đảo hướng, giữ nguyên trọng số; chỉ chạy Dijkstra nếu trọng số không âm |
| BFS ngược nhưng diễn giải đường đi như đường xuôi | Trả chuỗi đỉnh sai thứ tự | Đảo chuỗi kết quả hoặc lưu parent theo hướng cần xuất |
| Tính in-degree từ danh sách sai hướng | Kahn topological sort hoạt động sai | Kiểm tra tổng in-degree = E và ví dụ nhỏ |

### Checklist sau khi xây đồ thị hai chiều

1. Với mỗi cạnh u→v, v nằm trong outgoing[u].
2. Với mỗi cạnh u→v, u nằm trong incoming[v].
3. Tổng độ dài outgoing bằng E.
4. Tổng độ dài incoming bằng E.
5. Tổng out-degree và tổng in-degree đều bằng E.
6. Đồ thị đảo giữ nguyên tập đỉnh và đảo từng cạnh.
7. Trọng số/edge ID được giữ đúng khi đảo cạnh.
8. Chính sách cạnh song song và self-loop được xác định rõ.

## 15. Bài tập tự kiểm tra

### Bài 1 — Phân biệt in-neighbor và out-neighbor

Cho các cạnh A→B, A→C, C→B, B→D. In-neighbors của B là gì? Out-neighbors của B là gì?

**Đáp án:** In-neighbors của B là {A, C}; out-neighbors của B là {D}.

### Bài 2 — Tính bậc

Với cùng đồ thị ở bài 1, in-degree của B và out-degree của B bằng bao nhiêu?

**Đáp án:** In-degree(B)=2; out-degree(B)=1.

### Bài 3 — Kiểm tra tổng bậc

Một đồ thị có 7 cạnh có tổng out-degree bằng bao nhiêu? Tổng in-degree bằng bao nhiêu?

**Đáp án:** Cả hai đều bằng 7 vì mỗi cạnh có đúng một nguồn và một đích.

### Bài 4 — Xây incoming adjacency

Danh sách cạnh gồm (0,1), (0,2), (2,1), (1,3). Incoming adjacency của đỉnh 1 là gì?

**Đáp án:** [0, 2], vì có cạnh 0→1 và 2→1.

### Bài 5 — Đảo cạnh

Nếu G có cạnh 4→7, cạnh tương ứng trong \(G^R\) là gì?

**Đáp án:** 7→4. Tập đỉnh không đổi.

### Bài 6 — Ma trận chuyển vị

Nếu ma trận A lưu A[u][v]=1 khi có u→v, vị trí nào trong \(A^\mathsf{T}\) biểu diễn cạnh đảo v→u?

**Đáp án:** \(A^\mathsf{T}[v][u]=A[u][v]=1\).

### Bài 7 — Truy vấn tiền nhiệm

Chỉ lưu outgoing adjacency. Muốn tìm tất cả đỉnh có cạnh trực tiếp đi vào v, cách quét đơn giản tốn bao nhiêu?

**Đáp án:** O(V+E), vì phải xét các cạnh để tìm đích bằng v. Nếu có incoming adjacency, chi phí là O(deg⁻(v)).

### Bài 8 — Tìm đỉnh có thể tới đích

Muốn tìm mọi đỉnh có đường đi tới t trong đồ thị gốc, nên bắt đầu duyệt từ đâu và theo cạnh nào?

**Đáp án:** Bắt đầu tại t và duyệt incoming adjacency (tương đương outgoing adjacency của đồ thị đảo).

### Bài 9 — Đường đi ngắn nhất tới đích

Muốn tính khoảng cách từ mọi đỉnh tới t bằng Dijkstra, cần làm gì với cạnh và trọng số?

**Đáp án:** Đảo hướng mọi cạnh, giữ nguyên trọng số rồi chạy Dijkstra từ t trên đồ thị đảo; điều kiện trọng số không âm vẫn phải được thỏa.

### Bài 10 — Lưu hai chiều

Một đồ thị có E=1.000 cạnh và lưu cả outgoing lẫn incoming bằng list. Có bao nhiêu mục cạnh được lưu tổng cộng?

**Đáp án:** 2E=2.000 mục tham chiếu cạnh, chưa tính V danh sách và overhead.

### Bài 11 — CSR hay CSC

CSR của ma trận kề A thuận tiện cho truy vấn nào? CSC của A thuận tiện cho truy vấn nào?

**Đáp án:** CSR lưu theo hàng nên thuận tiện liệt kê outgoing neighbors; CSC lưu theo cột nên thuận tiện liệt kê incoming neighbors.

### Bài 12 — Cạnh song song

Trong multigraph có hai cạnh riêng biệt cùng hướng u→v. Khi lưu cả hai chiều bằng list, mỗi danh sách phải có bao nhiêu mục tương ứng?

**Đáp án:** outgoing[u] có hai mục v và incoming[v] có hai mục u; nếu cần phân biệt từng cạnh thì lưu cùng edge ID ở cả hai chiều.

---

**Ghi nhớ:** Với cạnh \(u\to v\), outgoing[u] chứa v còn incoming[v] chứa u. Incoming adjacency của G chính là outgoing adjacency của đồ thị đảo \(G^R\). Lưu cả hai chiều tốn khoảng hai mục tham chiếu cho mỗi cạnh nhưng giúp truy vấn tiền nhiệm trực tiếp trong O(deg⁻(v)); nếu chỉ cần một chiều, có thể xây transpose khi cần với O(V+E). Ma trận chuyển vị là \(A^\mathsf{T}\); CSR phù hợp với outgoing và CSC phù hợp với incoming. Luôn giữ nhất quán hai danh sách khi cập nhật và xác định rõ cách xử lý cạnh song song, self-loop và trọng số.
