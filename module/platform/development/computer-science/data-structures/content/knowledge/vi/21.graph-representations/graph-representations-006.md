# Danh sách cạnh và cấu trúc bản ghi của cạnh

## 1. Biểu diễn đồ thị bằng một danh sách các cạnh

Một đồ thị có thể được mô tả bằng tập đỉnh và tập cạnh:

\[
G=(V,E)
\]

Trong đó `V` là tập đỉnh, còn `E` là tập các cạnh nối những đỉnh với nhau. **Danh sách cạnh** (*edge list*) lưu các cạnh thành một dãy bản ghi. Mỗi bản ghi mô tả một cạnh, thường gồm đỉnh đầu, đỉnh cuối và có thể có trọng số hoặc thuộc tính khác.

Ví dụ một đồ thị vô hướng có các đỉnh `A, B, C, D` và các cạnh:

\[
E=\{(A,B),(A,C),(B,C),(C,D)\}.
\]

Ta có thể lưu:

```text
vertices = [A, B, C, D]
edges = [
    (A, B),
    (A, C),
    (B, C),
    (C, D),
]
```

Đây là cách biểu diễn trực tiếp: mỗi dòng tương ứng với một cạnh. Muốn duyệt toàn bộ cạnh, ta chỉ cần duyệt dãy. Muốn tìm các cạnh kề một đỉnh, ta thường phải quét danh sách để kiểm tra đầu mút.

Danh sách cạnh đặc biệt hữu ích khi thuật toán cần xử lý mọi cạnh theo thứ tự, chẳng hạn sắp xếp cạnh trong Kruskal hoặc quét tất cả cạnh trong Bellman–Ford. Nó cũng là định dạng trao đổi dữ liệu đơn giản, dễ đọc và dễ tuần tự hóa.

Trong chương **Biểu diễn đồ thị** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**, bài này tập trung vào cách thiết kế danh sách cạnh và bản ghi cạnh. Ta sẽ phân biệt đỉnh với cạnh, xử lý đồ thị có hướng/vô hướng, cạnh song song và khuyên, chọn định danh cạnh, lưu trọng số/thuộc tính, phân tích độ phức tạp và cài đặt một edge-list graph có các bất biến rõ ràng.

**Sau bài học, bạn có thể:**

1. Biểu diễn đồ thị bằng danh sách cạnh và tập đỉnh riêng.
2. Thiết kế bản ghi cạnh gồm endpoint, ID, trọng số và metadata.
3. Phân biệt cách lưu cạnh có hướng, vô hướng, cạnh song song và self-loop.
4. Giải thích vì sao cần lưu đỉnh riêng để giữ các đỉnh cô lập.
5. Phân tích chi phí duyệt, tìm, thêm, xóa cạnh và tính bậc đỉnh.
6. Cài đặt danh sách cạnh bằng Python và kiểm tra tính nhất quán.
7. Chọn edge list khi workload tập trung vào thao tác trên cạnh hoặc cần dữ liệu đầu vào gọn.

## 2. Hai thành phần: tập đỉnh và danh sách cạnh

Một mô hình đồ thị tổng quát cần giữ:

- Tập đỉnh `V`.
- Danh sách cạnh `E`.
- Quy tắc diễn giải cạnh: có hướng hay vô hướng.

Không nên giả định có thể suy ra đầy đủ tập đỉnh chỉ từ danh sách cạnh. Một đỉnh không nối với cạnh nào sẽ không xuất hiện trong bất kỳ bản ghi cạnh nào.

Ví dụ:

```text
V = {A, B, C, D}
E = {(A, B), (B, C)}

Đỉnh D cô lập: không có cạnh nào chứa D.
```

Nếu chỉ lưu `[(A,B), (B,C)]`, ta không thể biết D có tồn tại trong đồ thị hay không. Vì vậy, khi đồ thị cho phép đỉnh cô lập, cần lưu tập đỉnh riêng hoặc có một nguồn dữ liệu xác định đầy đủ các đỉnh.

### 2.1. Đồ thị rỗng và đồ thị chỉ có đỉnh

- Đồ thị rỗng có `V = ∅` và `E = ∅`.
- Đồ thị có đỉnh nhưng không có cạnh có `|V| > 0` và `E = ∅`.
- Đồ thị có cạnh luôn có các đầu mút thuộc `V`.

Đây là các trường hợp khác nhau. Một chương trình chỉ đếm số phần tử trong danh sách cạnh sẽ trả về 0 cho cả đồ thị rỗng và đồ thị có nhiều đỉnh cô lập.

### 2.2. Định danh đỉnh

Đỉnh có thể được biểu diễn bằng:

- Số nguyên liên tục `0..n-1`.
- Mã chuỗi như `station-A`.
- UUID hoặc khóa nghiệp vụ.
- Đối tượng có định danh hashable.

Nếu dùng ID không liên tục, một danh sách cạnh vẫn lưu được trực tiếp các ID. Tuy nhiên, các thuật toán cần mảng đánh dấu có thể cần ánh xạ ID sang chỉ số nguyên nội bộ.

## 3. Bản ghi cạnh cơ bản

Một cạnh tối thiểu cần hai đầu mút:

\[
e=(u,v)
\]

Trong đó `u` là đầu mút thứ nhất và `v` là đầu mút thứ hai. Với đồ thị có hướng, thứ tự hai đầu mút có ý nghĩa: cạnh đi từ `u` tới `v`. Với đồ thị vô hướng, `(u,v)` và `(v,u)` mô tả cùng một cạnh logic.

Với đồ thị có trọng số, bản ghi thường có thêm `weight`:

