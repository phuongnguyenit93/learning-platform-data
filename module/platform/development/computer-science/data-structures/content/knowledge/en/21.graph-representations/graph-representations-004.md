# Ma trận kề và chi phí theo số đỉnh

**Ma trận kề** (*adjacency matrix*) biểu diễn đồ thị bằng một bảng vuông có kích thước V × V, trong đó mỗi ô cho biết có cạnh từ đỉnh i tới đỉnh j hay không, hoặc lưu trọng số của cạnh đó. Vì vị trí của một cạnh được xác định trực tiếp bằng hai chỉ số, ma trận kề kiểm tra cạnh trong O(1), rất phù hợp khi đồ thị dày hoặc chương trình thường xuyên hỏi hai đỉnh có nối trực tiếp hay không. Đổi lại, ma trận luôn cần O(V²) ô nhớ, kể cả khi đồ thị chỉ có rất ít cạnh.

Bài thuộc chương **Biểu diễn đồ thị** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Ta sẽ xây dựng quy ước hàng/cột, phân biệt đồ thị có hướng và vô hướng, biểu diễn đồ thị có trọng số, xử lý cạnh song song và khuyên, phân tích chi phí thao tác theo số đỉnh V và số cạnh E, rồi cài đặt ma trận kề bằng Python. Trọng tâm là hiểu vì sao **nhiều thao tác của ma trận có chi phí phụ thuộc V thay vì E**, và khi nào lượng bộ nhớ O(V²) là một lựa chọn hợp lý.

## 1. Đồ thị và hai đại lượng V, E

Một đồ thị thường được ký hiệu:

\[
G=(V,E)
\]

Trong đó:

- **V** là tập đỉnh (*vertices*), đại diện cho đối tượng.
- **E** là tập cạnh (*edges*), đại diện cho quan hệ giữa các đối tượng.
- **|V|** là số đỉnh; trong bài ta viết gọn là V khi nói về kích thước.
- **|E|** là số cạnh; trong bài ta viết gọn là E.

Ví dụ, trong mạng xã hội, đỉnh có thể là người dùng và cạnh là quan hệ theo dõi. Trong bản đồ, đỉnh là giao lộ và cạnh là đoạn đường nối hai giao lộ. Trong mạng máy tính, đỉnh là thiết bị và cạnh là kết nối.

Ma trận kề đặt một hàng và một cột cho mỗi đỉnh. Do đó kích thước ma trận phụ thuộc **V × V**, không phụ thuộc trực tiếp số cạnh E.

## 2. Ý tưởng của ma trận kề

Với V đỉnh được đánh số từ 0 đến V − 1, ma trận kề A có V hàng và V cột:

\[
A[i][j]=
\begin{cases}
1 & \text{nếu có cạnh từ } i \text{ đến } j,\\
0 & \text{nếu không có cạnh.}
\end{cases}
\]

Ví dụ đồ thị vô hướng:

~~~text
       A ----- B
        \       |
         \      |
            C  |
             \ |
               D
~~~

Giả sử các cạnh là A—B, A—C, B—D và C—D. Theo thứ tự đỉnh A, B, C, D:

| A[i][j] | A | B | C | D |
| --- | ---: | ---: | ---: | ---: |
| **A** | 0 | 1 | 1 | 0 |
| **B** | 1 | 0 | 0 | 1 |
| **C** | 1 | 0 | 0 | 1 |
| **D** | 0 | 1 | 1 | 0 |

Ô ở hàng A, cột B bằng 1 vì có cạnh A—B. Ô hàng B, cột A cũng bằng 1 vì đồ thị vô hướng cho phép đi theo cả hai chiều.

## 3. Quy ước hàng và cột

Ta cần thống nhất một quy ước xuyên suốt:

- **Hàng i** là đỉnh nguồn.
- **Cột j** là đỉnh đích.
- A[i][j] mô tả cạnh **i → j**.

