# Khuyên, cạnh song song và yêu cầu biểu diễn đa đồ thị

Một đồ thị đơn chỉ cho phép tối đa một cạnh giữa một cặp đỉnh và không cho phép khuyên. Nhưng nhiều bài toán thực tế cần biểu diễn nhiều quan hệ khác nhau giữa cùng hai đỉnh, hoặc một quan hệ nối một đỉnh với chính nó. Ví dụ, hai thành phố có thể được nối bởi nhiều chuyến tàu khác nhau; một máy chủ có thể có nhiều kết nối độc lập tới chính nó; một mạng giao thông có thể có nhiều tuyến đường trùng hai đầu mút nhưng khác chi phí hoặc hãng khai thác.

Một cấu trúc dữ liệu chỉ lưu tập đỉnh kề thường làm mất thông tin này. Nếu lưu láng giềng bằng set hoặc một ma trận boolean, các cạnh song song bị gộp thành một quan hệ duy nhất. Muốn biểu diễn đúng **đa đồ thị**, ta phải quyết định mỗi cạnh có định danh riêng hay không, khuyên được tính bậc thế nào, và mỗi kiểu biểu diễn lưu multiplicity ra sao.

Bài thuộc chương **Biểu diễn đồ thị** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; trọng tâm là **bất biến, thao tác và độ phức tạp thời gian/bộ nhớ**. Bài này phân biệt đồ thị đơn với đa đồ thị, định nghĩa khuyên và cạnh song song, phân tích bậc đỉnh, so sánh edge list, adjacency list, adjacency matrix và incidence matrix, rồi trình bày cách thiết kế API giữ nguyên từng cạnh.

## 1. Đồ thị đơn và đa đồ thị

Đồ thị có tập đỉnh V và tập cạnh E. Mỗi cạnh liên kết một hoặc hai đầu mút tùy đồ thị có hướng hay vô hướng.

**Đồ thị đơn (simple graph)** có hai hạn chế:

- Không có khuyên.
- Giữa hai đỉnh không có nhiều hơn một cạnh.

Trong đồ thị vô hướng, cạnh nối u và v là cặp không thứ tự {u,v}. Vì vậy {u,v} và {v,u} là cùng một cạnh.

Trong đồ thị có hướng, cạnh là cung có thứ tự (u,v), đi từ u tới v. Cung (u,v) và (v,u) là hai cung khác nhau; đồ thị đơn có hướng vẫn không cho phép lặp lại cùng một cung và không cho phép khuyên nếu dùng định nghĩa simple digraph phổ biến.

**Đa đồ thị (multigraph)** cho phép nhiều cạnh cùng nối một cặp đầu mút. Một số tài liệu dành thuật ngữ *pseudograph* cho đồ thị cho phép cả khuyên; quy ước tên gọi có thể khác nhau. Trong bài này, mô hình cần hỗ trợ rõ ràng cả:

- **Cạnh song song (parallel edges):** nhiều cạnh riêng biệt có cùng cặp đầu mút.
- **Khuyên (self-loop):** cạnh có hai đầu mút là cùng một đỉnh.

Do thuật ngữ thay đổi giữa các giáo trình, khi thiết kế API hãy ghi trực tiếp hai khả năng mà mô hình hỗ trợ thay vì chỉ dựa vào tên multigraph.

### 1.1. Ví dụ cạnh song song

Hai đỉnh A và B có ba cạnh khác nhau:

~~~text
       e1
   A ======== B
    \--------/
       e2
    \--------/
       e3
~~~

Ba cạnh có cùng đầu mút nhưng có thể khác định danh, trọng số, nhãn, thời gian hoặc năng lực truyền tải. Nếu chỉ lưu rằng A kề B, ta không thể biết có ba cạnh.

### 1.2. Ví dụ khuyên

Khuyên tại đỉnh A:

~~~text
       .----.
      /      \
     (   A    )
      \______/
~~~

Khuyên vẫn là một cạnh. Trong đồ thị vô hướng, nó có hai đầu mút trùng nhau và đóng góp hai vào bậc của A theo quy ước bậc chuẩn.

### 1.3. Khi nào cần đa đồ thị?

- Mạng giao thông: nhiều chuyến bay hoặc tuyến tàu giữa cùng hai địa điểm.
- Mạng máy tính: nhiều liên kết vật lý độc lập giữa hai thiết bị.
- Mạng xã hội: hai người có thể có nhiều loại quan hệ.
- Lịch sử giao dịch: nhiều giao dịch riêng giữa cùng hai tài khoản.
- Mô hình phụ thuộc: nhiều cung có cùng cặp nguồn/đích nhưng khác loại sự kiện.
- Mạng điện: nhiều đường dây song song hoặc phần tử tự nối trong mô hình mạch.

Nếu bài toán chỉ quan tâm hai đỉnh có kết nối hay không, đồ thị đơn có thể đủ. Nếu cần đếm, phân biệt, xóa hoặc tính trọng số của từng cạnh, phải giữ multiplicity hoặc edge identity.

## 2. Khuyên và cạnh song song là hai khái niệm khác nhau