\[
e=(u,v,w)
\]

Ví dụ:

```text
[
    (A, B, 4),
    (A, C, 7),
    (B, D, 2),
]
```

Một bản ghi cạnh thực tế có thể chứa nhiều trường hơn:

| Trường | Ý nghĩa | Có bắt buộc không? |
| --- | --- | --- |
| `source` | Đỉnh nguồn hoặc đầu mút thứ nhất | Có |
| `target` | Đỉnh đích hoặc đầu mút thứ hai | Có |
| `edge_id` | Định danh riêng của cạnh | Không, nhưng hữu ích |
| `weight` | Trọng số hoặc chi phí | Tùy bài toán |
| `capacity` | Dung lượng trên cạnh | Tùy bài toán |
| `label` | Nhãn hiển thị hoặc loại cạnh | Tùy bài toán |
| `attributes` | Các thuộc tính mở rộng | Tùy bài toán |

Không phải mọi đồ thị đều cần mọi trường. Nên bắt đầu từ những thuộc tính mà thuật toán hoặc ứng dụng thực sự sử dụng.

## 4. Cạnh có hướng và cạnh vô hướng

### 4.1. Đồ thị có hướng

Trong đồ thị có hướng, cạnh `u → v` có hướng đi từ `u` tới `v`. Bản ghi `(u,v)` khác `(v,u)`:

```text
u ─────► v
```

Nếu cả hai hướng tồn tại, ta lưu hai bản ghi:

```text
u ─────► v
u ◄───── v

edges = [(u, v), (v, u)]
```

Một bản ghi không tự đại diện cho hướng ngược lại.

### 4.2. Đồ thị vô hướng

Trong đồ thị vô hướng, cạnh `{u,v}` không có hướng:

```text
u ───── v
```

Thông thường, ta lưu một bản ghi cho một cạnh logic. Hai cách viết `(u,v)` và `(v,u)` là tương đương về ngữ nghĩa. Không cần tự động lưu thêm bản ghi ngược, vì như vậy sẽ đếm một cạnh vô hướng hai lần khi duyệt toàn bộ danh sách.

### 4.3. Quy ước endpoint

Với đồ thị vô hướng, có thể chuẩn hóa thứ tự hai đầu mút khi cần so sánh hoặc tuần tự hóa:

- Nếu ID là số, lưu đầu mút nhỏ hơn trước.
- Nếu ID là chuỗi, dùng một thứ tự so sánh ổn định.
- Nếu ID không có thứ tự tự nhiên, dùng một khóa chuẩn hóa riêng hoặc dựa vào `edge_id`.

Chuẩn hóa chỉ là quy ước biểu diễn. Nó không thay đổi ý nghĩa vô hướng của cạnh.

## 5. Cạnh song song và self-loop

Không phải đồ thị nào cũng là đồ thị đơn (*simple graph*). Trong **đa đồ thị** (*multigraph*), có thể có nhiều cạnh khác nhau nối cùng một cặp đỉnh.

### 5.1. Cạnh song song

Ví dụ hai tuyến đường riêng biệt nối cùng hai ga:

```text
       e1
    A ===== B
     \_____/
       e2
```

Danh sách cạnh có thể chứa:

```text
[
    (edge_id=10, A, B, weight=5),
    (edge_id=11, A, B, weight=8),
]
```

Hai cạnh có cùng đầu mút nhưng là hai thực thể khác nhau. Nếu chỉ dùng cặp `(A,B)` làm định danh, ta không thể phân biệt chúng khi cập nhật hoặc xóa một cạnh cụ thể.

### 5.2. Self-loop (khuyên)

Self-loop là cạnh nối một đỉnh với chính nó:

```text
      ↻
      A
```

Bản ghi của nó có hai đầu mút bằng nhau, ví dụ `(A,A)`. Một edge list tổng quát có thể cho phép self-loop. Nếu bài toán không cho phép, cần kiểm tra và từ chối khi thêm cạnh.

### 5.3. Đồ thị đơn

Đồ thị đơn không có self-loop và không có cạnh song song. Nếu mô hình là đồ thị đơn, cần áp dụng ràng buộc đó khi thêm cạnh. Đừng vô tình áp đặt ràng buộc này lên mọi bài toán, vì mạng giao thông, mạng nhiều kết nối hoặc đồ thị luồng có thể cần cạnh song song.

## 6. Vì sao cạnh cần ID riêng?

Nếu đồ thị chỉ có một cạnh giữa mỗi cặp đỉnh và không có cập nhật riêng lẻ, cặp endpoint có thể đủ để xác định cạnh. Nhưng trong đa đồ thị, định danh riêng là cần thiết.

Một `edge_id` ổn định giúp:

- Xóa đúng một cạnh trong số các cạnh song song.
- Cập nhật trọng số hoặc thuộc tính của đúng cạnh.
- Lưu tham chiếu tới cạnh trong kết quả thuật toán.
- Phân biệt hai bản ghi có cùng endpoint và cùng trọng số nhưng là hai kết nối vật lý khác nhau.
- Đồng bộ dữ liệu giữa edge list và các chỉ mục phụ.

### 6.1. ID cạnh khác ID đỉnh

`vertex_id` xác định một nút trong đồ thị. `edge_id` xác định một quan hệ cụ thể giữa các nút. Hai miền định danh này không nên bị trộn lẫn.

Ví dụ:

```text
vertices:
  A, B

edges:
  edge_id=101: A -- B, weight=3
  edge_id=102: A -- B, weight=3
```

Hai cạnh có endpoint và weight giống nhau nhưng ID khác nhau, nên vẫn là hai cạnh riêng.

