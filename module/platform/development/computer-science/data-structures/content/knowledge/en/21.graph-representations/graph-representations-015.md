# So sánh lưu đối tượng đỉnh với các mảng chỉ số liên tiếp

Khi cài đặt đồ thị, ta có thể biểu diễn mỗi đỉnh bằng một **đối tượng riêng** có thuộc tính và danh sách láng giềng, hoặc gán cho mỗi đỉnh một **chỉ số nguyên liên tiếp** rồi lưu dữ liệu trong các mảng. Cả hai cách đều biểu diễn được cùng một đồ thị, nhưng khác nhau về bộ nhớ, cách truy cập, chi phí cập nhật và tốc độ duyệt.

Biểu diễn bằng đối tượng thường dễ đọc và thuận tiện khi mỗi đỉnh mang nhiều dữ liệu nghiệp vụ hoặc đồ thị thay đổi thường xuyên. Biểu diễn bằng chỉ số giúp thuật toán làm việc trên dữ liệu gọn, giảm truy cập con trỏ và tận dụng cache. Với đồ thị tĩnh lớn, có thể nén danh sách kề thành **CSR** (*Compressed Sparse Row*) để lưu cạnh trong các mảng liên tiếp.

Bài học thuộc chương **Biểu diễn đồ thị** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; nhấn mạnh bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này tập trung vào **so sánh lưu đối tượng đỉnh với các mảng chỉ số liên tiếp**, gồm mô hình dữ liệu, chi phí bộ nhớ, locality, ánh xạ định danh, cài đặt BFS, cập nhật đồ thị và cách chọn biểu diễn theo workload.

Sau bài học, bạn có thể:

- Mô tả đồ thị khi đỉnh là đối tượng có tham chiếu trực tiếp đến láng giềng.
- Mô tả đồ thị khi đỉnh được đánh số từ `0` đến `V-1` và dữ liệu nằm trong các mảng.
- Phân biệt adjacency list dùng chỉ số với CSR lưu cạnh trong một vùng liên tiếp.
- Giải thích chi phí của con trỏ, object header, hash map và cấp phát riêng lẻ.
- Giải thích cache locality và vì sao mảng thường thuận lợi cho các vòng lặp duyệt đồ thị.
- Chuyển nhãn hoặc đối tượng đỉnh thành chỉ số ổn định.
- Cài đặt và so sánh BFS trên hai biểu diễn.
- Chọn mô hình theo yêu cầu cập nhật, bộ nhớ, loại truy vấn và kích thước đồ thị.

## 1. Hai cách nhìn về cùng một đồ thị

Đồ thị gồm tập đỉnh `V` và tập cạnh `E`. Với đồ thị có hướng, cạnh `(u,v)` đi từ `u` đến `v`; với đồ thị vô hướng, cạnh biểu diễn quan hệ hai chiều.

Xét mạng đường đi:

```text
A ---- B ---- C
       |
       D

Các cạnh vô hướng:
(A,B), (B,C), (B,D)
```

Đồ thị này có bốn đỉnh và ba cạnh. Ta có thể lưu nó bằng đối tượng hoặc bằng chỉ số.

### 1.1. Đỉnh là đối tượng

Mỗi đỉnh là một object có định danh và danh sách láng giềng:

```python
class Vertex:
    def __init__(self, label: str):
        self.label = label
        self.neighbors: list[Vertex] = []


a = Vertex("A")
b = Vertex("B")
c = Vertex("C")
d = Vertex("D")

a.neighbors.append(b)
b.neighbors.extend([a, c, d])
c.neighbors.append(b)
d.neighbors.append(b)
```

`b.neighbors` giữ tham chiếu trực tiếp đến các object `a`, `c`, `d`. Khi duyệt đồ thị, thuật toán lấy một object rồi đọc thuộc tính `neighbors` của nó.

Nếu cần tra đỉnh theo nhãn, thường thêm một dictionary:

```python
vertices = {
    vertex.label: vertex
    for vertex in (a, b, c, d)
}

start = vertices["A"]
```

### 1.2. Đỉnh là chỉ số nguyên

Gán chỉ số liên tiếp:

| Nhãn | Chỉ số |
| --- | ---: |
| A | 0 |
| B | 1 |
| C | 2 |
| D | 3 |

Danh sách kề lưu chỉ số của các đỉnh láng giềng:

```python
labels = ["A", "B", "C", "D"]
adj = [
    [1],          # A
    [0, 2, 3],    # B
    [1],          # C
    [1],          # D
]
```

Đỉnh `u` được biểu diễn bằng số nguyên; các láng giềng của nó nằm trong `adj[u]`. Những thuộc tính khác như màu, khoảng cách, cha trong BFS hoặc trọng số đỉnh có thể lưu ở các mảng song song:

```python
visited = [False] * len(labels)
distance = [-1] * len(labels)
parent = [-1] * len(labels)
```

Ở đây `distance[u]` và `parent[u]` thuộc về đỉnh có chỉ số `u`.

### 1.3. Đồ thị không thay đổi

Hai biểu diễn chỉ là hai cách mã hóa. Với cùng tập đỉnh và cạnh, chúng phải cho cùng kết quả về:

- Đỉnh nào kề với một đỉnh cho trước.
- Đường đi nào tồn tại.
- Số thành phần liên thông.
- Kết quả BFS/DFS và các thuật toán đồ thị khác.