Với đồ thị vô hướng, i—j tương đương j—i nên:

\[
A[i][j]=A[j][i].
\]

Ma trận vô hướng đối xứng qua đường chéo chính.

Với đồ thị có hướng, i → j không có nghĩa là j → i. Vì vậy ma trận có thể không đối xứng.

~~~text
Đồ thị có hướng:

A ----> B
 \       ^
  \      |
   v     |
    C ---+

Các cạnh: A -> B, A -> C, C -> B

       A  B  C
A      0  1  1
B      0  0  0
C      0  1  0
~~~

Nếu đảo quy ước hàng/cột giữa các hàm, chương trình có thể vô tình đảo hướng cạnh. Vì vậy hãy ghi rõ hàng là nguồn và cột là đích trong tài liệu cũng như API.

## 4. Ma trận kề cho đồ thị vô hướng

Trong đồ thị vô hướng đơn, mỗi cạnh nối hai đỉnh khác nhau u và v được ghi ở cả hai ô:

~~~python
matrix[u][v] = 1
matrix[v][u] = 1
~~~

Ví dụ thêm cạnh B—D:

~~~text
Trước:
       A  B  C  D
A      0  1  1  0
B      1  0  0  0
C      1  0  0  1
D      0  0  1  0

Sau khi thêm B--D:
       A  B  C  D
A      0  1  1  0
B      1  0  0  1
C      1  0  0  1
D      0  1  1  0
~~~

Hai ô đối xứng phải luôn được cập nhật cùng nhau. Nếu chỉ ghi A[u][v] mà quên A[v][u], ma trận không còn biểu diễn đúng đồ thị vô hướng.

## 5. Ma trận kề cho đồ thị có hướng

Với đồ thị có hướng, một cạnh u → v chỉ cập nhật ô hàng u, cột v:

~~~python
matrix[u][v] = 1
~~~

Không tự động ghi matrix[v][u].

Ví dụ:

~~~text
Các cạnh: 0 -> 1, 0 -> 2, 2 -> 1

       0  1  2
0      0  1  1
1      0  0  0
2      0  1  0
~~~

Hàng 0 có hai số 1 nên đỉnh 0 có hai cạnh đi ra. Cột 1 có hai số 1 nên đỉnh 1 có hai cạnh đi vào.

Ma trận có hướng có thể bất đối xứng; đây là điều bình thường, không phải lỗi.

## 6. Đường chéo chính và cạnh khuyên

Ô A[i][i] biểu diễn cạnh nối đỉnh i với chính nó, gọi là **self-loop** hay cạnh khuyên.

- Nếu đồ thị không cho phép khuyên, các ô đường chéo luôn bằng 0 (hoặc giá trị đánh dấu không có cạnh).
- Nếu cho phép khuyên, A[i][i] biểu diễn khuyên tại i.
- Trong đồ thị có hướng, khuyên là cạnh i → i.
- Trong đồ thị vô hướng, khuyên là cạnh nối i với chính nó.

Khi tính bậc của đỉnh trong đồ thị vô hướng, một khuyên thường đóng góp **2** vào degree theo quy ước lý thuyết đồ thị. Vì thế nếu ma trận Boolean lưu A[i][i] = 1, công thức degree phải cộng thêm một lần nữa cho ô đường chéo. Nếu ứng dụng dùng quy ước riêng cho khuyên, cần ghi rõ.

## 7. Đồ thị có trọng số

Nếu mỗi cạnh mang một chi phí hoặc trọng số, thay vì 0/1 ta lưu trọng số:

\[
A[i][j]=
\begin{cases}
w(i,j) & \text{nếu có cạnh } i\to j,\\
\text{không có cạnh} & \text{nếu không có cạnh.}
\end{cases}
\]

Ví dụ:

~~~text
Các cạnh có trọng số:
A --5-- B
A --2-- C
B --4-- D
C --7-- D

       A    B    C    D