### 6.2. ID tăng tự động

Một cách đơn giản là cấp ID nguyên tăng dần khi thêm cạnh. ID đã cấp không nên tái sử dụng tùy tiện nếu bên ngoài có thể lưu tham chiếu tới nó. Nếu xóa cạnh 101, cạnh mới có thể nhận 103 thay vì tái sử dụng 101.

Nếu dữ liệu được nhập từ hệ thống khác, có thể dùng ID do nguồn cung cấp, nhưng phải kiểm tra tính duy nhất.

## 7. Trọng số và thuộc tính cạnh

### 7.1. Trọng số

Trọng số có thể biểu diễn:

- Khoảng cách.
- Thời gian di chuyển.
- Chi phí.
- Độ trễ.
- Mức độ rủi ro.

Ví dụ:

```text
edge_id | source | target | weight
--------|--------|--------|-------
1       | A      | B      | 4.5
2       | A      | C      | 2.0
3       | C      | D      | 6.0
```

Với đồ thị không trọng số, có thể bỏ trường weight hoặc quy ước mọi cạnh có trọng số 1. Cần nhất quán giữa dữ liệu và thuật toán sử dụng nó.

### 7.2. Không mặc định mọi trọng số đều không âm

Một số thuật toán có điều kiện về trọng số:

- Dijkstra yêu cầu trọng số cạnh không âm.
- Bellman–Ford xử lý được cạnh có trọng số âm và phát hiện chu trình âm có thể đi tới.
- Kruskal sắp xếp cạnh theo trọng số, có thể xử lý trọng số âm trong bài toán cây khung nhỏ nhất.

Vì vậy, cấu trúc bản ghi nên lưu giá trị thực tế và để thuật toán xác nhận điều kiện đầu vào của nó. Không nên âm thầm ép mọi trọng số âm thành 0.

### 7.3. Thuộc tính ngoài trọng số

Một cạnh có thể có thêm:

- `capacity`: dung lượng tối đa.
- `cost`: chi phí sử dụng.
- `travel_time`: thời gian đi.
- `kind`: loại kết nối.
- `enabled`: cạnh hiện có được sử dụng hay không.
- `metadata`: thông tin nghiệp vụ.

Nên tách các thuộc tính có ý nghĩa khác nhau. Ví dụ, không nên gộp capacity và weight thành một trường vì thuật toán luồng và thuật toán đường đi sử dụng chúng theo cách khác nhau.

## 8. Chọn kiểu dữ liệu cho bản ghi cạnh

Có một số cách lưu bản ghi cạnh.

### 8.1. Tuple

Ví dụ:

```python
edge = ("A", "B", 4.5)
```

Ưu điểm:

- Gọn.
- Dễ duyệt và giải nén.
- Phù hợp cho dữ liệu tạm hoặc thuật toán ngắn.

Hạn chế:

- Vị trí trường phải được nhớ.
- Khó mở rộng nhiều thuộc tính.
- Không tự mang tên trường.

### 8.2. Dictionary

Ví dụ:

```python
edge = {
    "edge_id": 12,
    "source": "A",
    "target": "B",
    "weight": 4.5,
}
```

Ưu điểm là dễ đọc và dễ mở rộng. Đổi lại, mỗi bản ghi có overhead lớn hơn tuple hoặc object có layout gọn; truy cập trường qua khóa cũng có chi phí hash.

### 8.3. Dataclass

Với Python, dataclass cho phép đặt tên trường và định nghĩa kiểu rõ ràng:

```python
from dataclasses import dataclass
from typing import Hashable


@dataclass(frozen=True, slots=True)
class Edge:
    edge_id: int
    source: Hashable
    target: Hashable
    weight: float = 1.0
```

`frozen=True` giúp bản ghi không bị sửa trường sau khi tạo; `slots=True` giảm một phần overhead của object. Nếu cần cập nhật cạnh, có thể tạo bản ghi mới hoặc dùng một kiểu mutable có kiểm soát.

### 8.4. Chọn kiểu nào?

| Kiểu | Phù hợp khi | Điểm cần lưu ý |
| --- | --- | --- |
| Tuple | Thuật toán ngắn, schema cố định | Trường phụ thuộc vị trí |
| Dictionary | Schema linh hoạt, dữ liệu trao đổi | Overhead và lỗi chính tả tên khóa |
| Dataclass | Mô hình ứng dụng rõ trường, cần type hints | Cần định nghĩa lớp |
| Mảng song song | Dữ liệu lớn, tối ưu bộ nhớ/hiệu năng | Các mảng phải luôn đồng bộ |

Với một thư viện đồ thị có API rõ ràng, dataclass hoặc kiểu record tương đương thường giúp mã dễ đọc và dễ bảo trì.

## 9. Danh sách cạnh và mảng song song

Thay vì lưu một object cho mỗi cạnh, có thể lưu các mảng song song:

```text
edge_ids = [10, 11, 12]
sources  = [A,  A,  B]
targets  = [B,  C,  C]
weights  = [4,  7,  2]
```

Phần tử ở chỉ số `i` trong mỗi mảng mô tả cùng một cạnh.

Ưu điểm:

- Dữ liệu có thể liên tiếp và gọn hơn.
- Có thể truyền riêng mảng trọng số cho thư viện số học.
- Hữu ích khi xử lý hàng triệu cạnh theo kiểu vector hóa hoặc lưu dạng nhị phân.

Nhược điểm:

- Mọi thao tác phải giữ cùng độ dài và cùng thứ tự.
- Xóa/chèn một cạnh phải cập nhật tất cả mảng.
- Khó mở rộng schema vì phải thêm mảng mới.