Khác biệt nằm ở cách ánh xạ dữ liệu và chi phí thực thi, không nằm ở định nghĩa toán học của đồ thị.

## 2. Biểu diễn bằng đối tượng đỉnh

Trong mô hình hướng đối tượng, mỗi đỉnh có thể chứa dữ liệu nghiệp vụ và các tham chiếu đến đỉnh khác.

Ví dụ một mạng xã hội:

```python
class Person:
    def __init__(self, user_id: str, name: str):
        self.user_id = user_id
        self.name = name
        self.following: set[Person] = set()


alice = Person("u-101", "Alice")
bob = Person("u-205", "Bob")

alice.following.add(bob)
```

Object `Person` vừa là đỉnh, vừa giữ thuộc tính miền nghiệp vụ. Cạnh được biểu diễn bằng tham chiếu từ Alice đến Bob.

### 2.1. Cấu trúc và thao tác

Một đồ thị object thường có:

- Một object cho mỗi đỉnh.
- Một danh sách hoặc set láng giềng trong mỗi đỉnh.
- Một dictionary từ ID/nhãn đến object nếu cần tìm đỉnh theo ID.
- Các thuộc tính khác gắn trực tiếp vào object.

Các thao tác thường gặp:

| Thao tác | Chi phí điển hình |
| --- | --- |
| Truy cập thuộc tính đỉnh đã có tham chiếu | `O(1)` |
| Tìm đỉnh theo ID qua dictionary | `O(1)` trung bình |
| Duyệt láng giềng của `u` | `O(degree(u))` |
| Thêm cạnh vào list kề | `O(1)` khấu hao |
| Thêm cạnh vào set kề | `O(1)` trung bình |
| Kiểm tra cạnh trong set kề | `O(1)` trung bình |
| Xóa một cạnh khỏi list kề | `O(degree(u))` |
| Xóa một cạnh khỏi set kề | `O(1)` trung bình |

Với đồ thị vô hướng, thêm hoặc xóa một cạnh thường phải cập nhật cả hai danh sách kề.

### 2.2. Ưu điểm

- Mã gần với mô hình miền: `person.following`, `city.roads`, `service.dependencies`.
- Mỗi đỉnh có thể mang nhiều trường dữ liệu khác nhau.
- Dễ gắn hành vi hoặc phương thức vào đỉnh.
- Thêm đỉnh mới tự nhiên; không cần đánh số lại toàn bộ dữ liệu.
- Tham chiếu trực tiếp thuận tiện khi các thành phần khác trong ứng dụng đã giữ object.

### 2.3. Chi phí

Mỗi object thường có object header, vùng nhớ thuộc tính và tham chiếu đến các object khác. Danh sách kề chứa các tham chiếu, không phải bản thân dữ liệu đỉnh được đặt liền nhau.

- Nhiều object nhỏ có thể được cấp phát ở các vị trí rời rạc.
- Mỗi tham chiếu cần một lần dereference để đến object đích.
- Set/dictionary cần bảng băm và metadata.
- Garbage collector hoặc bộ cấp phát phải quản lý nhiều object.
- Vòng lặp thuật toán thường truy cập nhiều vùng nhớ khác nhau.

Trong ngôn ngữ có object model nặng như Python, chi phí cố định của một object có thể lớn hơn nhiều lần kích thước một số nguyên hoặc một trường dữ liệu đơn.

## 3. Biểu diễn bằng chỉ số liên tiếp

Trong mô hình chỉ số, mỗi đỉnh nhận một số nguyên trong khoảng `[0,V)`. Các thuộc tính được đặt ở vị trí tương ứng trong mảng.

### 3.1. Mảng chỉ số và danh sách kề

Một dạng phổ biến là mảng chứa danh sách kề:

```python
labels = ["A", "B", "C", "D"]
adj = [[1], [0, 2, 3], [1], [1]]

# Thuộc tính song song theo chỉ số đỉnh.
weight = [1.0, 2.5, 1.2, 3.0]
visited = bytearray(len(labels))
distance = [-1] * len(labels)
```

Chỉ số đỉnh `u` là khóa truy cập đến mọi thuộc tính tương ứng. Ví dụ `weight[u]` là trọng số của đỉnh `u`, còn `adj[u]` là danh sách láng giềng.

Đây là **indexed adjacency list**. Mảng ngoài có thứ tự chỉ số liên tiếp, nhưng mỗi `adj[u]` vẫn có thể là một vùng nhớ riêng.

### 3.2. CSR: lưu cạnh trong các mảng liên tiếp

Nếu đồ thị ít thay đổi và cần duyệt nhanh, có thể lưu danh sách kề bằng CSR (*Compressed Sparse Row*). CSR dùng hai mảng chính:

- `offsets`: độ dài `V+1`, xác định đoạn láng giềng của từng đỉnh.
- `neighbors`: nối tất cả danh sách kề thành một mảng dài `2E` cho đồ thị vô hướng hoặc `E` cho đồ thị có hướng.

Láng giềng của đỉnh `u` nằm ở:

`neighbors[offsets[u]:offsets[u+1]]`.

Ví dụ:

```text
adj:
0: [1]
1: [0, 2, 3]
2: [1]
3: [1]

offsets   = [0, 1, 4, 5, 6]
neighbors = [1, 0, 2, 3, 1, 1]

Đỉnh 1 có neighbors[1:4] = [0, 2, 3].
```

