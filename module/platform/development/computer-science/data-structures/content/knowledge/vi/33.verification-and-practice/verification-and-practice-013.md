# Phân tích một thiết kế sai do chọn cấu trúc không phù hợp

Một thiết kế có thể chạy đúng trên dữ liệu nhỏ nhưng thất bại khi dữ liệu tăng lên. Nguyên nhân đôi khi không nằm ở thuật toán hay một đoạn code chậm, mà ở **cấu trúc dữ liệu được chọn không khớp với workload**. Khi đó, tối ưu vài dòng code chỉ cải thiện bề mặt; chi phí lớn vẫn đến từ cách lưu và truy cập dữ liệu.

Bài này phân tích một lỗi thiết kế cụ thể: hệ thống định tuyến lưu mạng đường đi thưa bằng **ma trận kề** (*adjacency matrix*). Ma trận làm thao tác kiểm tra một cạnh rất nhanh, nhưng lãng phí bộ nhớ theo bình phương số đỉnh và khiến duyệt láng giềng phải quét cả một hàng. Với mạng có rất nhiều đỉnh nhưng mỗi đỉnh chỉ nối với vài đỉnh khác, đây là lựa chọn không phù hợp.

Ta sẽ xác định workload, lượng hóa chi phí, thay bằng danh sách kề (*adjacency list*) hoặc CSR tùy nhu cầu cập nhật, rồi kiểm chứng rằng thiết kế mới giữ nguyên kết quả tìm đường. Cuối bài, ta xây dựng một quy trình chung để phát hiện và sửa sai lầm chọn cấu trúc dữ liệu trong các hệ thống khác.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt lỗi thuật toán với lỗi chọn cấu trúc dữ liệu.
- Mô tả workload bằng số phần tử, số liên kết, mật độ và tần suất thao tác.
- Phân tích vì sao ma trận kề không phù hợp với đồ thị thưa quy mô lớn.
- So sánh ma trận kề, danh sách kề, hash-set láng giềng và CSR.
- Ước lượng bộ nhớ và độ phức tạp từ quy mô dữ liệu thực tế.
- Chọn cấu trúc theo thao tác chiếm ưu thế và yêu cầu cập nhật.
- Refactor từ ma trận kề sang danh sách kề mà vẫn giữ nguyên ý nghĩa đồ thị.
- Thiết kế kiểm thử để xác nhận kết quả trước và sau khi thay cấu trúc.
- Nhận biết trường hợp ma trận kề vẫn là lựa chọn tốt.
- Áp dụng quy trình phân tích này cho mảng, hash table, heap, cây và các cấu trúc khác.

## 1. Bối cảnh: mạng đường đi của một thành phố

Một dịch vụ định tuyến lưu mạng đường đi dưới dạng đồ thị:

- Mỗi đỉnh là một giao lộ.
- Mỗi cạnh là một đoạn đường nối hai giao lộ.
- Đồ thị có thể vô hướng nếu đường đi hai chiều, hoặc có hướng nếu có đường một chiều.
- Hệ thống thường chạy BFS để tìm đường ít cạnh nhất, hoặc Dijkstra nếu mỗi đoạn đường có trọng số.
- Dữ liệu mạng được nạp một lần, truy vấn nhiều lần và chỉ cập nhật theo từng đợt.

Giả sử hệ thống có:

\[
V=100\,000\quad\text{đỉnh},\qquad E=300\,000\quad\text{cạnh vô hướng}.
\]

Mỗi đỉnh trung bình chỉ có:

\[
\frac{2E}{V}=\frac{600\,000}{100\,000}=6
\]

láng giềng. Đây là đồ thị thưa: số cạnh tăng gần tuyến tính theo số đỉnh, trong khi số cặp đỉnh có thể có tăng theo bình phương.

Workload chính là duyệt các láng giềng và chạy tìm đường trên nhiều nguồn. Kiểm tra “u có nối với v không?” cũng có ích, nhưng không phải thao tác duy nhất và không đủ để quyết định cấu trúc.

## 2. Thiết kế sai: lưu đồ thị bằng ma trận kề