Cạnh song song có hai đầu mút phân biệt nhưng trùng cặp đầu mút với một cạnh khác. Khuyên có hai đầu mút trùng nhau.

| Thuộc tính | Cạnh song song | Khuyên |
| --- | --- | --- |
| Hai đầu mút | u và v, thường u khác v | Cùng một đỉnh u |
| Có cạnh khác cùng đầu mút? | Có, ít nhất hai cạnh | Không cần |
| Đồ thị đơn cho phép? | Không | Không |
| Có edge ID riêng? | Nên có | Nên có |
| Bậc trong đồ thị vô hướng | Mỗi cạnh đóng góp 1 cho mỗi đầu mút | Mỗi khuyên đóng góp 2 cho đỉnh |

Một cặp đỉnh có thể có cả cạnh song song và khuyên ở một đầu. Ví dụ A-B có hai cạnh, đồng thời A có một khuyên. Đây là ba cạnh riêng biệt trong tập E.

## 3. Bậc đỉnh khi có khuyên và cạnh song song

Bậc đỉnh phải đếm **cạnh**, không chỉ đếm số láng giềng phân biệt.

### 3.1. Đồ thị vô hướng

Với đỉnh v:

- Mỗi cạnh thường nối v với một đỉnh khác đóng góp 1 vào degree(v).
- Mỗi cạnh song song được đếm riêng.
- Mỗi khuyên tại v đóng góp 2 vào degree(v).

Do đó:

\[
degree(v)=\text{số cạnh không phải khuyên kề v}+2\cdot \text{số khuyên tại v}.
\]

Ví dụ A có hai cạnh song song nối A-B, một cạnh A-C và một khuyên tại A:

~~~text
       e1
   A ======== B
    \ e2
     \
      \ e3
       C
    (loop tại A)
~~~

Khi tính degree(A):

- e1 đóng góp 1.
- e2 đóng góp 1.
- e3 đóng góp 1.
- Khuyên đóng góp 2.

Vậy degree(A) = 5. Số láng giềng phân biệt của A chỉ là 3? Thực tế các láng giềng phân biệt gồm A (do khuyên), B và C, tức 3; con số này không phải bậc.

### 3.2. Định lý bắt tay

Với đồ thị vô hướng có khuyên và cạnh song song, nếu mỗi khuyên được tính hai vào bậc:

\[
\sum_{v\in V} degree(v)=2|E|.
\]

Mỗi cạnh không phải khuyên đóng góp một ở mỗi đầu mút, tổng là 2. Mỗi khuyên đóng góp 2 tại cùng một đỉnh, tổng vẫn là 2. Cạnh song song được tính như các cạnh riêng nên công thức không đổi.

Định lý này là phép kiểm tra tốt cho một implementation: tổng bậc của tất cả đỉnh phải bằng hai lần số cạnh.

### 3.3. Đồ thị có hướng

Với cung u -> v:

- Tăng out-degree(u) thêm 1.
- Tăng in-degree(v) thêm 1.
- Nếu u = v, đó là khuyên có hướng; nó tăng cả in-degree(u) và out-degree(u) thêm 1.

Vì vậy:

\[
\sum_v indegree(v)=|E|,\qquad
\sum_v outdegree(v)=|E|.
\]

Một khuyên có hướng đóng góp 1 vào mỗi đại lượng tại cùng đỉnh. Nếu định nghĩa total degree là in-degree + out-degree, khuyên đóng góp 2.

## 4. Vì sao lưu láng giềng bằng set có thể làm mất cạnh?

Giả sử adjacency của A được lưu bằng set:

~~~python
adj = {
    "A": {"B"},
    "B": {"A"},
}
~~~

Dù trong dữ liệu đầu vào có ba cạnh A-B, set chỉ giữ một giá trị B trong tập láng giềng của A. Ta đã mất multiplicity.

Nếu chỉ cần kiểm tra reachability, mất multiplicity có thể không ảnh hưởng câu trả lời. Nhưng nó làm sai các tác vụ cần thông tin cạnh:

- Đếm số cạnh giữa A và B.
- Xóa đúng một trong ba cạnh.
- Tính bậc có tính cạnh song song.
- Tính tổng hoặc thống kê trọng số cạnh.
- Tìm bridge trong đa đồ thị.
- Liệt kê mọi tuyến đường hoặc giao dịch riêng.

Dùng set chỉ phù hợp khi chủ ý xây dựng **đồ thị đơn hóa** hoặc chỉ quan tâm quan hệ kề phân biệt.

### 4.1. Dictionary một láng giềng – một trọng số cũng chưa đủ

Cách lưu:

~~~python
adj["A"]["B"] = 12
~~~

chỉ có thể giữ một trọng số cho cặp A-B. Nếu thêm cạnh thứ hai với trọng số 7, giá trị cũ có thể bị ghi đè. Muốn giữ đa cạnh, cần danh sách các cạnh cho mỗi cặp hoặc danh sách incidence có edge ID.

## 5. Edge list: biểu diễn tự nhiên nhất cho cạnh riêng biệt

Edge list lưu mỗi cạnh thành một bản ghi riêng:

~~~text
id   source   target   weight
0      A        B        12
1      A        B         7
2      A        A         4
3      B        C         9
~~~