`offsets[u]` là vị trí bắt đầu; `offsets[u+1]` là vị trí ngay sau láng giềng cuối. Vì vậy mọi láng giềng của một đỉnh nằm liên tiếp.

### 3.3. Trọng số cạnh

Với đồ thị có trọng số, có thể dùng mảng `edge_weights` song song với `neighbors`:

```text
neighbors    = [1, 0, 2, 3, 1, 1]
edge_weights = [4, 4, 7, 2, 7, 2]
offsets      = [0, 1, 4, 5, 6]
```

Phần tử `neighbors[p]` và `edge_weights[p]` mô tả cùng một cạnh. Cần giữ bất biến rằng hai mảng có cùng độ dài và các phần tử ở cùng vị trí luôn thuộc cùng cạnh.

## 4. Vì sao mảng thường có locality tốt?

CPU không chỉ lấy đúng một phần tử cần dùng; nó thường tải dữ liệu theo các cache line chứa nhiều byte liên tiếp. Khi chương trình truy cập các phần tử gần nhau, một lần tải cache line có thể phục vụ nhiều lần đọc tiếp theo.

### 4.1. Truy cập qua object

Với danh sách kề chứa object:

1. Đọc tham chiếu từ danh sách.
2. Theo tham chiếu đến object đỉnh.
3. Đọc thuộc tính hoặc danh sách láng giềng của object đó.
4. Lặp lại với các object tiếp theo.

Các object có thể nằm rải rác trong heap, nên CPU có thể phải tải nhiều cache line khác nhau. Đây là pointer chasing.

### 4.2. Truy cập qua chỉ số

Với CSR:

1. Đọc hai offset của đỉnh `u`.
2. Duyệt đoạn liên tiếp trong `neighbors`.
3. Lấy chỉ số `v` rồi truy cập `distance[v]`, `visited[v]` hoặc `weight[v]`.

Việc đọc danh sách láng giềng đi tuần tự trên một mảng. Điều này giúp prefetcher và cache hoạt động hiệu quả hơn trong nhiều workload.

### 4.3. Sơ đồ khác biệt

```text
Đối tượng:
adj[A] -> object B -> adj[B] -> object C ...
   |          |          |
   v          v          v
vùng nhớ    vùng nhớ    vùng nhớ
có thể rời rạc

CSR:
offsets[u] --------+
                   v
neighbors: [ ... v0 v1 v2 v3 v4 ... ]
                   ^^^^^^^^^
                   đoạn liên tiếp của u
```

Locality tốt không có nghĩa mọi truy cập chỉ số đều liên tục. `visited[v]` vẫn có thể truy cập ngẫu nhiên nếu các chỉ số láng giềng phân tán. Lợi thế rõ nhất là bản thân danh sách cạnh được lưu tuần tự, và các mảng metadata theo đỉnh có thể đóng gói liên tục.

## 5. Bộ nhớ: số lượng phần tử và chi phí cố định

Với đồ thị có `V` đỉnh và `E` cạnh:

- Object adjacency list vẫn cần `O(V+E)` tham chiếu và cấu trúc.
- Indexed adjacency list cần `O(V+E)` phần tử chỉ số.
- CSR cần `O(V+E)` phần tử trong `offsets` và `neighbors`.

Cả ba đều có cùng bậc độ phức tạp tiệm cận. Khác biệt thực tế đến từ kích thước mỗi phần tử, số object, dung lượng dự phòng và metadata.

### 5.1. Các thành phần bộ nhớ

| Thành phần | Object graph | Indexed adjacency list | CSR |
| --- | --- | --- | --- |
| Đỉnh | Object và thuộc tính | Chỉ số, mảng thuộc tính | Chỉ số, mảng thuộc tính |
| Cạnh | Tham chiếu object hoặc entry set | Số nguyên trong list kề | Số nguyên trong mảng `neighbors` |
| Cấu trúc ngoài | Có thể cần ID map | Mảng ngoài theo đỉnh | `offsets` |
| Cấp phát | Nhiều object/list/set | Mảng ngoài và danh sách con | Ít mảng lớn |
| Bộ nhớ dư | Capacity của list/set, object header | Capacity của từng list kề | Thường ít slack sau khi đóng gói |
| Metadata thuật toán | Thường gắn trên object hoặc map | Mảng song song | Mảng song song |

### 5.2. Ví dụ ước lượng CSR

Giả sử đồ thị vô hướng có:

- `V = 1.000.000` đỉnh.
- `E = 5.000.000` cạnh.
- Mỗi chỉ số dùng số nguyên 32-bit.

CSR cần:

- `offsets`: `V+1` số nguyên, khoảng 4 MB.
- `neighbors`: `2E` số nguyên, khoảng 40 MB.
- Tổng hai mảng: khoảng 44 MB, chưa tính trọng số, văn bản nhãn, capacity phụ hoặc mảng thuật toán.

Nếu dùng 64-bit cho chỉ số, hai mảng xấp xỉ 88 MB. Mảng trọng số 32-bit cho mỗi cung sẽ thêm khoảng 40 MB.

Đây là kích thước dữ liệu đóng gói, chẳng hạn typed array hoặc vector trong ngôn ngữ hệ thống. Một `list[int]` trong Python lưu tham chiếu đến object số nguyên và có overhead lớn hơn đáng kể; không nên lấy 4 byte làm chi phí thực tế của một phần tử `int` trong Python list.

### 5.3. Định lượng object graph