Ma trận kề dùng một mảng hai chiều `matrix[u][v]`:

- `True` nếu có cạnh từ u đến v.
- `False` nếu không có cạnh.
- Với đồ thị vô hướng, thêm cạnh (u,v) phải đặt cả `matrix[u][v]` và `matrix[v][u]`.

Một bản cài đặt đơn giản:

~~~python
class MatrixGraph:
    def __init__(self, vertex_count):
        self.n = vertex_count
        self.matrix = [
            [False] * vertex_count
            for _ in range(vertex_count)
        ]

    def add_edge(self, u, v):
        self.matrix[u][v] = True
        self.matrix[v][u] = True

    def has_edge(self, u, v):
        return self.matrix[u][v]

    def neighbors(self, u):
        return [
            v for v in range(self.n)
            if self.matrix[u][v]
        ]
~~~

Với đồ thị nhỏ hoặc dày, cách này dễ hiểu và có một lợi thế rõ ràng: kiểm tra cạnh bằng một lần truy cập mảng, O(1).

Vấn đề xuất hiện khi dùng cùng thiết kế cho mạng có 100.000 đỉnh nhưng chỉ 300.000 cạnh. Ma trận phải cấp chỗ cho mọi cặp đỉnh, kể cả hầu hết cặp không có đường nối.

### BFS bị ảnh hưởng như thế nào?

Một BFS trên ma trận thường viết:

~~~python
from collections import deque


def bfs_matrix(graph, source):
    distance = [-1] * graph.n
    distance[source] = 0
    queue = deque([source])

    while queue:
        u = queue.popleft()
        for v in range(graph.n):
            if graph.matrix[u][v] and distance[v] == -1:
                distance[v] = distance[u] + 1
                queue.append(v)

    return distance
~~~

Với mỗi đỉnh được thăm, vòng lặp kiểm tra tất cả V cột. Nếu đồ thị liên thông và BFS thăm hầu hết đỉnh, số lần kiểm tra xấp xỉ V², dù mỗi đỉnh chỉ có vài láng giềng thực sự.

Thiết kế này có thể đúng về kết quả, nhưng chi phí thực thi không tương xứng với lượng cạnh thực tế.

## 3. Chẩn đoán: workload và cấu trúc đang lệch nhau

Câu hỏi cần đặt ra không phải “ma trận kề có phải cấu trúc tốt không?”, mà là “ma trận kề có tốt cho workload này không?”.

| Đặc điểm | Workload của mạng đường đi | Ma trận kề |
|---|---|---|
| Số đỉnh | Rất lớn | Tạo V² ô |
| Số cạnh | Thưa, gần O(V) | Không giảm số ô khi ít cạnh |
| Duyệt láng giềng | Rất thường xuyên | Quét toàn bộ V cột |
| Kiểm tra một cạnh | Có dùng | O(1), rất tốt |
| Cập nhật cạnh | Theo đợt | O(1) |
| Giới hạn bộ nhớ | Chặt | O(V²) |

Ma trận kề tối ưu một số thao tác riêng lẻ, nhưng workload cần duyệt các cạnh hiện có. Chi phí chính bị chi phối bởi những ô không có cạnh.

Đây là dấu hiệu của lỗi chọn cấu trúc: ta đã tối ưu thao tác phụ (kiểm tra một cạnh) bằng cách làm thao tác chính (duyệt láng giềng) và bộ nhớ trở nên đắt đỏ.

## 4. Lượng hóa bộ nhớ bị lãng phí

Với V=100.000:

\[
V^2=10^{10}\text{ ô}.
\]

Một vài cách biểu diễn cho thấy mức chi phí khác nhau:

| Biểu diễn ma trận | Ước lượng dung lượng phần dữ liệu |
|---|---:|
| 1 byte mỗi ô | 10 GB |
| Bit đóng gói, 1 bit mỗi ô | 1,25 GB |
| Python list-of-lists | Khoảng 80 GB chỉ riêng các ô tham chiếu 8 byte |