A    none   5    2   none
B      5  none none   4
C      2  none none   7
D    none  4    7   none
~~~

Trong bảng minh họa, `none` có nghĩa là không có cạnh. Không nên mặc định dùng trọng số 0 để biểu diễn không có cạnh, vì một cạnh có trọng số 0 vẫn có thể hợp lệ.

Các lựa chọn sentinel thường gặp:

- `None`: không có cạnh; giữ được trọng số 0 và cả giá trị số âm.
- `math.inf`: thuận tiện cho một số thuật toán đường đi ngắn; cần quy định rõ không dùng vô cực làm trọng số cạnh thực.
- Một giá trị ngoài miền trọng số đã cam kết, nếu miền đó được kiểm soát chặt.

Trong ví dụ Python của bài, ma trận có trọng số dùng `None` để biểu diễn không có cạnh.

## 8. Đếm bậc từ ma trận

### Đồ thị vô hướng

Với đồ thị đơn không có khuyên, degree của đỉnh i bằng tổng hàng i:

\[
degree(i)=\sum_{j=0}^{V-1} A[i][j].
\]

Nếu có khuyên và theo quy ước khuyên đóng góp 2:

\[
degree(i)=\sum_{j\ne i} A[i][j]+2A[i][i].
\]

### Đồ thị có hướng

- **Out-degree** là tổng hàng i: số cạnh đi ra từ i.
- **In-degree** là tổng cột i: số cạnh đi vào i.

\[
outdegree(i)=\sum_j A[i][j],\qquad
indegree(i)=\sum_j A[j][i].
\]

Một khuyên trong đồ thị có hướng đóng góp 1 vào out-degree và 1 vào in-degree của cùng đỉnh.

Với ma trận trọng số, tổng trọng số hàng/cột được gọi là weighted degree hoặc strength trong một số ngữ cảnh; nó khác số cạnh. Muốn đếm cạnh, phải kiểm tra ô có cạnh hay không thay vì cộng trọng số.

## 9. Cấu trúc dữ liệu và cách tra cứu

Với danh sách đỉnh có thể là chuỗi hoặc đối tượng, ta thường duy trì:

- `vertices`: mảng lưu thứ tự đỉnh.
- `index`: ánh xạ tên đỉnh sang chỉ số 0..V−1.
- `matrix`: ma trận V × V.
- `directed`: đồ thị có hướng hay vô hướng.
- `weighted`: ô ma trận lưu Boolean hay trọng số.

Khi gọi `add_edge("A", "B")`, ánh xạ `index` cho biết hai đỉnh nằm ở hàng/cột nào. Sau đó thao tác đọc/ghi ô ma trận là O(1).

Nếu đỉnh đã được đánh số nguyên liên tục, có thể bỏ dictionary `index` và dùng trực tiếp chỉ số. Nếu tên đỉnh tùy ý, dictionary giúp tra cứu chỉ số kỳ vọng O(1).

## 10. Cài đặt ma trận kề bằng Python

Lớp dưới đây hỗ trợ đồ thị có hướng/vô hướng và không trọng số/có trọng số. Đồ thị là **đồ thị đơn**: thêm lại một cạnh sẽ ghi đè trạng thái hoặc trọng số hiện tại, không tạo cạnh song song.