Không có một con số byte cố định cho object graph vì nó phụ thuộc:

- Ngôn ngữ và runtime.
- Kích thước object header.
- Object có dictionary thuộc tính riêng hay dùng layout tối ưu.
- List hay set được dùng cho láng giềng.
- Bộ cấp phát và garbage collector.
- Có giữ thêm map từ ID đến object hay không.

Do đó, hãy dùng profiler hoặc đo bộ nhớ của runtime trên dữ liệu thật. Kết luận đáng tin cậy ở mức cấu trúc là object graph có thêm chi phí cho object và tham chiếu; CSR có biểu diễn cạnh gọn và tuần tự hơn.

## 6. Ánh xạ định danh sang chỉ số

Trong dữ liệu nghiệp vụ, đỉnh thường có ID như chuỗi, UUID hoặc object. Thuật toán mảng cần một số nguyên liên tiếp. Ta cần một bảng ánh xạ:

- `id_to_index`: ID bên ngoài → chỉ số nội bộ.
- `index_to_id`: chỉ số nội bộ → ID bên ngoài.

Ví dụ:

```python
vertex_ids = ["server-a", "server-b", "server-c"]
id_to_index = {
    vertex_id: index
    for index, vertex_id in enumerate(vertex_ids)
}

assert id_to_index["server-b"] == 1
assert vertex_ids[1] == "server-b"
```

Tra ID bằng dictionary có thời gian `O(1)` trung bình. Sau khi đổi sang chỉ số, các vòng lặp thuật toán chỉ làm việc với số nguyên.

### 6.1. Chuyển object sang chỉ số

Nếu ứng dụng đã có object đỉnh:

```python
vertices = [a, b, c, d]
object_to_index = {
    vertex: index
    for index, vertex in enumerate(vertices)
}

adj = [[] for _ in vertices]
adj[object_to_index[a]].append(object_to_index[b])
```

Điều kiện quan trọng: object dùng làm khóa dictionary phải có `__hash__` và `__eq__` nhất quán. Nếu hash hoặc trường tham gia so sánh thay đổi sau khi object đã nằm trong dictionary/set, tra cứu có thể hỏng.

Nếu muốn phân biệt từng object theo identity, dùng identity semantics (ví dụ lớp không định nghĩa equality theo nội dung) hoặc một ID bất biến riêng. Không nên dùng tên hiển thị có thể đổi làm định danh cấu trúc.

### 6.2. Chỉ số phải ổn định đến mức nào?

Nếu đồ thị chỉ được xây một lần rồi chạy thuật toán, có thể đánh số từ `0` đến `V-1` theo thứ tự đọc dữ liệu.

Nếu đỉnh có thể bị xóa:

- Xóa phần tử giữa mảng và dồn chỉ số làm mọi chỉ số sau đó thay đổi.
- Giữ lỗ trống giúp chỉ số cũ ổn định nhưng không còn dày đặc.
- Dùng free list để tái sử dụng slot.
- Dùng handle gồm `(index, generation)` để phát hiện tham chiếu cũ sau khi slot được tái sử dụng.
- Định kỳ compact/remap khi có thể cập nhật mọi tham chiếu liên quan.

Một chỉ số mảng không tự động là ID bền vững. Nếu chỉ số được lưu bên ngoài lâu dài, cần hợp đồng rõ về tính ổn định và vòng đời của nó.

## 7. Cài đặt hai biểu diễn bằng Python

Ví dụ dưới đây lưu đồ thị vô hướng không trọng số. Để giữ code dễ đọc, mô hình object dùng object đỉnh làm phần tử của danh sách kề; mô hình indexed dùng số nguyên.

### 7.1. Object adjacency list

```python
class Vertex:
    def __init__(self, label: str):
        self.label = label
        self.neighbors: list[Vertex] = []


class ObjectGraph:
    def __init__(self):
        self.vertices: dict[str, Vertex] = {}

    def add_vertex(self, label: str) -> Vertex:
        if label not in self.vertices:
            self.vertices[label] = Vertex(label)
        return self.vertices[label]

    def add_edge(self, left: str, right: str) -> None:
        u = self.add_vertex(left)
        v = self.add_vertex(right)
        u.neighbors.append(v)
        v.neighbors.append(u)


graph = ObjectGraph()
graph.add_edge("A", "B")
graph.add_edge("B", "C")
graph.add_edge("B", "D")
```

Đoạn code giả định không thêm cạnh trùng. Nếu đồ thị cho phép đa cạnh, list kề có thể giữ nhiều lần cùng một láng giềng. Nếu cần ngăn cạnh trùng, có thể dùng set hoặc kiểm tra trước khi append.

### 7.2. Indexed adjacency list

```python
class IndexedGraph:
    def __init__(self):
        self.labels: list[str] = []
        self.index: dict[str, int] = {}
        self.adj: list[list[int]] = []

    def add_vertex(self, label: str) -> int:
        existing = self.index.get(label)
        if existing is not None:
            return existing

        vertex_id = len(self.labels)
        self.index[label] = vertex_id
        self.labels.append(label)
        self.adj.append([])
        return vertex_id

    def add_edge(self, left: str, right: str) -> None:
        u = self.add_vertex(left)
        v = self.add_vertex(right)
        self.adj[u].append(v)
        self.adj[v].append(u)


indexed = IndexedGraph()
indexed.add_edge("A", "B")
indexed.add_edge("B", "C")
indexed.add_edge("B", "D")

assert indexed.index["B"] == 1
assert indexed.adj[1] == [0, 2, 3]
```