Trong Python, `[[False] * n for _ in range(n)]` lưu tham chiếu đến singleton `False` trong từng ô. Không phải mỗi ô tạo một object boolean riêng, nhưng mỗi ô vẫn cần một slot tham chiếu. Vì thế 10¹⁰ slot tham chiếu đã xấp xỉ 80 GB, chưa kể list header, dung lượng dư và các cấu trúc khác của chương trình.

Nếu đồ thị vô hướng có 300.000 cạnh, danh sách kề cần lưu khoảng 600.000 đầu mút. Một CSR dùng offset 64-bit và neighbor ID 32-bit có phần mảng chính khoảng:

- Offsets: (V+1)×8 ≈ 0,8 MB.
- Neighbor IDs: 2E×4 = 2,4 MB.
- Tổng khoảng 3,2 MB, chưa tính metadata hoặc trọng số cạnh.

Danh sách kề bằng Python có overhead object lớn hơn CSR, nhưng vẫn lưu theo số đỉnh và số cạnh thay vì V². Con số thực tế phụ thuộc kiểu container, cách cấp phát và có lưu trọng số hay không.

### Mật độ đồ thị

Với đồ thị vô hướng đơn, mật độ có thể tính:

\[
\rho=\frac{2E}{V(V-1)}.
\]

Ở ví dụ này, mật độ xấp xỉ 0,00006, tức 0,006%. Phần lớn ô ma trận là false. Ta đang trả chi phí cho một không gian khả năng rất lớn trong khi chỉ có một số nhỏ liên kết thực sự.

## 5. Hậu quả về thời gian: O(V²) thay vì O(V+E)

| Thao tác | Ma trận kề | Danh sách kề |
|---|---:|---:|
| Bộ nhớ | O(V²) | O(V+E) |
| Kiểm tra cạnh (u,v) | O(1) | O(deg(u)) với list |
| Duyệt láng giềng của u | O(V) | O(deg(u)) |
| BFS | O(V²) | O(V+E) |
| Thêm cạnh | O(1) | O(1) amortized khi append |
| Xóa cạnh | O(1) | O(deg(u)+deg(v)) với list đơn giản |

`deg(u)` là số láng giềng của đỉnh u. BFS với danh sách kề chỉ duyệt mỗi đỉnh và mỗi cạnh một số lần hằng số, nên O(V+E).

Với đồ thị thưa, E gần O(V), do đó BFS danh sách kề gần O(V). Ma trận vẫn phải quét V cột cho mỗi đỉnh được xử lý, nên BFS gần O(V²).

Nếu cần kiểm tra cạnh thường xuyên, có thể dùng `set` láng giềng thay cho list. Khi đó kiểm tra membership có thời gian kỳ vọng O(1), đổi lại bộ nhớ và overhead hash lớn hơn. Không nên thêm set một cách tự động nếu workload chủ yếu là duyệt và cần lưu trữ gọn.

## 6. Thiết kế phù hợp hơn: danh sách kề

Danh sách kề lưu các láng giềng hiện có của từng đỉnh:

\[
adj[u]=\{v\mid (u,v)\in E\}.
\]

Với đồ thị vô hướng, mỗi cạnh được lưu ở hai danh sách. Với đồ thị có hướng, chỉ lưu ở danh sách của đỉnh nguồn.

Một bản cài đặt đơn giản cho đồ thị vô hướng đơn:

~~~python
from collections import deque


class ListGraph:
    def __init__(self, vertex_count):
        self.n = vertex_count
        self.adj = [[] for _ in range(vertex_count)]

    def add_edge(self, u, v):
        self._check_vertex(u)
        self._check_vertex(v)
        self.adj[u].append(v)
        self.adj[v].append(u)

    def _check_vertex(self, u):
        if not 0 <= u < self.n:
            raise IndexError("vertex out of range")

    def neighbors(self, u):
        self._check_vertex(u)
        return self.adj[u]

    def bfs(self, source):
        self._check_vertex(source)
        distance = [-1] * self.n
        distance[source] = 0
        queue = deque([source])

        while queue:
            u = queue.popleft()
            for v in self.adj[u]:
                if distance[v] == -1:
                    distance[v] = distance[u] + 1
                    queue.append(v)

        return distance