~~~python
class GraphMatrix:
    def __init__(self, vertices, directed=False, weighted=False):
        self.vertices = list(vertices)
        if len(set(self.vertices)) != len(self.vertices):
            raise ValueError("Tên đỉnh phải duy nhất")

        self.index = {
            vertex: i for i, vertex in enumerate(self.vertices)
        }
        self.directed = directed
        self.weighted = weighted

        absent = None if weighted else False
        n = len(self.vertices)
        self.matrix = [
            [absent for _ in range(n)]
            for _ in range(n)
        ]

    def _position(self, vertex):
        try:
            return self.index[vertex]
        except KeyError:
            raise KeyError(f"Đỉnh không tồn tại: {vertex!r}")

    def _present(self, value):
        return value is not None if self.weighted else bool(value)

    def add_edge(self, source, target, weight=1):
        i = self._position(source)
        j = self._position(target)
        if self.weighted and weight is None:
            raise ValueError("None được dành riêng để biểu diễn không có cạnh")
        value = weight if self.weighted else True

        self.matrix[i][j] = value
        if not self.directed:
            self.matrix[j][i] = value

    def remove_edge(self, source, target):
        i = self._position(source)
        j = self._position(target)
        absent = None if self.weighted else False

        self.matrix[i][j] = absent
        if not self.directed:
            self.matrix[j][i] = absent

    def has_edge(self, source, target):
        i = self._position(source)
        j = self._position(target)
        return self._present(self.matrix[i][j])

    def edge_value(self, source, target):
        i = self._position(source)
        j = self._position(target)
        value = self.matrix[i][j]
        if not self._present(value):
            return None
        return value

    def neighbors(self, vertex):
        i = self._position(vertex)
        result = []
        for j, value in enumerate(self.matrix[i]):
            if self._present(value):
                if self.weighted:
                    result.append((self.vertices[j], value))
                else:
                    result.append(self.vertices[j])
        return result

    def out_degree(self, vertex):
        i = self._position(vertex)
        return sum(self._present(value) for value in self.matrix[i])

    def in_degree(self, vertex):
        j = self._position(vertex)
        return sum(
            self._present(self.matrix[i][j])
            for i in range(len(self.vertices))
        )

    def degree_undirected(self, vertex):
        if self.directed:
            raise ValueError("degree_undirected chỉ dùng cho đồ thị vô hướng")

        i = self._position(vertex)
        degree = 0
        for j, value in enumerate(self.matrix[i]):
            if self._present(value):
                degree += 2 if i == j else 1
        return degree


g = GraphMatrix(["A", "B", "C", "D"], directed=False)
g.add_edge("A", "B")
g.add_edge("A", "C")
g.add_edge("B", "D")
g.add_edge("C", "D")

assert g.has_edge("A", "B")
assert g.has_edge("B", "A")
assert not g.has_edge("A", "D")
assert set(g.neighbors("A")) == {"B", "C"}
assert g.degree_undirected("A") == 2

weighted = GraphMatrix(["A", "B", "C"], weighted=True)
weighted.add_edge("A", "B", 0)  # Trọng số 0 vẫn là một cạnh.
weighted.add_edge("B", "C", 4)
assert weighted.has_edge("A", "B")
assert weighted.edge_value("A", "B") == 0
assert weighted.neighbors("B") == [("A", 0), ("C", 4)]
~~~

Ở đồ thị vô hướng, phương thức `degree_undirected` tính khuyên là 2. Với đồ thị có hướng, dùng riêng `out_degree` và `in_degree`. Lớp không tự thêm/xóa đỉnh; phần tiếp theo phân tích chi phí nếu cần thay đổi tập đỉnh.

## 11. Các thao tác cơ bản và chi phí theo V

Ma trận có sẵn vị trí cho mọi cặp đỉnh. Vì vậy:

| Thao tác | Chi phí với ma trận kề |
| --- | --- |
| Kiểm tra có cạnh u → v | O(1) |
| Lấy trọng số cạnh u → v | O(1) |
| Thêm cạnh | O(1) |
| Xóa cạnh | O(1) |
| Cập nhật trọng số | O(1) |
| Liệt kê hàng xóm của u | O(V) |
| Tính bậc bằng cách quét hàng/cột | O(V) |
| Duyệt toàn bộ ma trận | O(V²) |

Tra cứu cạnh là một phép truy cập trực tiếp `matrix[i][j]`. Nhưng để biết tất cả hàng xóm của u, ta phải kiểm tra mọi cột trong hàng u, kể cả khi chỉ có một cạnh đi ra. Đó là lý do liệt kê hàng xóm tốn O(V), không phải O(degree(u)).