Cạnh 0 và 1 song song nhưng có ID khác nhau. Cạnh 2 là khuyên tại A.

Ưu điểm:

- Mỗi cạnh có định danh riêng.
- Cạnh song song và khuyên được giữ tự nhiên.
- Dễ sắp xếp cạnh theo trọng số cho Kruskal.
- Dễ lưu nhãn, timestamp, capacity hoặc metadata theo cạnh.
- Bộ nhớ O(V+E), nếu lưu thêm danh sách đỉnh.

Nhược điểm:

- Tìm tất cả cạnh đi ra từ một đỉnh cần quét edge list O(E).
- Kiểm tra có cạnh giữa một cặp đỉnh cần O(E) nếu không có index phụ.

Edge list là nguồn dữ liệu chuẩn tốt khi danh tính từng cạnh quan trọng. Có thể xây thêm adjacency list để tăng tốc truy vấn theo đỉnh.

## 6. Adjacency list giữ cạnh song song bằng edge ID

Trong adjacency list của đa đồ thị, mỗi phần tử nên mô tả một **incidence**: đỉnh kề và edge ID. Với đồ thị có trọng số, trọng số được tra từ bảng cạnh hoặc lưu kèm incidence.

Ví dụ vô hướng:

~~~text
edges:
e0 = (A, B, 12)
e1 = (A, B, 7)
e2 = (A, A, 4)
e3 = (B, C, 9)

adj[A] = [(B,e0), (B,e1), (A,e2), (A,e2)]
adj[B] = [(A,e0), (A,e1), (C,e3)]
adj[C] = [(B,e3)]
~~~

Trong quy ước này, khuyên e2 được ghi hai lần trong adjacency[A], một lần cho mỗi đầu mút incidence. Hai entry có cùng edge ID vì chúng thuộc cùng một cạnh.

Cách lưu này giúp degree(v) = len(adj[v]) trong đồ thị vô hướng, bao gồm đúng hai incidence cho mỗi khuyên.

### 6.1. Một quy ước khác cho khuyên

Một số implementation chỉ lưu khuyên một lần trong adjacency list và cộng thêm 1 khi tính degree. Cách đó cũng hợp lệ nếu được áp dụng nhất quán. Nhưng không thể vừa lưu khuyên một lần vừa dùng len(adj[v]) làm degree chuẩn mà không điều chỉnh.

Bài này chọn quy ước **lưu hai incidence cho khuyên vô hướng** để công thức degree = len(adj[v]) đúng trực tiếp.

### 6.2. Đồ thị có hướng

Với đồ thị có hướng, thường tách:

- out_adj[u]: các cung đi ra từ u.
- in_adj[v]: các cung đi vào v.

Mỗi cung u -> v có một entry trong out_adj[u] và một entry trong in_adj[v]. Khuyên u -> u xuất hiện một lần trong mỗi danh sách; do đó in-degree và out-degree đều tăng một.

## 7. Adjacency matrix: phải lưu multiplicity thay vì boolean

Với đồ thị có n đỉnh, adjacency matrix A có n x n ô.

Nếu A[u][v] là boolean, nó chỉ trả lời có hay không có cạnh u-v. Khi có hai cạnh song song, cả hai vẫn chỉ cho giá trị true. Vì vậy ma trận boolean đã đơn giản hóa đa đồ thị thành quan hệ kề đơn.

Để giữ multiplicity, dùng số nguyên:

\[
A[u][v]=\text{số cạnh từ u tới v}.
\]

Với đồ thị vô hướng, A đối xứng. Với đồ thị có hướng, A[u][v] đếm cung u -> v.

Ví dụ vô hướng với hai cạnh A-B và một khuyên tại A:

~~~text
       A  B  C
A      1  2  0
B      2  0  1
C      0  1  0
~~~

Ô A[A][A] = 1 cho biết có một khuyên. Hai cạnh song song A-B được thể hiện bằng giá trị 2.

### 7.1. Tính bậc từ ma trận vô hướng

Nếu đường chéo A[v][v] lưu **số khuyên** (mỗi khuyên ghi một lần), thì:

\[
degree(v)=\sum_u A[v][u]+A[v][v].
\]

Tổng hàng đã đếm mỗi khuyên một lần; cộng thêm đường chéo một lần nữa để khuyên đóng góp tổng cộng 2.

Nếu thay vào đó ma trận lưu incidence multiplicity với mỗi khuyên được ghi giá trị 2 trên đường chéo, degree(v) chỉ là tổng hàng. Phải chọn một quy ước và ghi rõ.

### 7.2. Trọng số của cạnh song song

Một ô ma trận trọng số không thể giữ nhiều trọng số riêng nếu chỉ là một scalar. Có vài lựa chọn:

- Lưu số cạnh và dùng edge list để giữ từng trọng số.
- Lưu danh sách trọng số cho mỗi cặp đỉnh.
- Lưu trọng số tổng hợp như minimum, maximum hoặc sum nếu bài toán chỉ cần aggregate đó.
- Dùng ma trận nhiều lớp theo loại cạnh.