~~~

Danh sách kề chỉ lưu những liên kết tồn tại. Với workload duyệt láng giềng, vòng lặp chạy đúng `deg(u)` lần thay vì V lần.

Đoạn code trên giả định đầu vào không có cạnh trùng và không yêu cầu xóa cạnh nhanh. Nếu dữ liệu có thể chứa duplicate hoặc cần kiểm tra cạnh thường xuyên, phải chọn chính sách phù hợp và điều chỉnh container.

## 7. Chọn list, set hay CSR cho danh sách kề?

“Danh sách kề” là một mô hình lưu trữ; container cụ thể phụ thuộc workload.

| Biến thể | Ưu điểm | Chi phí/giới hạn | Phù hợp khi |
|---|---|---|---|
| `list[list[int]]` | Duyệt nhanh, gọn hơn set trong Python | Kiểm tra/xóa một láng giềng cần quét | Duyệt BFS/DFS nhiều, cập nhật append |
| `list[set[int]]` | Membership kỳ vọng O(1), tự loại cạnh trùng | Tốn bộ nhớ và overhead hash | Cần hỏi cạnh có tồn tại thường xuyên |
| CSR (Compressed Sparse Row) | Dữ liệu liên tục, gọn, cache locality tốt | Khó thêm/xóa cạnh riêng lẻ; thường rebuild | Đồ thị lớn, tĩnh hoặc cập nhật theo batch |
| Ma trận bit/ma trận kề | Kiểm tra cạnh O(1), duyệt hàng tuần tự | O(V²) bit/ô | Đồ thị dày hoặc V nhỏ |

### CSR là gì?

CSR lưu toàn bộ neighbor ID trong một mảng `neighbors`, còn `offsets[u]` và `offsets[u+1]` xác định đoạn láng giềng của u:

~~~text
offsets:   [0, 2, 3, 5, 6]
neighbors: [1, 3, 0, 0, 2, 1]

Đỉnh 0 -> neighbors[0:2] = [1, 3]
Đỉnh 1 -> neighbors[2:3] = [0]
Đỉnh 2 -> neighbors[3:5] = [0, 2]
Đỉnh 3 -> neighbors[5:6] = [1]
~~~

Ví dụ này chỉ minh họa cách chia đoạn; một đồ thị thực cần bảo đảm dữ liệu neighbors và offsets nhất quán với các cạnh đầu vào.

CSR phù hợp khi đồ thị ít thay đổi và cần duyệt rất nhiều lần. Vì láng giềng của một đỉnh nằm liên tiếp trong bộ nhớ, CPU có thể tận dụng cache locality tốt hơn so với nhiều list/set rời rạc.

## 8. Cùng một bài toán, hai thuật toán BFS

Ma trận và danh sách kề có thể cho cùng kết quả BFS nếu biểu diễn cùng một đồ thị. Khác biệt là lượng công việc cần thực hiện.

~~~python
from collections import deque


def bfs_adjacency_list(adjacency, source):
    n = len(adjacency)
    distance = [-1] * n
    distance[source] = 0
    queue = deque([source])

    while queue:
        u = queue.popleft()
        for v in adjacency[u]:
            if distance[v] == -1:
                distance[v] = distance[u] + 1
                queue.append(v)

    return distance


def bfs_adjacency_matrix(matrix, source):
    n = len(matrix)
    distance = [-1] * n
    distance[source] = 0
    queue = deque([source])

    while queue:
        u = queue.popleft()
        for v, connected in enumerate(matrix[u]):
            if connected and distance[v] == -1:
                distance[v] = distance[u] + 1
                queue.append(v)

    return distance


adjacency = [
    [1, 2],
    [0, 3],
    [0, 3],
    [1, 2],
]

matrix = [
    [False, True,  True,  False],
    [True,  False, False, True ],
    [True,  False, False, True ],
    [False, True,  True,  False],
]

assert bfs_adjacency_list(adjacency, 0) == [0, 1, 1, 2]
assert bfs_adjacency_matrix(matrix, 0) == [0, 1, 1, 2]
~~~