Đây là một trade-off giữa hiệu năng bộ nhớ và sự đơn giản của mô hình.

## 10. Các bất biến của edge list

Một edge-list graph hợp lệ nên giữ các bất biến sau:

1. Mỗi cạnh trong danh sách có đủ hai endpoint.
2. Mọi endpoint đều thuộc tập đỉnh `V`.
3. Nếu dùng `edge_id`, ID phải duy nhất trong đồ thị.
4. Bản ghi cạnh phải tuân theo quy ước có hướng/vô hướng của đồ thị.
5. Mỗi cạnh logic chỉ được lưu một lần theo quy ước edge list đã chọn.
6. Cạnh song song chỉ bị loại nếu mô hình yêu cầu đồ thị đơn.
7. Self-loop chỉ bị từ chối nếu bài toán cấm chúng.
8. Nếu có chỉ mục phụ theo ID, chỉ mục phải khớp với danh sách cạnh.

### 10.1. Bất biến endpoint

Với mọi cạnh `e`:

\[
e.source\in V,\qquad e.target\in V.
\]

Nếu `add_edge` tự thêm endpoint chưa tồn tại, bất biến này được giữ tự động. Nếu API yêu cầu caller thêm đỉnh trước, thao tác thêm cạnh phải từ chối endpoint chưa đăng ký.

### 10.2. Bất biến số lượng và chỉ mục

Nếu lưu `edges` cùng dictionary `edge_by_id`:

\[
|edges|=|edge\_by\_id|
\]

và mỗi cạnh trong list phải có cùng bản ghi ở dictionary theo ID của nó. Mọi thao tác thêm/xóa phải cập nhật cả hai nơi.

## 11. Cài đặt Edge List Graph bằng Python

Cài đặt dưới đây có các lựa chọn:

- Tập đỉnh riêng để giữ đỉnh cô lập.
- Một danh sách cạnh, mỗi cạnh có ID riêng.
- Hỗ trợ đồ thị có hướng hoặc vô hướng.
- Giữ cạnh song song.
- Cho phép self-loop; ứng dụng có thể bổ sung chính sách từ chối nếu cần.
- Có dictionary tra cứu cạnh theo ID.

`add_edge` tự đăng ký hai endpoint. `remove_edge` xóa theo ID nên phân biệt được các cạnh song song.

```python
from dataclasses import dataclass
from typing import Hashable, Iterator


@dataclass(frozen=True, slots=True)
class Edge:
    edge_id: int
    source: Hashable
    target: Hashable
    weight: float = 1.0


class EdgeListGraph:
    def __init__(self, directed=False):
        self.directed = directed
        self.vertices = set()
        self.edges = []
        self.edge_by_id = {}
        self._next_edge_id = 0

    def add_vertex(self, vertex):
        self.vertices.add(vertex)

    def add_edge(self, source, target, weight=1.0):
        self.add_vertex(source)
        self.add_vertex(target)

        edge_id = self._next_edge_id
        self._next_edge_id += 1

        edge = Edge(edge_id, source, target, weight)
        self.edges.append(edge)
        self.edge_by_id[edge_id] = edge
        return edge_id

    def get_edge(self, edge_id):
        return self.edge_by_id[edge_id]

    def remove_edge(self, edge_id):
        edge = self.edge_by_id.pop(edge_id)
        self.edges.remove(edge)
        return edge

    def iter_edges(self) -> Iterator[Edge]:
        return iter(self.edges)

    def edges_between(self, u, v):
        for edge in self.edges:
            if self.directed:
                if edge.source == u and edge.target == v:
                    yield edge
            else:
                if (
                    (edge.source == u and edge.target == v)
                    or (edge.source == v and edge.target == u)
                ):
                    yield edge

    def outgoing_edges(self, vertex):
        if vertex not in self.vertices:
            raise KeyError(vertex)

        for edge in self.edges:
            if edge.source == vertex:
                yield edge
            elif not self.directed and edge.target == vertex:
                yield edge

    def neighbors(self, vertex):
        for edge in self.outgoing_edges(vertex):
            if edge.source == vertex:
                yield edge.target
            else:
                yield edge.source

    def out_degree(self, vertex):
        if not self.directed:
            raise ValueError("out_degree is defined here for directed graphs")
        return sum(1 for edge in self.edges if edge.source == vertex)

    def in_degree(self, vertex):
        if not self.directed:
            raise ValueError("in_degree is defined here for directed graphs")
        return sum(1 for edge in self.edges if edge.target == vertex)

    def degree(self, vertex):
        if self.directed:
            raise ValueError("Use in_degree and out_degree for directed graphs")
        if vertex not in self.vertices:
            raise KeyError(vertex)

        total = 0
        for edge in self.edges:
            if edge.source == vertex and edge.target == vertex:
                total += 2
            elif edge.source == vertex or edge.target == vertex:
                total += 1
        return total

    def validate(self):
        if len(self.edges) != len(self.edge_by_id):
            return False

        seen_ids = set()
        for edge in self.edges:
            if edge.edge_id in seen_ids:
                return False
            seen_ids.add(edge.edge_id)

            if edge.edge_id not in self.edge_by_id:
                return False
            if self.edge_by_id[edge.edge_id] != edge:
                return False
            if edge.source not in self.vertices:
                return False
            if edge.target not in self.vertices:
                return False

        if seen_ids and self._next_edge_id <= max(seen_ids):
            return False

        return True
```

### 11.1. Theo dõi một ví dụ