Chọn minimum weight là đủ cho một số bài toán đường đi ngắn nhất nếu các cạnh song song khác nhau chỉ ở trọng số và không có ràng buộc edge-specific. Nó không đủ nếu cần liệt kê chuyến đi, đếm đường đi, xóa một cạnh cụ thể hoặc giữ danh tính tuyến.

## 8. Incidence matrix: mỗi cạnh có một cột riêng

Incidence matrix có một hàng cho mỗi đỉnh và một cột cho mỗi cạnh. Do mỗi cạnh có cột riêng, cạnh song song vẫn được phân biệt.

Với đồ thị vô hướng không có khuyên, cột của một cạnh có hai giá trị 1 tại hai đầu mút. Với khuyên, một quy ước phổ biến ghi giá trị 2 tại hàng của đỉnh đó để phản ánh bậc đóng góp hai.

Ví dụ cạnh e0 và e1 cùng nối A-B, e2 là khuyên tại A:

~~~text
       e0  e1  e2
A       1   1   2
B       1   1   0
C       0   0   0
~~~

Hai cột e0 và e1 giống nhau về đầu mút nhưng vẫn là hai cột khác nhau, nên giữ được hai cạnh song song.

Với đồ thị có hướng, một quy ước thường dùng là -1 ở đỉnh nguồn và +1 ở đỉnh đích. Cột của khuyên có thể thành cột 0 vì nguồn và đích trùng nhau; khi đó incidence matrix một mình không phân biệt được khuyên nếu không bổ sung quy ước hoặc edge list.

Incidence matrix hữu ích trong đại số đồ thị, luồng mạng và mô hình tuyến tính, nhưng thường tốn O(VE) ô nếu lưu dạng ma trận đặc.

## 9. So sánh các cách biểu diễn đa đồ thị

| Biểu diễn | Cạnh song song | Khuyên | Bộ nhớ thường dùng | Truy vấn kề |
| --- | --- | --- | --- | --- |
| Edge list có edge ID | Giữ tự nhiên | Giữ tự nhiên | O(V+E) | Quét O(E) nếu không có index |
| Adjacency list có edge ID | Giữ từng incidence | Giữ theo quy ước 1 hoặc 2 incidence | O(V+E) | O(degree) |
| Adjacency matrix boolean | Mất multiplicity | Chỉ biết có/không khuyên | O(V²) | O(1) kiểm tra kề |
| Adjacency matrix đếm cạnh | Giữ số lượng | Giữ số khuyên theo quy ước | O(V²) | O(1) đọc số cạnh |
| Incidence matrix | Mỗi cạnh một cột | Cần quy ước riêng | O(VE) dạng đặc | Phân tích qua cột/hàng |

Nếu cần phân biệt từng cạnh, edge ID trong edge list hoặc adjacency list là cách rõ ràng. Ma trận đếm cạnh giữ multiplicity nhưng không tự giữ danh tính riêng của từng cạnh.

## 10. Thiết kế edge ID và API đồ thị

Một API đa đồ thị nên phân biệt **vertex ID** và **edge ID**.

- Vertex ID định danh một đỉnh.
- Edge ID định danh một cạnh cụ thể, kể cả khi có cạnh khác cùng đầu mút.
- Cạnh có thể mang weight, label, type, timestamp hoặc capacity.
- Hai cạnh cùng đầu mút không được tự động coi là cùng một object.

Ví dụ:

~~~python
edge_a = graph.add_edge("A", "B", weight=12)
edge_b = graph.add_edge("A", "B", weight=7)

assert edge_a != edge_b
~~~

Nếu API chỉ trả true/false từ add_edge và từ chối cạnh trùng, đó là semantics của simple graph. Với multigraph, add_edge thường tạo cạnh mới và trả edge ID.

### 10.1. Xóa đúng một cạnh

Giả sử A-B có ba cạnh e0, e1, e2. Lệnh remove_edge(A,B) mơ hồ: xóa cạnh nào?

API rõ hơn:

- remove_edge_by_id(e1): xóa đúng cạnh e1.
- remove_all_edges(A,B): xóa tất cả cạnh giữa hai đỉnh.
- find_edges(A,B): trả danh sách edge ID tương ứng.

Không nên dùng một lệnh remove_edge(u,v) mà không quy định cạnh được chọn khi có nhiều cạnh song song.

### 10.2. Tính đối xứng trong đồ thị vô hướng

Nếu cạnh e nối u và v, adjacency list phải có incidence ở cả hai đầu. Khi xóa e, phải loại đúng hai incidence mang cùng edge ID. Với khuyên u-u theo quy ước hai incidence, phải loại hai entry tại cùng adjacency[u].

Nếu chỉ xóa một entry của khuyên, degree sẽ giảm sai một đơn vị và cấu trúc không còn nhất quán.

## 11. Cài đặt Python đa đồ thị có hướng/vô hướng

Ví dụ dưới đây dùng:

- Edge list làm nơi lưu từng cạnh và trọng số.
- Adjacency list lưu cặp (đỉnh kề, edge ID).
- Với cạnh vô hướng, thêm hai incidence.
- Với khuyên vô hướng, hai incidence được thêm vào cùng một danh sách.
- Với đồ thị có hướng, tách out_adj và in_adj.