Với ví dụ nhỏ, cả hai đều nhanh và cho kết quả giống nhau. Điều đó không chứng minh hai thiết kế có khả năng mở rộng như nhau. Độ phức tạp mới cho thấy khác biệt khi V tăng và E vẫn thưa.

Một phép kiểm chứng tốt nên so sánh kết quả trên cùng dữ liệu, rồi đo riêng thời gian và bộ nhớ ở nhiều quy mô. Không suy ra hiệu năng quy mô lớn chỉ từ một ví dụ bốn đỉnh.

## 9. Refactor mà không làm thay đổi ý nghĩa dữ liệu

Khi thay ma trận bằng danh sách kề, mục tiêu là thay biểu diễn, giữ nguyên đồ thị logic.

Một quy trình an toàn:

1. Chốt quy ước: đồ thị có hướng hay vô hướng; có cho phép self-loop, cạnh song song và trọng số không.
2. Viết bộ chuyển đổi từ ma trận sang danh sách kề.
3. Kiểm tra số cạnh trước và sau chuyển đổi.
4. Kiểm tra tính đối xứng nếu là đồ thị vô hướng.
5. Chạy cùng các truy vấn trên hai biểu diễn cho tập dữ liệu nhỏ.
6. So sánh kết quả BFS/DFS hoặc đường đi trên dữ liệu chuẩn.
7. Chạy benchmark với dữ liệu có V và E gần workload thật.
8. Chuyển reader/writer sang cấu trúc mới.
9. Chỉ bỏ ma trận cũ sau khi kết quả và số liệu vận hành được xác nhận.

Với đồ thị vô hướng đơn, số phần tử láng giềng trong tất cả danh sách phải bằng 2E. Với đồ thị có hướng, tổng số phần tử bằng E. Đây là một kiểm tra đơn giản nhưng bắt được nhiều lỗi chuyển đổi.

### Không giữ hai bản sao mãi mãi

Trong giai đoạn chuyển đổi có thể tạm giữ cả hai biểu diễn để đối chiếu, nhưng khi đã xác nhận xong nên giải phóng ma trận cũ. Nếu giữ cả ma trận và danh sách kề vô thời hạn, ta không thu được lợi ích bộ nhớ mong muốn.

## 10. Kiểm chứng tính đúng đắn bằng bất biến và kiểm thử

Sau khi thay cấu trúc, cần kiểm tra cả bất biến của biểu diễn lẫn hành vi thuật toán.

### Bất biến của danh sách kề

Với đồ thị vô hướng đơn:

- Mọi đỉnh u có danh sách láng giềng hợp lệ.
- Mỗi v trong `adj[u]` nằm trong miền 0..V−1.
- Nếu v thuộc `adj[u]`, thì u cũng thuộc `adj[v]`.
- Không có duplicate trong mỗi danh sách nếu mô hình không cho cạnh song song.
- Tổng độ dài các danh sách bằng 2E.

Với đồ thị có hướng, không yêu cầu tính đối xứng và tổng độ dài bằng E.

### Các nhóm test nên có

| Nhóm | Ví dụ | Lỗi có thể phát hiện |
|---|---|---|
| Đồ thị rỗng | V đỉnh, không cạnh | Truy cập ngoài miền, giả định có cạnh |
| Một đỉnh | V=1 | Self-loop và biên |
| Đường thẳng | 0—1—2—3 | Sai duyệt hoặc sai khoảng cách |
| Ngôi sao | Một hub nối nhiều lá | Xử lý đỉnh bậc cao |
| Nhiều thành phần | Hai nhóm không nối nhau | Đỉnh không reachable |
| Đồ thị dày | Gần đủ mọi cạnh | Chi phí và lựa chọn biểu diễn |
| Cạnh song song | Hai cạnh cùng cặp đầu mút | Chính sách duplicate |
| Self-loop | (u,u) | Quy ước cạnh tự nối |

### Kiểm thử đối chiếu

Trên các đồ thị nhỏ được sinh ngẫu nhiên:

1. Tạo một tập cạnh chuẩn.
2. Dựng cả ma trận và danh sách kề từ cùng tập cạnh.
3. Chạy BFS từ từng nguồn.
4. So sánh mảng khoảng cách.
5. Kiểm tra bất biến đối xứng và số cạnh.

Ma trận có thể được dùng làm implementation tham chiếu đơn giản cho test nhỏ, dù không dùng trong hệ thống lớn. Đây là một cách tận dụng cấu trúc không phù hợp cho production nhưng hữu ích làm oracle kiểm thử ở quy mô nhỏ.

## 11. Khi nào ma trận kề vẫn là lựa chọn đúng?

Không nên biến kết luận của case study thành quy tắc “không dùng ma trận kề”. Ma trận phù hợp khi:

- V nhỏ, nên V² ô vẫn nằm thoải mái trong ngân sách bộ nhớ.
- Đồ thị dày, số cạnh gần V².
- Truy vấn kiểm tra cạnh có tần suất cao và cần O(1).
- Thuật toán thường quét toàn bộ hàng hoặc toàn bộ cặp đỉnh.
- Bitset/ma trận đóng gói cho phép xử lý nhiều cạnh song song bằng phép toán bit.

Ví dụ, đồ thị tương tác giữa vài trăm thiết bị có thể đủ nhỏ để ma trận kề rất đơn giản. Với V=500, ma trận boolean chỉ có 250.000 ô; chi phí này thường dễ chấp nhận.

Cấu trúc tốt phụ thuộc quy mô và workload. Cùng một loại dữ liệu có thể cần biểu diễn khác nhau ở giai đoạn ingest, xử lý và lưu trữ.

## 12. Các ví dụ khác về chọn sai cấu trúc dữ liệu

Bài học từ đồ thị có thể áp dụng cho các cấu trúc khác:

| Workload | Lựa chọn dễ gây lỗi | Vấn đề | Cấu trúc nên cân nhắc |
|---|---|---|---|
| FIFO với nhiều lần pop đầu | Python list | Xóa đầu O(n) do dịch phần tử | Queue/deque |
| Tra cứu theo ID nhiều | Quét list | Tìm kiếm O(n) | Hash map |
| Lấy min liên tục | Sắp xếp lại list sau mỗi lần thêm | Chi phí sort lặp lại | Min-heap |
| Cập nhật ưu tiên theo ID | Heap không có chỉ mục | Tìm phần tử O(n) | Indexed heap |
| Truy vấn tổng prefix/điểm | Quét toàn mảng mỗi lần | O(n) mỗi truy vấn | Fenwick tree hoặc segment tree |
| Membership trên tập thay đổi | List | Kiểm tra O(n) | Hash set |
| Dữ liệu tĩnh, truy vấn đoạn tần suất/kth | Sắp xếp lại từng đoạn | Tốn thời gian mỗi truy vấn | Wavelet tree hoặc cấu trúc offline phù hợp |

Không chọn cấu trúc chỉ vì tên gọi quen thuộc. Hãy nhìn vào thao tác thực tế và cận chi phí của thao tác đó.

## 13. Quy trình ra quyết định khi thiết kế cấu trúc dữ liệu

Trước khi chọn cấu trúc, hãy ghi rõ:

**1. Dữ liệu có quy mô nào?**

- Số phần tử n.
- Số liên kết E hoặc số khóa phân biệt.
- Miền giá trị và phân phối.
- Mức tăng trưởng dự kiến.

**2. Những thao tác nào xuất hiện?**

- Truy cập theo index.
- Tra cứu theo key.
- Thêm, xóa, cập nhật.
- Lấy min/max.
- Duyệt láng giềng.
- Truy vấn đoạn hoặc lịch sử.

**3. Tần suất tương đối của thao tác?**

Một cấu trúc có thể làm insert nhanh nhưng query chậm. Nếu workload đọc nhiều hơn ghi hàng nghìn lần, trade-off có thể khác với hệ thống ghi liên tục.

**4. Giới hạn tài nguyên nào quan trọng?**

- Bộ nhớ chính.
- Số lần đọc/ghi đĩa.
- Cache locality.
- Độ trễ p95/p99.
- Chi phí cấp phát và garbage collection.