Nếu chương trình thường xuyên hỏi một cạnh cụ thể, O(1) là lợi thế rõ ràng. Nếu chương trình thường xuyên duyệt hàng xóm của nhiều đỉnh trong đồ thị thưa, chi phí quét các ô trống có thể rất lớn.

## 12. Thêm đỉnh và xóa đỉnh

Ma trận kề có kích thước gắn với số đỉnh. Khi thay đổi V, phải thay đổi cả hàng và cột:

- **Thêm đỉnh:** cần thêm một hàng và một cột mới.
- **Xóa đỉnh:** cần bỏ hàng và cột tương ứng; chỉ số các đỉnh sau nó có thể phải cập nhật.

Với mảng hai chiều cấp phát lại thành một khối liên tục, thêm đỉnh có thể phải tạo ma trận mới và sao chép O(V²) ô. Với biểu diễn Python dạng list-of-lists có thể mở rộng từng hàng, ta có thể thêm một ô vào mỗi hàng và thêm hàng mới trong O(V) thao tác trung bình, dù cấp phát lại nội bộ của list vẫn có thể phát sinh. Xóa cột thường phải dịch các phần tử trong từng hàng, tổng cộng O(V²).

Do đó, khi số đỉnh thay đổi liên tục, cần cân nhắc chi phí cấp phát lại và việc ánh xạ tên đỉnh sang chỉ số. Nhiều hệ thống dùng ma trận cho tập đỉnh tương đối ổn định.

## 13. Duyệt BFS và DFS bằng ma trận

Với danh sách kề, BFS/DFS thường duyệt mỗi đỉnh và mỗi cạnh trong O(V + E). Với ma trận kề, khi xử lý một đỉnh u, ta quét toàn bộ V cột để tìm hàng xóm:

~~~python
from collections import deque


def bfs_matrix(graph, start):
    start_index = graph._position(start)
    n = len(graph.vertices)
    visited = [False] * n
    order = []

    queue = deque([start_index])
    visited[start_index] = True

    while queue:
        u = queue.popleft()
        order.append(graph.vertices[u])

        for v in range(n):
            if (
                graph._present(graph.matrix[u][v])
                and not visited[v]
            ):
                visited[v] = True
                queue.append(v)

    return order


def dfs_matrix(graph, start):
    start_index = graph._position(start)
    n = len(graph.vertices)
    visited = [False] * n
    order = []
    visited[start_index] = True
    order.append(graph.vertices[start_index])
    # Mỗi frame giữ đỉnh hiện tại và cột tiếp theo cần kiểm tra.
    stack = [(start_index, 0)]

    while stack:
        u, next_neighbor = stack[-1]

        while (
            next_neighbor < n
            and (
                not graph._present(graph.matrix[u][next_neighbor])
                or visited[next_neighbor]
            )
        ):
            next_neighbor += 1

        if next_neighbor == n:
            stack.pop()
            continue

        stack[-1] = (u, next_neighbor + 1)
        visited[next_neighbor] = True
        order.append(graph.vertices[next_neighbor])
        stack.append((next_neighbor, 0))

    return order
~~~

Mỗi đỉnh được lấy khỏi hàng đợi/ngăn xếp tối đa một lần, nhưng mỗi lần xử lý quét V ô. Trong trường hợp xấu nhất, BFS/DFS bằng ma trận tốn **O(V²)** thời gian và O(V) bộ nhớ phụ cho visited cùng queue/stack.

Nếu chỉ có một thành phần nhỏ được thăm, chi phí là O(V · V_r) với V_r là số đỉnh được xử lý, vì mỗi hàng được quét vẫn có V ô. Trong phân tích worst-case toàn đồ thị, V_r = V nên là O(V²).

## 14. Ma trận kề và danh sách kề

Hai biểu diễn phổ biến có trade-off khác nhau:

| Tiêu chí | Ma trận kề | Danh sách kề |
| --- | --- | --- |
| Bộ nhớ | O(V²) | O(V + E) |
| Kiểm tra cạnh u-v | O(1) | O(degree(u)) thường gặp |
| Thêm cạnh | O(1) | O(1) amortized nếu thêm đầu/cuối phù hợp |
| Xóa cạnh | O(1) | O(degree(u)) nếu phải tìm phần tử |
| Liệt kê hàng xóm | O(V) | O(degree(u)) |
| BFS/DFS | O(V²) | O(V + E) |
| Đồ thị dày | Thường phù hợp | Danh sách có thể chứa gần V² mục |
| Đồ thị thưa | Lãng phí nhiều ô trống | Thường tiết kiệm hơn |

Danh sách kề lưu trực tiếp các hàng xóm hiện có. Ma trận kề lưu cả những cặp **không có cạnh**. Vì vậy, danh sách kề thường tốt cho đồ thị thưa; ma trận thường hấp dẫn khi đồ thị dày hoặc cần tra cứu cạnh liên tục.

## 15. Độ dày của đồ thị và điểm hòa vốn

Với đồ thị vô hướng đơn không có khuyên, số cạnh tối đa là:

\[
E_{\max}=\frac{V(V-1)}2.
\]

Với đồ thị có hướng đơn không có khuyên:

\[
E_{\max}=V(V-1).
\]

Độ dày (density) có thể định nghĩa:

\[
\rho=\frac{E}{E_{\max}}.
\]

Khi \(\rho\) gần 1, phần lớn cặp đỉnh có cạnh; ma trận không lãng phí quá nhiều ô trống và truy cập cạnh O(1) rất tiện. Khi E nhỏ hơn nhiều so với V², ma trận chứa nhiều số 0 hoặc sentinel, còn danh sách kề chỉ lưu các cạnh thực.

Không có một ngưỡng density cố định áp dụng cho mọi hệ thống. Điểm hòa vốn phụ thuộc kích thước đỉnh, trọng số, kiểu container, cache, tần suất truy vấn cạnh và cách duyệt.

## 16. Phân tích bộ nhớ theo số đỉnh

Ma trận luôn chứa V² ô:

\[
Space(V)=O(V^2).
\]

Điều này đúng cả khi E = 0. Một đồ thị có 10.000 đỉnh cần 100.000.000 ô ma trận theo mô hình một ô cho mỗi cặp có thứ tự.

Nếu dùng mảng Boolean bit-packed, một ô có thể chỉ cần một bit (bỏ qua metadata và padding), nhưng vẫn cần O(V²) bit. Nếu dùng Python list-of-lists, mỗi ô thường là một tham chiếu đối tượng và mỗi hàng là một list riêng; chi phí thực tế lớn hơn đáng kể so với một ma trận bit.

Với ma trận trọng số, mỗi ô cần lưu giá trị số hoặc sentinel. Nếu dùng số thực 64-bit trong một mảng đặc, riêng payload có thể xấp xỉ 8V² byte; nếu dùng Python object, overhead có thể cao hơn nhiều.

Trước khi chọn ma trận, hãy ước lượng V² ô và kiểu lưu trữ thực tế. Tăng gấp đôi số đỉnh làm số ô tăng gấp bốn.

## 17. Một số thuật toán tận dụng ma trận

Ma trận kề phù hợp với thuật toán cần truy cập nhiều cặp đỉnh:

- **Floyd–Warshall:** thường dùng ma trận khoảng cách V × V, cập nhật qua từng đỉnh trung gian; thời gian O(V³), bộ nhớ O(V²).
- **Dijkstra bằng ma trận:** nếu chọn đỉnh chưa xử lý tiếp theo bằng quét tuyến tính, có thể đạt O(V²), phù hợp với đồ thị dày.
- **Tính lũy thừa ma trận kề:** với đại số thích hợp, phần tử của A^k liên quan số đường đi độ dài k giữa hai đỉnh; phép nhân ma trận thông thường có chi phí O(V³) mỗi lần.
- **Kiểm tra quan hệ trực tiếp:** đọc A[u][v] trong O(1).