~~~python
class MultiGraph:
    def __init__(self, vertex_count, directed=False):
        if (
            not isinstance(vertex_count, int)
            or isinstance(vertex_count, bool)
            or vertex_count < 0
        ):
            raise ValueError("vertex_count phải là số nguyên không âm")

        self.n = vertex_count
        self.directed = directed
        self.edges = []

        if directed:
            self.out_adj = [[] for _ in range(self.n)]
            self.in_adj = [[] for _ in range(self.n)]
        else:
            self.adj = [[] for _ in range(self.n)]

    def _check_vertex(self, v):
        if (
            not isinstance(v, int)
            or isinstance(v, bool)
            or not 0 <= v < self.n
        ):
            raise IndexError("vertex ID không hợp lệ")

    def add_edge(self, u, v, weight=1):
        self._check_vertex(u)
        self._check_vertex(v)

        edge_id = len(self.edges)
        self.edges.append((u, v, weight))

        if self.directed:
            self.out_adj[u].append((v, edge_id))
            self.in_adj[v].append((u, edge_id))
        else:
            # Hai incidence cho mọi cạnh vô hướng.
            # Nếu u == v, cả hai entry nằm trong cùng adj[u].
            self.adj[u].append((v, edge_id))
            self.adj[v].append((u, edge_id))

        return edge_id

    def degree(self, v):
        self._check_vertex(v)
        if self.directed:
            raise ValueError("dùng in_degree/out_degree cho đồ thị có hướng")
        return len(self.adj[v])

    def out_degree(self, v):
        self._check_vertex(v)
        if not self.directed:
            raise ValueError("out_degree chỉ dùng cho đồ thị có hướng")
        return len(self.out_adj[v])

    def in_degree(self, v):
        self._check_vertex(v)
        if not self.directed:
            raise ValueError("in_degree chỉ dùng cho đồ thị có hướng")
        return len(self.in_adj[v])

    def neighbors(self, v):
        self._check_vertex(v)

        if self.directed:
            incidences = self.out_adj[v]
        else:
            incidences = self.adj[v]

        for neighbor, edge_id in incidences:
            weight = self.edges[edge_id][2]
            yield neighbor, edge_id, weight

    def validate(self):
        edge_count = len(self.edges)

        if self.directed:
            out_seen = [0] * edge_count
            in_seen = [0] * edge_count

            for u in range(self.n):
                for v, edge_id in self.out_adj[u]:
                    if not 0 <= edge_id < edge_count:
                        return False
                    source, target, _ = self.edges[edge_id]
                    if source != u or target != v:
                        return False
                    out_seen[edge_id] += 1

                for source, edge_id in self.in_adj[u]:
                    if not 0 <= edge_id < edge_count:
                        return False
                    edge_source, target, _ = self.edges[edge_id]
                    if edge_source != source or target != u:
                        return False
                    in_seen[edge_id] += 1

            return all(count == 1 for count in out_seen) and all(
                count == 1 for count in in_seen
            )

        seen = [0] * edge_count

        for u in range(self.n):
            for v, edge_id in self.adj[u]:
                if not 0 <= edge_id < edge_count:
                    return False

                a, b, _ = self.edges[edge_id]
                endpoints_match = (
                    (u == a and v == b) or
                    (u == b and v == a)
                )
                if not endpoints_match:
                    return False

                seen[edge_id] += 1

        # Mỗi cạnh vô hướng có đúng hai incidence,
        # kể cả khuyên (hai incidence tại cùng một đỉnh).
        return all(count == 2 for count in seen)
~~~

### 11.1. Ví dụ vô hướng có cạnh song song và khuyên

~~~python
g = MultiGraph(3)

e0 = g.add_edge(0, 1, weight=12)
e1 = g.add_edge(0, 1, weight=7)
e2 = g.add_edge(0, 0, weight=4)
e3 = g.add_edge(1, 2, weight=9)

assert len(g.edges) == 4
assert e0 != e1
assert g.degree(0) == 4
assert g.degree(1) == 3
assert g.degree(2) == 1
assert g.validate()
~~~

Đỉnh 0 có hai incidence từ hai cạnh song song 0-1 và hai incidence của khuyên 0-0, nên degree(0) = 4. Đỉnh 1 có hai cạnh tới 0 và một cạnh tới 2, nên degree(1) = 3.

Tổng bậc = 4 + 3 + 1 = 8 = 2|E|.

### 11.2. Ví dụ đồ thị có hướng với cung song song và khuyên

~~~python
dg = MultiGraph(3, directed=True)

d0 = dg.add_edge(0, 1, weight=5)
d1 = dg.add_edge(0, 1, weight=8)
d2 = dg.add_edge(1, 1, weight=2)
d3 = dg.add_edge(2, 1, weight=4)

assert d0 != d1
assert dg.out_degree(0) == 2
assert dg.in_degree(1) == 4
assert dg.out_degree(1) == 1
assert dg.validate()
~~~

Đỉnh 1 nhận hai cung từ 0, một khuyên từ chính nó và một cung từ 2, nên in-degree(1) = 4. Khuyên cũng làm out-degree(1) tăng một.