`labels` cho phép chuyển ngược từ chỉ số sang nhãn. Các thuật toán nội bộ chỉ cần dùng `adj` và các mảng số nguyên.

## 8. BFS trên hai biểu diễn

BFS là ví dụ rõ để so sánh: thuật toán giữ tập đã thăm và hàng đợi; khác biệt chính là phần tử trong hàng đợi là object hay integer index.

### 8.1. BFS dùng object

```python
from collections import deque


def bfs_objects(graph: ObjectGraph, start_label: str) -> list[str]:
    start = graph.vertices[start_label]
    visited = {start}
    queue = deque([start])
    order = []

    while queue:
        u = queue.popleft()
        order.append(u.label)

        for v in u.neighbors:
            if v not in visited:
                visited.add(v)
                queue.append(v)

    return order


assert bfs_objects(graph, "A") == ["A", "B", "C", "D"]
```

`visited` là set object. Việc thêm/kiểm tra phần tử dựa trên hash và equality của object.

### 8.2. BFS dùng chỉ số

```python
from collections import deque


def bfs_indexed(graph: IndexedGraph, start_label: str) -> list[str]:
    start = graph.index[start_label]
    visited = bytearray(len(graph.labels))
    queue = deque([start])
    visited[start] = 1
    order = []

    while queue:
        u = queue.popleft()
        order.append(graph.labels[u])

        for v in graph.adj[u]:
            if not visited[v]:
                visited[v] = 1
                queue.append(v)

    return order


assert bfs_indexed(indexed, "A") == ["A", "B", "C", "D"]
```

Trong ví dụ Python này, `adj` vẫn là list chứa các list Python và số nguyên Python; nó chưa phải CSR đóng gói. Tuy nhiên, thuật toán đã tránh việc lưu object đỉnh trong mọi cạnh và dùng `bytearray` cho cờ visited.

### 8.3. Độ phức tạp BFS

Với adjacency list, cả hai cách đều có:

- Thời gian: `O(V+E)` cho đồ thị có hướng; với đồ thị vô hướng, mỗi cạnh xuất hiện trong hai danh sách kề nhưng vẫn là `O(V+E)`.
- Bộ nhớ phụ: `O(V)` cho visited và queue.

Big-O giống nhau. Khác biệt thời gian thực đến từ hash lookup, object dereference, layout bộ nhớ, cấp phát và runtime. Không thể kết luận chỉ bằng độ phức tạp tiệm cận.

## 9. CSR và cách duyệt mảng cạnh liên tiếp

Để có biểu diễn thực sự nén, ta chuyển adjacency list sang hai mảng `offsets` và `neighbors`.

### 9.1. Tạo CSR từ danh sách cạnh

Ví dụ sau xây CSR cho đồ thị vô hướng. Mỗi cạnh `(u,v)` được thêm vào cả hai chiều:

```python
def build_csr(
    vertex_count: int,
    edges: list[tuple[int, int]],
) -> tuple[list[int], list[int]]:
    degree = [0] * vertex_count

    for u, v in edges:
        degree[u] += 1
        degree[v] += 1

    offsets = [0] * (vertex_count + 1)
    for u in range(vertex_count):
        offsets[u + 1] = offsets[u] + degree[u]

    neighbors = [0] * offsets[-1]
    cursor = offsets[:-1].copy()

    for u, v in edges:
        neighbors[cursor[u]] = v
        cursor[u] += 1
        neighbors[cursor[v]] = u
        cursor[v] += 1

    return offsets, neighbors


edges = [(0, 1), (1, 2), (1, 3)]
offsets, neighbors = build_csr(4, edges)

assert offsets == [0, 1, 4, 5, 6]
assert neighbors[offsets[1]:offsets[2]] == [0, 2, 3]
```

Đoạn code dùng Python list để minh họa quy trình. Trong triển khai bộ nhớ chặt, có thể lưu `offsets` và `neighbors` bằng `array`, NumPy typed array hoặc vector số nguyên 32/64-bit.

### 9.2. Duyệt BFS trên CSR

```python
def bfs_csr(
    vertex_count: int,
    offsets: list[int],
    neighbors: list[int],
    start: int,
) -> list[int]:
    visited = bytearray(vertex_count)
    visited[start] = 1
    queue = deque([start])
    order = []

    while queue:
        u = queue.popleft()
        order.append(u)

        for pos in range(offsets[u], offsets[u + 1]):
            v = neighbors[pos]
            if not visited[v]:
                visited[v] = 1
                queue.append(v)

    return order


assert bfs_csr(4, offsets, neighbors, 0) == [0, 1, 2, 3]
```

Mỗi lần lấy láng giềng, vòng lặp đọc tuần tự một đoạn trong `neighbors`. Không phải lấy một list con riêng cho từng đỉnh.

### 9.3. Bất biến CSR

CSR hợp lệ phải thỏa:

1. `len(offsets) == V+1`.
2. `offsets[0] == 0`.
3. `offsets` không giảm.
4. `offsets[V] == len(neighbors)`.
5. Láng giềng của `u` là đoạn nửa mở `[offsets[u], offsets[u+1])`.
6. Với đồ thị vô hướng, mỗi cạnh `(u,v)` phải có cả cung `u -> v` và `v -> u`.