**5. Bất biến nào phải được duy trì?**

Ví dụ heap-order, tính đối xứng của đồ thị vô hướng, uniqueness của key, hoặc prefix sum nhất quán.

**6. Có lựa chọn nào đơn giản hơn đáp ứng đủ không?**

Đừng thêm index, cache hoặc cấu trúc phụ nếu workload chưa cần. Mỗi cấu trúc phụ cũng tạo ra một bất biến đồng bộ cần kiểm tra.

## 14. Cách đọc số liệu benchmark đúng

Benchmark phải phản ánh workload, không chỉ đo một thao tác thuận lợi cho cấu trúc được chọn.

Với case study đồ thị, nên đo:

- Thời gian build từ cùng danh sách cạnh.
- Peak memory sau khi build.
- Thời gian BFS trên nhiều nguồn.
- Thời gian kiểm tra một cạnh nếu thao tác đó quan trọng.
- Chi phí thêm/xóa cạnh nếu đồ thị thay đổi.
- Thời gian chuyển đổi và chi phí duy trì hai biểu diễn trong giai đoạn migration.

Giữ cố định:

- Cùng tập đỉnh và cạnh.
- Cùng thuật toán và quy tắc xử lý cạnh.
- Cùng phiên bản runtime và môi trường.
- Warm-up và số lần lặp đủ để giảm nhiễu.
- Báo median và phân vị cao thay vì chỉ lấy một lần chạy tốt nhất.

Không nên ghi một con số benchmark chưa đo thành kết luận. Phân tích Big-O giúp dự đoán xu hướng; benchmark trên workload thật xác nhận hằng số, cache và overhead implementation.

## 15. Các lỗi thường gặp khi sửa thiết kế

1. **Chỉ nhìn một thao tác:** chọn ma trận vì kiểm tra cạnh O(1), bỏ qua BFS và bộ nhớ.
2. **Không ước lượng quy mô:** O(V²) có vẻ chấp nhận được ở 100 đỉnh nhưng không còn như vậy ở 100.000 đỉnh.
3. **Nhầm số đỉnh với số cạnh:** đồ thị thưa có rất nhiều cặp không liên kết.
4. **Chọn adjacency list nhưng dùng container sai:** list không tối ưu membership; set tốn overhead khi chỉ cần duyệt.
5. **Không xác định cạnh song song:** list có thể chứa duplicate trong khi set tự loại chúng.
6. **Quên quy tắc đồ thị vô hướng:** thêm cạnh một phía làm mất tính đối xứng.
7. **Chuyển đổi nhưng không đếm lại cạnh:** dữ liệu có thể bị thiếu hoặc nhân đôi.
8. **Chỉ test trên đồ thị nhỏ:** không thấy được chi phí V².
9. **Chỉ benchmark BFS:** bỏ qua build, cập nhật cạnh và membership nếu chúng quan trọng.
10. **Tối ưu vi mô trước khi sửa cấu trúc:** giảm vài phép toán không thay được cận O(V²).
11. **Dùng CSR cho dữ liệu cần cập nhật từng cạnh liên tục:** chi phí rebuild có thể không phù hợp.
12. **Kết luận ma trận luôn xấu:** đồ thị dày hoặc nhỏ vẫn có thể hưởng lợi từ ma trận.
13. **Không xác định giới hạn tài nguyên:** thiết kế có thể nhanh nhưng vượt bộ nhớ máy.
14. **Thay cấu trúc nhưng đổi ngữ nghĩa:** xử lý self-loop, cạnh song song hoặc hướng cạnh khác với hệ thống cũ.
15. **Giữ cả hai biểu diễn vô thời hạn:** migration xong nhưng vẫn chịu chi phí bộ nhớ cũ.

## 16. Bài tập tự kiểm tra

**Câu 1.** Với V=100.000 và E=300.000 cạnh vô hướng, vì sao đây là đồ thị thưa?

**Câu 2.** Ma trận kề cần bao nhiêu ô khi có V đỉnh?

**Câu 3.** Vì sao BFS trên ma trận kề có thể tốn O(V²) dù E chỉ là O(V)?