## 12. Thuật toán đồ thị phải xử lý edge ID ra sao?

### 12.1. BFS và DFS

Nếu chỉ cần reachability, BFS/DFS có thể duyệt từng incidence; cạnh song song có thể khiến cùng một đỉnh được nhìn thấy nhiều lần, nhưng mảng visited bảo đảm mỗi đỉnh được đưa vào hàng đợi/stack một lần.

Độ phức tạp vẫn O(V+E) khi adjacency list lưu số incidence tỷ lệ với E. Với đồ thị vô hướng, có khoảng 2E incidence, kể cả hai incidence của mỗi khuyên.

Nếu cần ghi nhận cạnh đã đi qua, đường đi cụ thể hoặc phân biệt tuyến, phải lưu edge ID trong parent record, không chỉ lưu parent vertex.

### 12.2. Lỗi DFS khi có cạnh song song

Trong DFS vô hướng để tìm bridge hoặc articulation point, một lỗi phổ biến là bỏ qua mọi cạnh nối về đỉnh cha:

~~~python
if neighbor == parent_vertex:
    continue
~~~

Điều này sai khi có cạnh song song. Nếu u-v có hai cạnh e0 và e1, một cạnh có thể là cạnh DFS tree, cạnh còn lại là back edge nối về cha và phải được xét. Bỏ qua cả hai có thể khiến thuật toán kết luận nhầm cạnh là bridge.

Cách đúng là truyền **parent_edge_id** và chỉ bỏ qua đúng cạnh đã dùng để đi từ cha xuống:

~~~python
if edge_id == parent_edge_id:
    continue
~~~

Với hai cạnh song song, cạnh thứ hai không có cùng ID nên vẫn được xử lý như một back edge. Một khuyên cũng có edge ID riêng và phải được xử lý theo semantics của thuật toán.

### 12.3. Kruskal và spanning tree

Trong đồ thị vô hướng:

- Khuyên không thể nối hai component khác nhau, nên Kruskal sẽ bỏ qua khuyên khi hai đầu mút cùng root DSU.
- Cạnh song song là các ứng viên riêng. Thuật toán có thể chọn cạnh có trọng số nhỏ hơn; sau khi hai đầu mút đã liên thông, cạnh song song tiếp theo sẽ tạo chu trình và bị bỏ.
- Nếu trọng số bằng nhau, có thể tồn tại nhiều spanning tree tối ưu khác nhau.

Nếu chỉ cần trọng số MST và không có ràng buộc về danh tính cạnh, có thể rút gọn các cạnh song song về cạnh nhẹ nhất cho từng cặp đỉnh. Nếu cần biết chính xác tuyến/cạnh được chọn, giữ edge ID.

### 12.4. Shortest path

Với đường đi ngắn nhất:

- Trong đồ thị không trọng số, nhiều cạnh song song giữa cùng hai đỉnh không làm giảm số bước từ u tới v dưới 1.
- Trong đồ thị có trọng số, nếu mọi cạnh song song đều có cùng ý nghĩa và chỉ quan tâm chi phí nhỏ nhất, có thể giữ cạnh có trọng số nhỏ nhất cho mỗi cặp.
- Nếu cạnh mang ràng buộc khác nhau như loại phương tiện, thời gian mở, capacity hoặc quyền truy cập, không được gộp chỉ theo endpoint.
- Nếu cần liệt kê tất cả đường đi hoặc đếm số lựa chọn cạnh, edge identity phải được giữ.

Khuyên không giúp đi tới đỉnh khác. Với trọng số không âm, khuyên không cải thiện shortest path từ một đỉnh tới chính nó so với đường đi rỗng có cost 0; với trọng số âm, khuyên có thể tạo chu trình âm và ảnh hưởng thuật toán shortest path.

### 12.5. Topological sort

Trong đồ thị có hướng, khuyên là chu trình độ dài 1 nên đồ thị có khuyên không thể là DAG.

Cạnh song song có thể được xử lý theo hai cách, tùy semantics:

- Nếu mỗi cung là một ràng buộc riêng, tăng indegree theo multiplicity và giảm tương ứng khi xử lý từng cung.
- Nếu chỉ quan tâm quan hệ phụ thuộc u phải trước v, các cung trùng endpoint là ràng buộc trùng lặp; có thể deduplicate, nhưng phải deduplicate cả adjacency và indegree nhất quán.

Không được đếm indegree theo số cung nhưng chỉ lưu một neighbor trong set, vì thuật toán Kahn có thể không giảm indegree về 0.

## 13. Cạnh song song và khuyên ảnh hưởng đến phép đếm thế nào?

Một số công thức cơ bản cần hiểu theo số cạnh, không phải số cặp đỉnh.

| Đại lượng | Đồ thị vô hướng | Đồ thị có hướng |
| --- | --- | --- |
| Số cạnh/cung | Mỗi edge ID tính một | Mỗi edge ID tính một |
| Bậc | Cạnh thường +1 ở mỗi đầu; loop +2 | In-degree và out-degree tách biệt |
| Tổng bậc | 2E | Tổng in-degree = tổng out-degree = E |
| Cạnh song song | Mỗi cạnh được đếm riêng | Mỗi cung được đếm riêng |
| Khuyên | +2 degree | +1 in và +1 out |
| Số láng giềng phân biệt | Không nhất thiết bằng degree | Không nhất thiết bằng in/out-degree |