```python
graph = EdgeListGraph(directed=False)

graph.add_vertex("isolated")
e1 = graph.add_edge("A", "B", 4.5)
e2 = graph.add_edge("A", "B", 6.0)  # cạnh song song
e3 = graph.add_edge("B", "C", 2.0)
e4 = graph.add_edge("C", "C", 1.0)  # self-loop

assert graph.validate()
assert len(graph.vertices) == 4
assert len(graph.edges) == 4
assert len(list(graph.edges_between("A", "B"))) == 2
assert graph.degree("C") == 3

graph.remove_edge(e1)
assert graph.validate()
assert len(list(graph.edges_between("A", "B"))) == 1
```

Đỉnh `isolated` vẫn tồn tại dù không xuất hiện trong bất kỳ cạnh nào. Hai cạnh A–B được phân biệt bằng `e1` và `e2`. Self-loop tại C đóng góp 2 vào bậc vô hướng, còn cạnh B–C đóng góp thêm 1, nên `degree(C) = 3`.

## 12. Tính bậc đỉnh từ danh sách cạnh

Danh sách cạnh không lưu sẵn các láng giềng theo từng đỉnh. Để tính bậc, ta thường quét toàn bộ `E`.

### 12.1. Đồ thị vô hướng

Bậc của đỉnh `v` là số đầu mút cạnh liên thuộc với `v`. Một cạnh thường đóng góp 1 vào bậc mỗi đầu mút; self-loop đóng góp 2 vào bậc của chính đỉnh đó.

\[
degree(v)=\sum_{e\in E}
\begin{cases}
2 & e=(v,v)\\
1 & v\text{ là đúng một đầu mút của }e\\
0 & \text{ngược lại}
\end{cases}
\]

Định lý bắt tay:

\[
\sum_{v\in V}degree(v)=2|E|.
\]

Định lý vẫn đúng khi có self-loop, vì một loop đóng góp hai đầu mút tại cùng đỉnh.

### 12.2. Đồ thị có hướng

Với cạnh `u → v`:

- Đóng góp 1 vào `out_degree(u)`.
- Đóng góp 1 vào `in_degree(v)`.

Một self-loop `v → v` đóng góp 1 vào cả in-degree và out-degree của v.

\[
\sum_{v\in V}out\_degree(v)=|E|
\]

\[
\sum_{v\in V}in\_degree(v)=|E|.
\]

### 12.3. Vì sao phải giữ các đỉnh cô lập?

Đỉnh cô lập có bậc 0 nhưng vẫn là thành viên của V. Nếu chỉ duyệt endpoint trong danh sách cạnh để tạo bảng bậc, các đỉnh cô lập sẽ biến mất. Hãy khởi tạo bậc 0 cho mọi đỉnh trong `V` trước khi cộng đóng góp của từng cạnh.

## 13. Chi phí truy vấn trên edge list

Gọi `V = |V|` là số đỉnh và `E = |E|` là số cạnh.

| Thao tác | Edge list cơ bản | Giải thích |
| --- | ---: | --- |
| Duyệt mọi cạnh | `O(E)` | Đi qua từng bản ghi đúng một lần |
| Thêm cạnh | `O(1)` khấu hao | Append list và cập nhật ID map |
| Tìm cạnh theo ID | `O(1)` kỳ vọng | Dùng dictionary `edge_by_id` |
| Xóa cạnh theo ID | `O(E)` | Tìm và loại bản ghi khỏi list |
| Tìm cạnh giữa u và v | `O(E)` | Quét các endpoint |
| Liệt kê cạnh kề v | `O(E)` | Kiểm tra mỗi cạnh |
| Tính bậc một đỉnh | `O(E)` | Quét toàn bộ danh sách |
| Tính bậc mọi đỉnh | `O(V+E)` | Khởi tạo V rồi quét E |
| Sắp xếp cạnh | `O(E log E)` | Theo trọng số hoặc khóa khác |

Nếu không có dictionary tra ID, tìm cạnh theo ID cũng cần `O(E)`. Chỉ mục phụ cải thiện truy vấn cụ thể nhưng tiêu tốn thêm `O(E)` bộ nhớ và phải được cập nhật đồng bộ.

### 13.1. Chi phí bộ nhớ

Edge list cần:

\[
O(V+E)
\]

nếu lưu tập đỉnh riêng và một bản ghi cho mỗi cạnh. Nếu chỉ lưu danh sách cạnh mà không lưu `V`, bộ nhớ biểu diễn trực tiếp là `O(E)` nhưng không thể giữ thông tin đỉnh cô lập.

Mỗi bản ghi có số trường cố định thì dung lượng là tuyến tính theo số cạnh. Nếu `attributes` chứa payload lớn, bộ nhớ thực tế còn phụ thuộc kích thước metadata.

## 14. Edge list và adjacency list khác nhau thế nào?

Hai cách biểu diễn trả lời hai kiểu truy vấn khác nhau:

| Tiêu chí | Edge list | Adjacency list |
| --- | --- | --- |
| Lưu trữ chính | Một bản ghi cho mỗi cạnh | Danh sách láng giềng theo từng đỉnh |
| Duyệt tất cả cạnh | `O(E)` | `O(V+E)` nếu duyệt mọi danh sách |
| Liệt kê láng giềng của v | `O(E)` | `O(degree(v))` |
| Kiểm tra có cạnh u–v | `O(E)` cơ bản | Thường `O(degree(u))`, hoặc nhanh hơn nếu dùng set/map |
| Thêm cạnh | `O(1)` khấu hao | Thường `O(1)` khấu hao mỗi đầu mút |
| Lưu cạnh song song | Tự nhiên, mỗi record riêng | Có thể lưu nhiều entry cho cùng neighbor |
| Thuận tiện sắp xếp cạnh | Rất thuận tiện | Thường phải gom hoặc duyệt các danh sách |
| Thuận tiện BFS/DFS | Kém nếu quét cạnh mỗi lần mở rộng | Tốt vì truy cập trực tiếp láng giềng |