Nếu có trọng số, `edge_weights` phải cùng độ dài và đồng bộ vị trí với `neighbors`.

## 10. Cập nhật động và chi phí chuyển đổi

Object adjacency list và indexed adjacency list phù hợp hơn khi đồ thị cần thêm/xóa đỉnh hoặc cạnh thường xuyên. CSR phù hợp nhất khi đồ thị đã tương đối ổn định và chủ yếu được truy vấn/duyệt.

### 10.1. Thêm cạnh

| Biểu diễn | Thêm cạnh |
| --- | --- |
| Object + list kề | Append vào một hoặc hai list, `O(1)` khấu hao |
| Object + set kề | Thêm vào set, `O(1)` trung bình |
| Indexed adjacency list | Append chỉ số vào list kề, `O(1)` khấu hao |
| CSR | Thường phải xây lại hoặc dùng vùng cập nhật phụ |

### 10.2. Xóa cạnh

- Với set kề, xóa cạnh có thể `O(1)` trung bình nếu object/ID hash ổn định.
- Với list kề, tìm và xóa một láng giềng thường tốn `O(degree(u))`.
- Với CSR, xóa trực tiếp trong mảng liên tục sẽ làm dịch chuyển phần tử hoặc để lại tombstone; thường nên rebuild hoặc dùng cấu trúc delta.

### 10.3. Thêm và xóa đỉnh

Object graph có thể thêm object mới và đưa vào dictionary. Xóa object cần gỡ các cạnh tham chiếu đến nó, tránh để object còn được giữ bởi láng giềng.

Indexed graph có thể cấp chỉ số mới bằng `len(labels)`. Xóa đỉnh phức tạp hơn nếu muốn giữ chỉ số dày đặc:

- Dồn mảng làm thay đổi chỉ số của các đỉnh khác.
- Để lỗ trống thì cần trạng thái active/inactive.
- Tái sử dụng slot cần generation để tránh stale handle.

CSR thường được xây lại sau một batch cập nhật. Nếu cần cập nhật thường xuyên, có thể giữ CSR nền cộng với một adjacency delta nhỏ rồi định kỳ hợp nhất; đổi lại, thuật toán phải đọc cả hai vùng.

## 11. Python: mảng chỉ số chưa chắc là mảng số nguyên đóng gói

Đây là điểm quan trọng khi đo hiệu năng bằng Python.

- `list[int]` là một mảng tham chiếu đến object Python; mỗi số nguyên thường là một object riêng.
- `list[list[int]]` có thêm list object cho từng đỉnh và các tham chiếu đến số nguyên.
- `bytearray` lưu byte liên tiếp, phù hợp cho cờ visited dạng 0/1.
- `array('I')`, `array('Q')` hoặc NumPy array có thể lưu số nguyên theo độ rộng cố định và đóng gói hơn.

Vì vậy, indexed adjacency list trong Python giảm tham chiếu đến object đỉnh nhưng không tự động có bộ nhớ tương đương `uint32_t[]` trong C. Muốn đo lợi thế CSR đóng gói, phải chọn kiểu dữ liệu lưu số nguyên phù hợp.

Trong C/C++/Rust, `vector<int>` hoặc slice số nguyên thường lưu giá trị trong vùng liên tiếp. Một mảng struct cũng có thể lưu các trường đỉnh liên tiếp; tuy nhiên, nếu mỗi struct chứa con trỏ đến danh sách láng giềng riêng, phần cạnh vẫn có thể phân tán.

## 12. Bảng so sánh tổng hợp

| Tiêu chí | Object vertices | Indexed adjacency list | CSR |
| --- | --- | --- | --- |
| Định danh trong thuật toán | Tham chiếu object | Số nguyên `0..V-1` | Số nguyên `0..V-1` |
| Láng giềng | Tham chiếu object | Chỉ số trong list con | Chỉ số trong đoạn mảng |
| Thuộc tính đỉnh | Trường trên object | Mảng song song | Mảng song song |
| Tìm theo ID ngoài | Dictionary đến object | Dictionary đến index | Dictionary đến index nếu cần |
| Duyệt láng giềng | `O(degree)` | `O(degree)` | `O(degree)` |
| Bộ nhớ tiệm cận | `O(V+E)` | `O(V+E)` | `O(V+E)` |
| Hằng số bộ nhớ | Thường cao | Trung bình | Thường thấp |
| Cache locality cạnh | Thường kém hơn | Tùy layout từng list | Tốt cho đoạn cạnh liên tiếp |
| Thêm cạnh | Dễ | Dễ | Cần rebuild/delta |
| Xóa cạnh | Dễ hơn nếu dùng set | Tùy list/set | Thường rebuild/tombstone |
| Cài đặt | Tự nhiên cho domain object | Cân bằng giữa đơn giản và hiệu quả | Phức tạp hơn khi xây dựng/cập nhật |
| Phù hợp | Đồ thị động, giàu metadata | Thuật toán tổng quát, cập nhật vừa phải | Đồ thị lớn, tĩnh, duyệt nhiều |

## 13. Chọn biểu diễn theo workload

### 13.1. Chọn object khi

- Đỉnh gắn với thực thể nghiệp vụ có nhiều thuộc tính.
- Ứng dụng thêm/xóa đỉnh và cạnh thường xuyên.
- Mã cần dễ đọc và các module khác đã giữ tham chiếu đến object.
- Đồ thị không quá lớn đến mức overhead bộ nhớ trở thành vấn đề chính.
- Mỗi đỉnh có thể mang loại dữ liệu hoặc hành vi khác nhau.