Ví dụ nếu một đỉnh có 4 cạnh song song tới cùng một đỉnh khác, nó chỉ có một láng giềng phân biệt nhưng bậc tăng 4. Nếu có thêm một khuyên, bậc tăng thêm 2.

## 14. Lựa chọn biểu diễn theo bài toán

| Nhu cầu | Biểu diễn nên cân nhắc | Lý do |
| --- | --- | --- |
| Phân biệt từng cạnh và metadata riêng | Edge list + edge ID | Mỗi cạnh là một record độc lập |
| Duyệt hàng xóm nhanh, giữ đa cạnh | Adjacency list có edge ID | Duyệt theo incidence |
| Kiểm tra nhanh số cạnh giữa u,v | Adjacency matrix đếm multiplicity | Đọc một ô O(1) |
| Đồ thị dày, V vừa phải | Adjacency matrix | Truy cập cặp đỉnh trực tiếp |
| Đại số đồ thị hoặc mô hình tuyến tính | Incidence matrix | Mỗi cạnh là một cột |
| Chỉ cần reachability, bỏ qua multiplicity | Có thể dùng adjacency set | Quan hệ kề là đủ |
| Cần xóa đúng một cạnh | Edge ID + index adjacency | Xác định cạnh cụ thể |

Một thiết kế phổ biến là giữ edge list làm nguồn dữ liệu chuẩn và adjacency list làm index. Edge ID nối hai biểu diễn: mỗi incidence tham chiếu về cùng một bản ghi cạnh.

## 15. Kiểm tra bất biến của đa đồ thị

Một validator đa đồ thị cần kiểm tra:

- Mỗi edge ID là duy nhất và trỏ tới một record hợp lệ.
- Hai đầu mút của cạnh đều nằm trong miền vertex ID.
- Mỗi cạnh vô hướng có đúng hai incidence trong adjacency list.
- Khuyên vô hướng có hai incidence tại cùng một đỉnh theo quy ước của bài.
- Mỗi cung có một incidence trong out_adj ở nguồn và một incidence trong in_adj ở đích.
- Endpoint và edge ID trong incidence phải khớp edge list.
- Tổng degree vô hướng bằng 2E.
- Tổng in-degree và out-degree có hướng đều bằng E.

Hàm validate ở mục 11 kiểm tra tính nhất quán edge list/adjacency. Có thể bổ sung các phép kiểm tra tổng bậc như một assertion độc lập.

### 15.1. Kiểm tra tổng bậc

~~~python
def check_undirected_degree_sum(graph):
    if graph.directed:
        raise ValueError("cần đồ thị vô hướng")

    total_degree = sum(graph.degree(v) for v in range(graph.n))
    return total_degree == 2 * len(graph.edges)


def check_directed_degree_sums(graph):
    if not graph.directed:
        raise ValueError("cần đồ thị có hướng")

    total_in = sum(graph.in_degree(v) for v in range(graph.n))
    total_out = sum(graph.out_degree(v) for v in range(graph.n))
    edge_count = len(graph.edges)

    return total_in == edge_count and total_out == edge_count
~~~

Đây là các kiểm tra hữu ích để phát hiện trường hợp chỉ thêm một incidence cho khuyên vô hướng hoặc quên cập nhật in_adj/out_adj của một cung.

## 16. Những lỗi thường gặp

1. **Dùng set láng giềng cho đa đồ thị.** Cạnh song song bị gộp.
2. **Dùng một scalar weight cho mỗi cặp đỉnh.** Trọng số cạnh mới ghi đè cạnh cũ.
3. **Đếm khuyên vô hướng là bậc 1.** Theo quy ước chuẩn, khuyên đóng góp 2.
4. **Lưu khuyên hai lần nhưng lại cộng thêm 2 khi tính degree.** Như vậy khuyên bị đếm thành 4; phải chọn một quy ước.
5. **Lưu khuyên một lần rồi dùng len(adj[v]) làm degree.** Bậc sẽ thiếu 1 cho mỗi khuyên.
6. **Xóa cạnh theo cặp đầu mút mà không quy định cạnh nào.** Cần edge ID hoặc semantics remove-all rõ ràng.
7. **DFS bridge bỏ qua mọi cạnh về parent vertex.** Trong đa đồ thị, chỉ bỏ qua đúng parent edge ID.
8. **Kruskal coi hai cạnh song song là một mà không xét trọng số.** Có thể bỏ mất cạnh rẻ hơn.
9. **Đếm indegree theo multiplicity nhưng adjacency dùng set.** Topological sort có thể không kết thúc đúng.
10. **Gộp cạnh song song trong shortest path dù chúng có thuộc tính khác.** Có thể làm mất tuyến hợp lệ.
11. **Quên hai incidence của cạnh vô hướng.** Adjacency hai đầu không đối xứng.
12. **Quên cập nhật in_adj hoặc out_adj của cung có hướng.** Degree và duyệt ngược bị sai.
13. **Cho rằng số láng giềng phân biệt bằng bậc.** Điều này chỉ đúng trong một số đồ thị đơn không khuyên.
14. **Nhầm multigraph và pseudograph mà không ghi quy ước.** Phải nói rõ mô hình có cho phép loop hay không.
15. **Không giữ edge ID trong đường đi.** Không thể phân biệt hai tuyến có cùng đỉnh đầu/cuối.