Edge list thường phù hợp với thuật toán cần xét toàn bộ cạnh. Adjacency list thường phù hợp với thuật toán thường xuyên mở rộng từ một đỉnh sang các láng giềng.

## 15. Chuyển edge list sang adjacency list

Với đồ thị có hướng, mỗi cạnh `u → v` thêm `v` vào danh sách kề đi ra của `u`.

Với đồ thị vô hướng, một cạnh `{u,v}` thêm mỗi đầu mút vào danh sách của đầu mút kia. Nếu là self-loop, quy ước adjacency list thường ghi hai lần tại cùng danh sách để phản ánh hai đầu mút của loop khi tính bậc; một số API neighbor có thể chỉ muốn liệt kê đỉnh kề một lần. Cần chọn rõ mục đích.

Ví dụ chuyển đổi:

```python
def to_adjacency_list(graph):
    adjacency = {vertex: [] for vertex in graph.vertices}

    for edge in graph.edges:
        adjacency[edge.source].append(
            (edge.target, edge.edge_id, edge.weight)
        )

        if not graph.directed:
            adjacency[edge.target].append(
                (edge.source, edge.edge_id, edge.weight)
            )

    return adjacency
```

Trong phiên bản này, self-loop của đồ thị vô hướng được thêm hai lần vào cùng một danh sách. Cạnh song song cũng tạo nhiều entry riêng vì mỗi cạnh có `edge_id` riêng.

### 15.1. Vì sao giữ edge_id trong adjacency list?

Nếu chỉ lưu neighbor và weight, hai cạnh song song có cùng neighbor và weight có thể không phân biệt được khi xóa hoặc cập nhật một cạnh cụ thể. Giữ `edge_id` cho phép adjacency list tham chiếu ngược về bản ghi gốc.

Nếu ứng dụng chỉ cần tìm đường và không cần thao tác trên từng cạnh riêng, có thể bỏ ID để giảm bộ nhớ. Đó là quyết định theo workload.

## 16. Thuật toán nào hợp với edge list?

### 16.1. Kruskal

Kruskal cần sắp xếp toàn bộ cạnh theo trọng số. Edge list là đầu vào tự nhiên:

1. Sao chép hoặc sắp xếp danh sách cạnh theo weight tăng dần.
2. Dùng DSU để kiểm tra hai endpoint đã cùng thành phần chưa.
3. Nếu khác thành phần, chọn cạnh và union hai tập.
4. Dừng khi đã chọn `V-1` cạnh trong đồ thị liên thông.

Chi phí sắp xếp là `O(E log E)`. Các thao tác DSU gần hằng số khấu hao, nên phần sắp xếp thường chi phối.

### 16.2. Bellman–Ford

Bellman–Ford lặp qua toàn bộ cạnh để nới lỏng khoảng cách:

\[
dist[v]\gets\min(dist[v],dist[u]+w(u,v)).
\]

Danh sách cạnh cho phép quét toàn bộ `E` trực tiếp trong mỗi vòng. Với tối đa `V-1` vòng, độ phức tạp là `O(VE)`, cộng một lượt kiểm tra chu trình âm.

### 16.3. BFS và DFS

BFS/DFS thường cần liệt kê láng giềng của đỉnh hiện tại. Nếu dùng edge list thuần, mỗi lần mở rộng một đỉnh có thể phải quét toàn bộ `E`; với nhiều đỉnh, tổng chi phí có thể lên tới `O(VE)`.

Chuyển sang adjacency list thường giúp BFS/DFS chạy trong `O(V+E)`.

### 16.4. Dijkstra

Dijkstra thường cần lấy các cạnh đi ra từ đỉnh vừa được chọn. Edge list thuần không cung cấp danh sách cạnh đi ra nhanh, nên phải quét nhiều cạnh. Adjacency list thường là biểu diễn phù hợp hơn cho Dijkstra trên đồ thị thưa.

Edge list vẫn có thể là định dạng đầu vào; chương trình có thể chuyển đổi sang adjacency list trước khi chạy.

## 17. Sắp xếp và lọc cạnh

Một lợi thế của edge list là có thể thao tác theo toàn bộ bản ghi:

- Sắp xếp theo trọng số.
- Lọc cạnh theo loại.
- Lấy các cạnh có capacity vượt ngưỡng.
- Tìm cạnh có endpoint thuộc một nhóm.
- Xuất dữ liệu cho công cụ phân tích khác.

Ví dụ sắp xếp:

```python
sorted_edges = sorted(
    graph.edges,
    key=lambda edge: (edge.weight, edge.edge_id),
)
```

Thêm `edge_id` làm tiêu chí phụ giúp kết quả ổn định khi nhiều cạnh có cùng trọng số. Nếu chỉ cần thứ tự theo trọng số, có thể dùng riêng `edge.weight`.

### 17.1. Không thay đổi danh sách trong lúc đang duyệt

Nếu xóa hoặc chèn trực tiếp vào list trong khi đang lặp, một số phần tử có thể bị bỏ qua hoặc duyệt lại tùy thao tác. Cách an toàn là:

- Tạo danh sách kết quả mới khi lọc.
- Thu thập ID cần xóa rồi xóa sau vòng lặp.
- Dùng cấu trúc phù hợp nếu cập nhật liên tục.

## 18. Xóa và cập nhật cạnh

### 18.1. Xóa theo ID