**Câu 4.** Với đồ thị vô hướng, vì sao tổng độ dài các danh sách kề bằng 2E?

**Câu 5.** Khi nào dùng `list[set[int]]` thay cho `list[list[int]]`?

**Câu 6.** CSR tiết kiệm bộ nhớ và tăng locality bằng cách nào? Đổi lại, nó khó ở thao tác nào?

**Câu 7.** Nếu cần kiểm tra cạnh O(1) nhưng cũng duyệt láng giềng thường xuyên, có thể chọn những phương án nào?

**Câu 8.** Vì sao ma trận kề vẫn hợp lý với đồ thị dày hoặc V nhỏ?

**Câu 9.** Khi chuyển từ ma trận sang danh sách kề, cần xác minh những bất biến nào?

**Câu 10.** Vì sao phải so sánh kết quả BFS trên cùng dữ liệu trước và sau refactor?

**Câu 11.** Nêu một ví dụ khác mà workload cho thấy nên đổi cấu trúc dữ liệu.

**Câu 12.** Vì sao không nên kết luận hiệu năng chỉ từ một lần benchmark?

### Gợi ý đáp án

1. Mật độ \(\rho=2E/(V(V-1))\) rất nhỏ; mỗi đỉnh trung bình chỉ có 6 láng giềng.
2. V² ô.
3. Với mỗi đỉnh được thăm, BFS quét toàn bộ V cột để tìm láng giềng, nên tổng có thể là V².
4. Mỗi cạnh vô hướng (u,v) được lưu ở cả adj[u] và adj[v].
5. Khi cần membership theo láng giềng thường xuyên hoặc cần tự loại cạnh trùng; đổi lại tốn bộ nhớ hơn.
6. CSR dùng mảng offsets và neighbors liên tục; thêm/xóa cạnh riêng lẻ khó vì có thể phải dịch hoặc rebuild vùng lưu trữ.
7. Dùng adjacency set, hoặc giữ ma trận bit nếu V đủ nhỏ; lựa chọn phụ thuộc bộ nhớ và tần suất thao tác.
8. Vì V² vẫn nhỏ hoặc phần lớn cặp đỉnh có cạnh; kiểm tra cạnh O(1) có thể đáng giá.
9. ID đỉnh hợp lệ, tính đối xứng với đồ thị vô hướng, số cạnh đúng, chính sách self-loop/duplicate nhất quán và kết quả duyệt không đổi.
10. Để xác nhận refactor chỉ thay biểu diễn, không làm thay đổi ý nghĩa đồ thị hoặc kết quả thuật toán.
11. FIFO nhiều pop đầu nên dùng deque thay list; hoặc cập nhật ưu tiên theo ID nên dùng indexed heap thay heap không chỉ mục.
12. Kết quả một lần chạy bị ảnh hưởng bởi warm-up, cache, tải hệ thống và nhiễu; cần nhiều lần đo cùng workload và báo phân vị phù hợp.

## Ghi nhớ

Một cấu trúc dữ liệu phải được chọn theo quy mô, phân phối dữ liệu, thao tác và tần suất truy cập thực tế. Trong case study này, ma trận kề làm kiểm tra cạnh O(1), nhưng với đồ thị thưa lớn, nó tốn O(V²) bộ nhớ và khiến BFS tốn O(V²). Danh sách kề giảm bộ nhớ xuống O(V+E) và BFS xuống O(V+E); CSR phù hợp hơn khi đồ thị lớn, tĩnh và cần lưu trữ tuần tự gọn.

Sửa thiết kế không chỉ là thay container. Cần giữ nguyên ngữ nghĩa đồ thị, xác minh bất biến, đối chiếu kết quả thuật toán và benchmark theo workload. Ma trận vẫn phù hợp với đồ thị nhỏ hoặc dày; adjacency list phù hợp với đồ thị thưa cần cập nhật; CSR phù hợp với dữ liệu tĩnh và truy cập theo page/cache. Hãy chọn cấu trúc từ bằng chứng về workload, rồi kiểm chứng cả tính đúng đắn lẫn chi phí.