## 17. Bài tập tự luyện và gợi ý

**Bài 1.** Đỉnh A có ba cạnh song song nối với B và một khuyên tại A. Degree(A) bằng bao nhiêu?

*Gợi ý:* Ba cạnh song song đóng góp 3; khuyên đóng góp 2; tổng là 5.

**Bài 2.** Một đồ thị vô hướng có 7 cạnh, trong đó có 2 khuyên. Tổng bậc tất cả đỉnh bằng bao nhiêu?

*Gợi ý:* Theo định lý bắt tay, tổng bậc luôn là 2E = 14.

**Bài 3.** Vì sao adjacency set không phù hợp nếu cần xóa đúng một trong ba cạnh A-B?

*Gợi ý:* Set chỉ giữ một láng giềng B; cần edge ID riêng cho từng cạnh.

**Bài 4.** Với cung có hướng u -> u, in-degree và out-degree của u tăng bao nhiêu?

*Gợi ý:* Mỗi đại lượng tăng 1; total degree theo in+out tăng 2.

**Bài 5.** Trong adjacency list vô hướng của bài, một khuyên được lưu bao nhiêu incidence?

*Gợi ý:* Hai incidence tại cùng một đỉnh, cùng edge ID, để degree = len(adj[v]).

**Bài 6.** Vì sao DFS tìm bridge phải bỏ qua parent edge ID thay vì mọi cạnh tới parent vertex?

*Gợi ý:* Cạnh song song thứ hai tới cha là back edge hợp lệ; bỏ qua nó có thể đánh dấu nhầm bridge.

**Bài 7.** Một cặp đỉnh có hai cạnh trọng số 3 và 8. Khi tìm shortest path chỉ theo tổng trọng số, có thể giữ cạnh nào?

*Gợi ý:* Nếu không có ràng buộc khác, cạnh trọng số 3 đủ cho chi phí tối ưu; nếu cần danh tính tuyến hoặc đếm đường, phải giữ cả hai.

**Bài 8.** Một khuyên có hướng xuất hiện thế nào trong incidence matrix dùng -1 ở nguồn và +1 ở đích?

*Gợi ý:* Nguồn và đích trùng nhau nên hai giá trị triệt tiêu thành 0; cần quy ước hoặc edge list để không mất thông tin khuyên.

**Bài 9.** Trong Kruskal, khuyên có thể được chọn vào spanning tree không? Vì sao?

*Gợi ý:* Không. Hai đầu mút là cùng một component, nên cạnh tạo chu trình và DSU từ chối.

**Bài 10.** Một đồ thị có 4 cạnh song song A-B và một cạnh B-C. Số láng giềng phân biệt của B và degree(B) là bao nhiêu?

*Gợi ý:* Láng giềng phân biệt là 2 (A và C); degree(B) là 5 vì đếm từng cạnh.

## 18. Ghi nhớ trọng tâm

- Đồ thị đơn không cho phép khuyên hoặc cạnh song song; đa đồ thị cho phép nhiều cạnh cùng đầu mút. Một số quy ước dùng pseudograph khi có cả khuyên.
- **Cạnh song song là nhiều edge ID riêng**, dù cùng cặp đầu mút.
- **Khuyên vô hướng đóng góp 2 vào degree**; khuyên có hướng đóng góp 1 vào in-degree và 1 vào out-degree.
- Với đồ thị vô hướng, tổng bậc bằng 2E; với đồ thị có hướng, tổng in-degree và tổng out-degree đều bằng E.
- Adjacency set và ma trận boolean làm mất multiplicity; dùng edge list, adjacency list có edge ID hoặc ma trận đếm cạnh.
- Bài này lưu hai incidence cho mỗi cạnh vô hướng, kể cả khuyên, nên degree(v) = len(adj[v]).
- Trong DFS vô hướng trên đa đồ thị, chỉ bỏ qua parent edge ID; không bỏ qua mọi cạnh tới parent vertex.
- Khuyên không được đưa vào spanning tree; cạnh song song vẫn là các ứng viên riêng trong Kruskal.
- Có thể gộp cạnh song song theo trọng số tối ưu trong một số bài shortest path/MST, nhưng chỉ khi danh tính và thuộc tính cạnh không còn quan trọng.
- Validator cần đối chiếu edge list với incidence, kiểm tra hai incidence cho cạnh vô hướng và tổng bậc.

Khi mô hình có khuyên hoặc cạnh song song, hãy coi **cạnh là thực thể riêng có định danh**, còn adjacency chỉ là chỉ mục để tìm các incidence của nó. Cách thiết kế này giữ được multiplicity, cho phép xóa đúng cạnh, tính bậc chính xác và giúp các thuật toán như DFS bridge, Kruskal hay shortest path xử lý đúng semantics của đa đồ thị.