Với một ID riêng, dictionary cho phép tìm bản ghi trong `O(1)` kỳ vọng. Nhưng nếu lưu cạnh trong Python list, việc loại phần tử khỏi list vẫn cần tìm vị trí và dịch các phần tử phía sau, nên tổng chi phí `O(E)`.

Nếu cần xóa rất thường xuyên:

- Dùng dictionary làm kho cạnh chính, với `edge_id → Edge`.
- Dùng cấu trúc hỗ trợ xóa nhanh hoặc danh sách liên kết có handle.
- Dùng mảng vị trí và swap-delete nếu không cần giữ thứ tự cạnh.

Mỗi lựa chọn có trade-off về thứ tự duyệt, bộ nhớ và tính phức tạp của chỉ mục.

### 18.2. Cập nhật trọng số

Nếu bản ghi là immutable, cập nhật bằng cách tạo bản ghi mới có cùng ID và thay thế bản ghi cũ trong kho lưu trữ. Nếu dùng list và map cùng lúc, phải cập nhật cả hai.

Một cách đơn giản là lưu dictionary làm nguồn dữ liệu chính và tạo list cạnh khi cần xuất hoặc sắp xếp. Khi đó cập nhật theo ID thuận tiện hơn, nhưng thứ tự duyệt cần được xác định riêng.

### 18.3. Xóa đỉnh

Xóa một đỉnh thường kéo theo xóa tất cả cạnh có endpoint là đỉnh đó. Với edge list thuần, cần quét toàn bộ cạnh để lọc các bản ghi liên quan, tốn `O(E)`.

Sau đó xóa đỉnh khỏi `V`. Nếu có chỉ mục phụ theo endpoint, thao tác có thể nhanh hơn nhưng cần duy trì các chỉ mục đó mỗi khi thêm/xóa cạnh.

## 19. Lưu trữ, tuần tự hóa và trao đổi dữ liệu

Edge list dễ ghi ra file vì mỗi cạnh là một bản ghi độc lập. Một định dạng CSV đơn giản:

```text
edge_id,source,target,weight
10,A,B,4.5
11,A,C,2.0
12,C,D,6.0
```

Tuy nhiên, để tái tạo đúng đồ thị, file cạnh có thể chưa đủ vì các đỉnh cô lập không xuất hiện trong đó. Có thể lưu thêm file vertex:

```text
vertex_id
A
B
C
D
isolated
```

Khi nhập dữ liệu:

1. Đọc tập đỉnh.
2. Tạo các đỉnh trước.
3. Đọc từng bản ghi cạnh.
4. Kiểm tra endpoint tồn tại hoặc áp dụng chính sách tự thêm.
5. Kiểm tra ID trùng, kiểu trọng số và quy tắc hướng.
6. Xác minh bất biến sau khi nhập.

### 19.1. Định dạng dữ liệu cần lưu quy ước đồ thị

File nên ghi rõ:

- Đồ thị có hướng hay vô hướng.
- Có cho phép cạnh song song hay không.
- Có cho phép self-loop hay không.
- Đơn vị và ý nghĩa của weight.
- Quy tắc xử lý endpoint không tồn tại.

Nếu thiếu các thông tin này, cùng một danh sách bản ghi có thể bị diễn giải thành các đồ thị khác nhau.

## 20. Những lỗi thường gặp

### Lỗi 1 — Chỉ lưu cạnh mà quên tập đỉnh

Các đỉnh cô lập biến mất. Hãy lưu `V` riêng nếu chúng là thành viên hợp lệ của đồ thị.

### Lỗi 2 — Lưu hai bản ghi cho một cạnh vô hướng

Nếu edge list quy ước một bản ghi cho mỗi cạnh vô hướng, tự thêm bản ghi ngược sẽ làm số cạnh và các phép đếm bị nhân đôi.

### Lỗi 3 — Xem (u,v) và (v,u) là khác nhau trong đồ thị vô hướng

Hai cặp này cùng biểu diễn một cạnh logic trong đồ thị vô hướng. Có thể chuẩn hóa endpoint nếu cần khóa so sánh.

### Lỗi 4 — Gộp các cạnh song song

Hai cạnh cùng endpoint có thể là hai kết nối riêng. Chỉ gộp chúng khi mô hình bài toán yêu cầu đồ thị đơn hoặc có quy tắc tổng hợp rõ ràng.

### Lỗi 5 — Không cấp ID riêng cho cạnh song song

Không thể xóa hoặc cập nhật đúng một cạnh nếu chỉ định danh bằng cặp endpoint. Dùng edge ID khi cần thao tác riêng.

### Lỗi 6 — Nhầm weight với capacity

Weight biểu diễn chi phí/độ dài theo thuật toán; capacity là giới hạn luồng. Hai trường có ngữ nghĩa khác nhau.

### Lỗi 7 — Mặc định trọng số không âm

Một số thuật toán chấp nhận trọng số âm. Hãy kiểm tra điều kiện của thuật toán, không âm thầm sửa dữ liệu.

### Lỗi 8 — Tính bậc self-loop thành 1 trong đồ thị vô hướng

Self-loop có hai đầu mút tại cùng một đỉnh, nên đóng góp 2 vào bậc vô hướng.

### Lỗi 9 — Quên cạnh ngược khi chuyển đồ thị vô hướng sang adjacency list

Một cạnh vô hướng cần xuất hiện trong danh sách kề của cả hai đầu mút. Với self-loop, quy ước bậc chuẩn thường thêm hai entry tại cùng đỉnh.

### Lỗi 10 — Dùng edge list thuần cho truy vấn láng giềng dày đặc