Không phải thuật toán nào dùng ma trận cũng nhanh hơn danh sách kề. Dijkstra với heap và danh sách kề thường có lợi trên đồ thị thưa; Floyd–Warshall giải bài toán mọi cặp đỉnh và vốn có chi phí O(V³).

## 18. Cạnh song song và đa đồ thị

Ma trận Boolean chuẩn chỉ ghi có/không có cạnh. Nếu cùng một cặp đỉnh có nhiều cạnh song song, việc ghi `1` nhiều lần vẫn chỉ cho biết có cạnh; số lượng cạnh bị mất.

Các lựa chọn:

1. **Ma trận đếm:** A[u][v] lưu số cạnh song song.
2. **Ma trận trọng số tối ưu:** nếu chỉ cần cạnh rẻ nhất giữa hai đỉnh, lưu trọng số nhỏ nhất.
3. **Ma trận danh sách:** mỗi ô lưu danh sách các cạnh/ID/trọng số.
4. **Dùng danh sách kề:** thường tự nhiên hơn nếu đa đồ thị có nhiều cạnh song song.

Với đồ thị vô hướng, ô A[u][v] và A[v][u] phải lưu cùng thông tin đa cạnh. Nếu lưu danh sách cạnh trong từng ô, cần quy định liệu hai ô đối xứng có cùng tham chiếu hay có hai bản sao; tránh cập nhật một phía mà quên phía còn lại.

## 19. Lỗi thường gặp và cách kiểm tra

### Lỗi thường gặp

| Sai lầm | Hậu quả | Cách tránh |
| --- | --- | --- |
| Nhầm hàng là đích, cột là nguồn | Đọc sai hướng cạnh | Quy ước hàng nguồn, cột đích |
| Đồ thị vô hướng chỉ cập nhật một ô | Ma trận mất đối xứng | Ghi cả A[u][v] và A[v][u] |
| Đồ thị có hướng tự động ghi ô đối xứng | Tạo thêm cạnh ngược không tồn tại | Chỉ ghi A[u][v] |
| Dùng 0 làm sentinel trong đồ thị trọng số | Không biểu diễn được cạnh trọng số 0 | Dùng None hoặc sentinel ngoài miền |
| Cộng trọng số để tính degree | Trả tổng trọng số thay vì số cạnh | Đếm ô có cạnh |
| Không tính khuyên đúng quy ước | Degree vô hướng có thể thiếu 1 | Khuyên đóng góp 2 vào degree vô hướng |
| Cho rằng liệt kê hàng xóm là O(1) | Đánh giá sai vì phải quét cả hàng | Dùng O(V), trừ khi có chỉ mục phụ |
| Cho rằng BFS/DFS ma trận là O(V+E) | Bỏ qua việc quét các ô trống | Dùng O(V²) worst-case |
| Dùng ma trận cho đồ thị rất thưa mà không ước lượng V² | Lãng phí bộ nhớ | Cân nhắc danh sách kề |
| Cho rằng ma trận Boolean giữ được cạnh song song | Mất số lượng/trọng số từng cạnh | Dùng ma trận đếm hoặc cấu trúc đa cạnh |
| Coi trọng số âm là cạnh không tồn tại | Làm sai dữ liệu | Dùng sentinel riêng, không dựa vào dấu của trọng số |
| Đổi thứ tự đỉnh mà không cập nhật hàng/cột | Ánh xạ đỉnh sai | Quản lý vertices và index nhất quán |

### Checklist xác minh

Với một ma trận A:

1. Có đúng V hàng và mỗi hàng có đúng V ô.
2. `vertices` và `index` ánh xạ cùng một thứ tự.
3. Với đồ thị vô hướng, A[i][j] và A[j][i] biểu diễn cùng một cạnh/trọng số.
4. Với đồ thị có hướng, mỗi ô chỉ thể hiện đúng hướng hàng → cột.
5. Sentinel không nhầm với trọng số cạnh hợp lệ, đặc biệt là 0.
6. Ô đường chéo tuân theo chính sách self-loop.
7. Hàm degree phân biệt số cạnh và tổng trọng số.
8. Nếu hỗ trợ đa cạnh, kiểu dữ liệu ô ma trận phải giữ đủ thông tin cần thiết.

## 20. Quy trình chọn ma trận kề và câu hỏi tự kiểm tra

Khi quyết định dùng ma trận kề:

1. **Đếm số đỉnh V:** ước lượng V² ô và dung lượng theo kiểu lưu thực tế.
2. **Xác định hướng:** đồ thị vô hướng cần đối xứng; đồ thị có hướng không cần đối xứng.
3. **Xác định trọng số:** dùng Boolean cho đồ thị không trọng số; dùng số cùng sentinel rõ ràng cho đồ thị có trọng số.
4. **Định nghĩa khuyên và cạnh song song:** quyết định có hỗ trợ không và cách lưu.
5. **Xác định thao tác chính:** truy vấn cạnh O(1), liệt kê hàng xóm O(V), BFS/DFS O(V²).
6. **So sánh với danh sách kề:** cân nhắc E, density, bộ nhớ và tần suất thao tác.
7. **Giữ ánh xạ đỉnh ổn định:** cập nhật cả hàng/cột khi thay đổi tập đỉnh.
8. **Kiểm tra bất biến:** đối xứng khi vô hướng, đúng hướng khi có hướng, sentinel không xung đột.

### Câu hỏi tự kiểm tra

1. Vì sao ma trận kề có kích thước V × V?
2. A[i][j] biểu diễn cạnh nào theo quy ước hàng nguồn, cột đích?
3. Vì sao ma trận của đồ thị vô hướng đối xứng?
4. Vì sao ma trận của đồ thị có hướng có thể bất đối xứng?
5. Ô đường chéo biểu diễn điều gì?
6. Vì sao không nên dùng 0 làm sentinel cho ma trận trọng số?
7. Với đồ thị vô hướng không có khuyên, degree(i) được tính từ hàng i như thế nào?
8. Khuyên đóng góp bao nhiêu vào degree của đồ thị vô hướng?
9. Vì sao kiểm tra một cạnh O(1) nhưng liệt kê hàng xóm O(V)?
10. Vì sao BFS/DFS bằng ma trận có worst-case O(V²)?
11. Ma trận kề và danh sách kề khác nhau thế nào về bộ nhớ?
12. Độ dày của đồ thị liên quan ra sao tới lựa chọn biểu diễn?
13. Vì sao thêm đỉnh vào một ma trận có thể cần cấp phát lại nhiều ô?
14. Ma trận Boolean xử lý cạnh song song như thế nào và thông tin nào bị mất?
15. Khi nào Dijkstra dùng ma trận là lựa chọn hợp lý?

**Ghi nhớ:** ma trận kề lưu một ô cho mỗi cặp đỉnh có thứ tự, nên cần **O(V²) bộ nhớ**. Nó cho phép kiểm tra, thêm, xóa cạnh và đọc trọng số trong **O(1)**; đổi lại, liệt kê hàng xóm và BFS/DFS worst-case tốn **O(V)** cho mỗi hàng được quét và **O(V²)** cho toàn bộ đồ thị. Ma trận phù hợp khi đồ thị dày, tập đỉnh ổn định hoặc cần truy vấn cạnh nhanh; danh sách kề thường tiết kiệm hơn cho đồ thị thưa. Hãy xác định rõ hướng cạnh, sentinel trọng số, khuyên và cạnh song song trước khi cài đặt.