Ví dụ: mô hình quan hệ giữa dịch vụ, người dùng, thiết bị hoặc các đối tượng trong trình biên tập sơ đồ.

### 13.2. Chọn indexed adjacency list khi

- Thuật toán cần mảng `visited`, `distance`, `parent`, `color` theo đỉnh.
- Đỉnh có ID ngoài nhưng có thể ánh xạ sang chỉ số nội bộ.
- Đồ thị có cập nhật vừa phải.
- Muốn tránh giữ object reference trong mỗi cạnh.
- Cần biểu diễn đơn giản trước khi tối ưu sâu hơn.

Đây thường là lựa chọn cân bằng cho bài toán thuật toán và ứng dụng cần cập nhật.

### 13.3. Chọn CSR khi

- Đồ thị lớn và tương đối tĩnh.
- Phần lớn thời gian dành cho BFS, PageRank, shortest path hoặc quét toàn bộ cạnh.
- RAM và cache locality quan trọng.
- Có thể gom cập nhật thành batch rồi rebuild.
- Muốn tuần tự hóa hoặc truyền dữ liệu đồ thị dưới dạng mảng.

CSR thường xuất hiện trong xử lý đồ thị hiệu năng cao, đồ thị thưa và pipeline phân tích dữ liệu.

### 13.4. Mô hình lai

Một hệ thống không nhất thiết phải chọn một biểu diễn cho mọi tầng:

1. Tầng API nhận object hoặc ID nghiệp vụ.
2. Bộ chuyển đổi ánh xạ ID sang chỉ số nội bộ.
3. Thuật toán chạy trên indexed adjacency list hoặc CSR.
4. Kết quả chỉ số được chuyển ngược sang ID/object ở ranh giới API.

Cách này giữ API dễ dùng và phần lõi thuật toán có layout gọn. Cần quản lý vòng đời của mapping để chỉ số không trỏ nhầm sang đỉnh khác sau khi xóa hoặc tái sử dụng slot.

## 14. Benchmark công bằng

Không nên kết luận object graph chậm hơn CSR chỉ từ một ví dụ nhỏ. Hãy đo cùng một đồ thị và cùng một chuỗi thao tác.

Nên đo:

- Thời gian xây dựng cấu trúc.
- Bộ nhớ đỉnh sau khi xây dựng.
- Thời gian BFS/DFS trên một thành phần và trên toàn đồ thị.
- Thời gian duyệt tất cả cạnh.
- Thời gian tìm đỉnh theo ID.
- Thời gian thêm/xóa cạnh nếu workload có cập nhật.
- p50/p95 nếu thao tác chạy trong dịch vụ có yêu cầu latency.

Giữ cố định:

- Cùng số đỉnh, cạnh và hướng đồ thị.
- Cùng thứ tự duyệt và điểm bắt đầu.
- Cùng quy tắc xử lý cạnh trùng.
- Cùng cách biểu diễn trọng số.
- Cùng môi trường runtime và dữ liệu đầu vào.

Với Python, hãy đo cả `list[int]` lẫn typed array nếu muốn đánh giá lợi thế của mảng đóng gói. Nếu chỉ đo BFS trên đồ thị nhỏ, chi phí tạo object hoặc khởi tạo runtime có thể lấn át thời gian duyệt.

## 15. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách tránh |
| --- | --- | --- |
| Nghĩ mảng ngoài của `list[list[int]]` làm toàn bộ cạnh liên tiếp | Mỗi list con vẫn có vùng nhớ riêng | Phân biệt indexed adjacency list với CSR |
| Nghĩ Python `list[int]` là mảng số nguyên đóng gói | Ước lượng bộ nhớ thấp hơn thực tế | Dùng typed array/NumPy hoặc đo runtime |
| Dùng object làm key nhưng thay đổi hash/equality | Dictionary/set có thể không tìm lại được object | Dùng identity ổn định hoặc ID bất biến |
| Dùng tên hiển thị làm ID | Đổi tên làm hỏng mapping | Tách ID bất biến khỏi nhãn hiển thị |
| Xóa đỉnh rồi dồn chỉ số mà không cập nhật tham chiếu | Cạnh và metadata trỏ sang đỉnh sai | Dùng remap toàn bộ hoặc slot ổn định |
| Tái sử dụng slot nhưng không có generation | Handle cũ có thể trỏ nhầm đỉnh mới | Dùng generation/version trong handle |
| Chỉ lưu một chiều cạnh cho đồ thị vô hướng | BFS/DFS có thể không đi được chiều ngược | Thêm cả hai cung hoặc định nghĩa rõ quy ước |
| CSR cập nhật từng cạnh bằng cách dịch mảng liên tục | Chi phí cập nhật cao | Batch rebuild hoặc dùng delta |
| So sánh tốc độ nhưng không so cùng dữ liệu | Kết quả benchmark không công bằng | Giữ cùng đồ thị, thao tác và runtime |
| Chọn CSR cho đồ thị thay đổi liên tục | Rebuild làm chi phí cập nhật lớn | Dùng adjacency list động hoặc mô hình lai |

## 16. Bài tập vận dụng

**Bài 1 — Biểu diễn.** Với đồ thị `A-B`, `B-C`, `B-D`, hãy viết danh sách kề dạng object và dạng chỉ số.