Mỗi lần tìm láng giềng phải quét `E`. Nếu BFS/DFS là thao tác chính, adjacency list thường phù hợp hơn.

### Lỗi 11 — Xóa khỏi map nhưng quên xóa khỏi list

Hai bản sao lưu trữ mất đồng bộ. Mọi thao tác cập nhật phải giữ các bất biến của chỉ mục phụ.

### Lỗi 12 — Giả định thứ tự list là định danh cạnh

Xóa hoặc sắp xếp có thể thay đổi vị trí. Dùng `edge_id` ổn định thay vì index hiện tại của list.

## 21. Bài tập tự kiểm tra

**Bài 1 — Đỉnh cô lập.** Đồ thị có `V = {A,B,C,D}` và `E = {(A,B),(B,C)}`. Đỉnh nào cô lập? Vì sao edge list không đủ để suy ra toàn bộ V?

**Bài 2 — Có hướng.** Với cạnh `A → B`, có thể suy ra `B → A` tồn tại không? Hãy viết danh sách nếu cả hai hướng đều có.

**Bài 3 — Vô hướng.** Vì sao một cạnh `{A,B}` thường chỉ được lưu một lần trong edge list?

**Bài 4 — Cạnh song song.** Có hai tuyến riêng nối A và B. Cần lưu trường nào để xóa đúng một tuyến?

**Bài 5 — Self-loop.** Một self-loop tại C đóng góp bao nhiêu vào bậc của C trong đồ thị vô hướng?

**Bài 6 — Bậc có hướng.** Với các cạnh `A→B`, `C→B`, `B→B`, hãy tính in-degree và out-degree của B.

**Bài 7 — Độ phức tạp.** Vì sao tìm một cạnh giữa u và v trong edge list cơ bản là `O(E)`?

**Bài 8 — Chỉ mục ID.** Dictionary giúp tìm cạnh theo ID nhanh, nhưng vì sao xóa khỏi Python list vẫn là `O(E)`?

**Bài 9 — Chọn biểu diễn.** Kruskal và BFS có xu hướng phù hợp với edge list hay adjacency list? Giải thích.

**Bài 10 — Trọng số.** Vì sao cấu trúc edge record có thể lưu trọng số âm nhưng Dijkstra vẫn phải từ chối đồ thị có cạnh âm?

**Bài 11 — Chuyển đổi.** Một cạnh vô hướng A–B được chuyển sang adjacency list như thế nào? Nếu A=B thì quy ước bậc chuẩn cần xử lý ra sao?

**Bài 12 — Bất biến.** Nêu ít nhất bốn bất biến cần kiểm tra khi edge list có ID và chỉ mục `edge_by_id`.

### Gợi ý đáp án chọn lọc

- **Bài 1:** D cô lập; edge list không ghi nhận D vì D không là endpoint của cạnh nào.
- **Bài 2:** Không. Nếu cả hai hướng tồn tại, lưu `(A,B)` và `(B,A)` thành hai bản ghi.
- **Bài 3:** Vì edge list lưu một bản ghi cho mỗi cạnh logic; lưu thêm chiều ngược sẽ đếm trùng.
- **Bài 4:** Một `edge_id` duy nhất cho mỗi tuyến/cạnh.
- **Bài 5:** 2.
- **Bài 6:** `in-degree(B)=3` và `out-degree(B)=1`; cạnh loop đóng góp một vào cả hai.
- **Bài 7:** Phải kiểm tra endpoint của tối đa E bản ghi nếu không có chỉ mục theo cặp đỉnh.
- **Bài 8:** List cần tìm phần tử và dịch các phần tử sau vị trí xóa; dictionary chỉ làm bước tra ID nhanh.
- **Bài 9:** Kruskal thuận tiện với edge list vì sắp xếp mọi cạnh; BFS thuận tiện với adjacency list vì cần láng giềng từng đỉnh.
- **Bài 10:** Edge list là mô hình dữ liệu tổng quát; điều kiện trọng số là ràng buộc của thuật toán Dijkstra.
- **Bài 11:** Thêm B vào adjacency[A] và A vào adjacency[B]. Với self-loop vô hướng, quy ước bậc chuẩn đếm hai đầu mút tại cùng đỉnh.
- **Bài 12:** Endpoint thuộc V; ID duy nhất; list và map cùng số lượng; map trỏ đúng record; mỗi cạnh chỉ lưu theo quy ước hướng; ID kế tiếp không đụng ID đã cấp.

## 22. Ghi nhớ

Danh sách cạnh lưu đồ thị dưới dạng một bản ghi cho mỗi cạnh logic, còn tập đỉnh cần được giữ riêng để không mất các đỉnh cô lập. Bản ghi cơ bản có hai endpoint; có thể mở rộng bằng `edge_id`, weight, capacity và metadata. Đồ thị có hướng phân biệt `(u,v)` với `(v,u)`; đồ thị vô hướng thường lưu một bản ghi cho cạnh `{u,v}`. ID riêng giúp phân biệt cạnh song song và cập nhật/xóa đúng cạnh. Edge list duyệt toàn bộ cạnh trong `O(E)`, thêm cạnh cuối trong `O(1)` khấu hao, nhưng truy vấn láng giềng và bậc một đỉnh thường cần `O(E)`. Cấu trúc này phù hợp với Kruskal, Bellman–Ford, lọc/sắp xếp cạnh và trao đổi dữ liệu; BFS/DFS hoặc Dijkstra thường cần adjacency list để truy cập láng giềng hiệu quả. Luôn giữ rõ quy ước hướng, self-loop, cạnh song song, trọng số và các bất biến của chỉ mục phụ.