**Bài 2 — Mapping.** Vì sao cần cả `id_to_index` và `index_to_id` trong ứng dụng có ID nghiệp vụ nhưng thuật toán dùng số nguyên?

**Bài 3 — Độ phức tạp.** Vì sao BFS trên object adjacency list và indexed adjacency list đều có `O(V+E)`?

**Bài 4 — CSR.** Với `offsets=[0,1,4,5,6]`, các láng giềng của đỉnh 1 nằm ở đoạn nào của `neighbors`?

**Bài 5 — Bộ nhớ.** Một đồ thị vô hướng có 1 triệu đỉnh và 5 triệu cạnh. Nếu offsets và neighbors dùng số nguyên 32-bit, cần bao nhiêu byte gần đúng cho hai mảng CSR?

**Bài 6 — Locality.** Vì sao duyệt một đoạn `neighbors` liên tiếp có thể tận dụng cache tốt hơn việc theo nhiều object reference rời rạc?

**Bài 7 — Python.** Vì sao không thể lấy 4 byte làm chi phí thực tế cho mỗi phần tử trong `list[int]` của Python?

**Bài 8 — Cập nhật.** Vì sao CSR không thuận tiện khi cần xóa một cạnh bất kỳ thường xuyên?

**Bài 9 — Định danh.** Nếu xóa một đỉnh rồi tái sử dụng chỉ số của nó cho đỉnh mới, handle cũ có nguy cơ gì? Generation giải quyết vấn đề nào?

**Bài 10 — Chọn cấu trúc.** Một đồ thị rất lớn, tĩnh, chủ yếu chạy BFS/DFS và bị giới hạn RAM. Bạn chọn biểu diễn nào? Giải thích.

**Bài 11 — Chọn cấu trúc.** Một ứng dụng mô hình hóa người dùng và quan hệ theo thời gian thực, mỗi đỉnh có nhiều thuộc tính và cạnh thay đổi liên tục. Biểu diễn nào thuận tiện?

**Bài 12 — Mô hình lai.** Mô tả cách giữ API nhận object/ID nhưng chạy thuật toán trên CSR hoặc indexed adjacency list.

<details>
<summary>Gợi ý đáp án</summary>

1. Object: `A.neighbors=[B]`, `B.neighbors=[A,C,D]`, `C.neighbors=[B]`, `D.neighbors=[B]`. Chỉ số: `adj=[[1],[0,2,3],[1],[1]]` với `A=0`, `B=1`, `C=2`, `D=3`.
2. `id_to_index` chuyển ID bên ngoài sang vị trí mảng; `index_to_id` chuyển kết quả thuật toán về ID bên ngoài.
3. Mỗi đỉnh được đưa vào hàng đợi/đánh dấu hữu hạn lần và mỗi cạnh được xét số lần hằng số; khác biệt layout không đổi số bước tiệm cận.
4. Đoạn nửa mở `[offsets[1], offsets[2]) = [1,4)`, tức `neighbors[1:4]`.
5. Offsets có `1.000.001 * 4` byte, khoảng 4 MB; neighbors có `10.000.000 * 4` byte, khoảng 40 MB; tổng khoảng 44 MB.
6. Các phần tử cạnh được đọc tuần tự trong ít cache line hơn; object graph có thể phải dereference nhiều địa chỉ rời rạc.
7. Python list lưu con trỏ đến object số nguyên, cộng overhead object và list; 4 byte chỉ là kích thước một số nguyên 32-bit đóng gói.
8. CSR giữ cạnh trong vùng liên tiếp; xóa giữa mảng cần dịch chuyển phần tử hoặc tombstone, thường nên rebuild hoặc dùng delta.
9. Handle cũ có thể trỏ nhầm đỉnh mới dùng cùng slot. Generation cho biết handle thuộc phiên bản nào và phát hiện handle cũ.
10. CSR, vì lưu cạnh liên tiếp, giảm overhead và cải thiện locality; dùng typed array 32/64-bit phù hợp.
11. Object graph hoặc adjacency list động, vì dễ gắn metadata và thêm/xóa cạnh/đỉnh.
12. Ánh xạ ID/object sang dense index, chạy thuật toán trên mảng chỉ số, sau đó ánh xạ kết quả về ID/object; quản lý mapping khi cập nhật hoặc compact.

</details>

## 17. Ghi nhớ

**Đối tượng đỉnh tối ưu sự thuận tiện của mô hình dữ liệu; mảng chỉ số tối ưu cách thuật toán truy cập dữ liệu.** Object graph dễ gắn thuộc tính, biểu diễn quan hệ nghiệp vụ và cập nhật động, nhưng có thêm object header, tham chiếu, hash map và pointer chasing. Indexed adjacency list dùng số nguyên để truy cập đỉnh và các mảng metadata; nó vẫn có thể chứa nhiều list con riêng.

CSR đưa danh sách cạnh vào các mảng liên tiếp bằng `offsets` và `neighbors`, thường giảm overhead và cải thiện locality cho đồ thị lớn, tĩnh. Cả ba cách vẫn có độ phức tạp tiệm cận `O(V+E)` về bộ nhớ và BFS; khác biệt thực tế nằm ở hằng số, cấp phát, cache và cập nhật. Hãy chọn theo workload, hoặc dùng mô hình lai: nhận object/ID ở API, ánh xạ sang chỉ số để chạy thuật toán, rồi chuyển kết quả ngược lại.
