# Thêm, xóa đỉnh hoặc cạnh và giữ nhất quán các chỉ mục

> **Học phần:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Phạm vi:** Xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị. Học bất biến, thao tác và độ phức tạp về thời gian, bộ nhớ để lựa chọn cấu trúc phù hợp với từng bài toán.  
> **Chương:** Biểu diễn đồ thị

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định các chỉ mục cần cập nhật khi thêm hoặc xóa đỉnh/cạnh.
2. Phát biểu bất biến giữa tập đỉnh, bảng cạnh, adjacency list và endpoint index.
3. Cài đặt add_vertex, add_edge, remove_edge và remove_vertex.
4. Xử lý đúng đồ thị có hướng, vô hướng, khuyên và cạnh song song.
5. Chọn chính sách xóa đỉnh: từ chối khi còn cạnh hoặc xóa dây chuyền các cạnh liên thuộc.
6. Phân tích chi phí cập nhật với adjacency list và adjacency matrix.
7. Kiểm tra chỉ mục không có tham chiếu mồ côi hoặc cạnh bị mất.
8. Thiết kế cập nhật nhất quán khi đồ thị được lưu trong cơ sở dữ liệu hoặc được nhiều tiến trình cùng sửa.

## 1. Vì sao cập nhật đồ thị dễ làm dữ liệu mất nhất quán?

Một đồ thị trong ứng dụng thường không chỉ có một cấu trúc dữ liệu. Ta có thể lưu:

- Bảng đỉnh để tra cứu đối tượng theo ID.
- Bảng cạnh để tra cứu từng quan hệ theo edge ID.
- Adjacency list để lấy các láng giềng của một đỉnh nhanh.
- Chỉ mục theo cặp đầu mút để kiểm tra cạnh trùng.
- Bảng phụ để tra cứu theo loại cạnh, trọng số hoặc thuộc tính.

Các cấu trúc này là nhiều cách nhìn vào **cùng một đồ thị**. Khi thêm hoặc xóa một cạnh, mọi chỉ mục liên quan phải phản ánh cùng một thay đổi.

Ví dụ, nếu xóa cạnh edge-17 khỏi bảng cạnh nhưng quên xóa nó khỏi adjacency list, truy vấn láng giềng vẫn nhìn thấy một cạnh không còn tồn tại. Đây là **tham chiếu mồ côi (dangling/stale reference)**.

Nếu xóa một đỉnh nhưng để các cạnh của nó trong bảng cạnh, đồ thị chứa đầu mút không hợp lệ. Nếu xóa cạnh khỏi adjacency list nhưng không xóa khỏi endpoint index, lần thêm lại cạnh có thể bị báo trùng sai.

Vấn đề cốt lõi của bài này là: **mỗi thao tác cập nhật phải giữ tất cả biểu diễn đồng bộ với một tập bất biến rõ ràng**.

## 2. Những cấu trúc dữ liệu thường được duy trì

Xét một đồ thị có hướng với các đỉnh A, B, C và hai cung:

~~~text
A ----> B
B ----> C
~~~

Một implementation có thể duy trì:

| Cấu trúc | Mục đích |
| --- | --- |
| vertices | ID đỉnh → dữ liệu đỉnh |
| edges | Edge ID → dữ liệu cạnh/cung |
| out_adj | Đỉnh nguồn → các đỉnh đích và edge ID |
| in_adj | Đỉnh đích → các đỉnh nguồn và edge ID |
| endpoint_index | Cặp đầu mút → các edge ID tương ứng |

Ví dụ:

~~~text
vertices = {A, B, C}
edges = {
  e1: (A, B),
  e2: (B, C)
}

out_adj:
  A -> {B: {e1}}
  B -> {C: {e2}}
  C -> {}

in_adj:
  A -> {}
  B -> {A: {e1}}
  C -> {B: {e2}}
~~~

Với đồ thị vô hướng, adjacency list thường lưu quan hệ ở cả hai đầu:

~~~text
A ----- B

adj[A] = {B: {e1}}
adj[B] = {A: {e1}}
~~~

Nếu có cạnh song song, mỗi cặp láng giềng ánh xạ tới một tập edge ID thay vì chỉ một ID.

## 3. Các bất biến cần giữ

Trước khi viết thao tác add/remove, hãy xác định những điều luôn phải đúng.

### 3.1. Bất biến về đỉnh

1. Mỗi vertex ID xuất hiện tối đa một lần trong vertices.
2. Mỗi đỉnh có đúng một vùng adjacency tương ứng.
3. Không có adjacency entry cho một đỉnh không tồn tại.

### 3.2. Bất biến về cạnh

1. Mỗi edge ID là duy nhất trong edges.
2. Hai đầu mút của mọi cạnh đều tồn tại trong vertices.
3. Mỗi cạnh trong bảng cạnh xuất hiện trong đúng các adjacency index mà mô hình yêu cầu.
4. Không có edge ID mồ côi trong adjacency list.
5. endpoint_index chỉ chứa edge ID đang tồn tại và khớp với đầu mút của cạnh đó.

### 3.3. Bất biến theo loại đồ thị

- **Có hướng:** cung u → v nằm trong out_adj[u][v] và in_adj[v][u].
- **Vô hướng:** cạnh {u, v} nằm trong adjacency của cả u và v; hai phía phải đối xứng.
- **Đồ thị đơn:** không có hai cạnh cùng cặp đầu mút theo quy ước hướng/vô hướng.
- **Đồ thị cho phép khuyên:** cạnh u–u phải được xử lý nhất quán; không thêm/xóa hai lần cùng một entry chỉ vì hai đầu mút trùng nhau.
- **Đa đồ thị:** nhiều edge ID có thể cùng nằm trong bucket của một cặp đầu mút.

### 3.4. Bất biến về định danh

ID của đỉnh/cạnh là danh tính ổn định. Đổi label hoặc trọng số không đồng nghĩa tạo đối tượng mới. Khi xóa rồi thêm lại một đối tượng, chính sách ID cần quy định rõ có tái sử dụng ID cũ hay cấp ID mới.

## 4. Thêm đỉnh: add_vertex

Thêm đỉnh thường là thao tác đơn giản:

1. Kiểm tra ID chưa tồn tại.
2. Thêm dữ liệu đỉnh vào bảng vertices.
3. Tạo adjacency bucket rỗng cho đỉnh.
4. Nếu có chỉ mục khác theo loại/trạng thái, khởi tạo các entry tương ứng.

~~~python
def add_vertex(vertex):
    if vertex.id in vertices:
        raise ValueError("duplicate vertex id")

    vertices[vertex.id] = vertex
    out_adj[vertex.id] = {}
    in_adj[vertex.id] = {}
~~~

Với đồ thị vô hướng chỉ dùng một adj, thay hai dòng cuối bằng adj[vertex.id] = {}.

### 4.1. Vì sao không tự động ghi đè đỉnh trùng ID?

Nếu add_vertex ghi đè một đỉnh đang tồn tại, các cạnh cũ có thể vẫn tham chiếu ID đó nhưng nay lại trỏ tới đối tượng khác. Điều này làm thay đổi ngữ nghĩa cạnh mà không có thao tác cập nhật rõ ràng.

API an toàn thường từ chối ID trùng. Nếu cần cập nhật label/attributes, cung cấp thao tác update_vertex riêng và chỉ sửa thuộc tính được phép thay đổi.

### 4.2. Thêm đỉnh vào adjacency matrix

Với ma trận kề, thêm đỉnh thường cần thêm một hàng và một cột. Nếu dùng mảng hai chiều thông thường, việc cấp phát/copy có thể tốn O(V²). Nếu dùng ma trận động hoặc cấu trúc lưu thưa, chi phí khác nhau.

## 5. Thêm cạnh/cung: add_edge

Một thao tác thêm cạnh cần xác thực trước khi thay đổi dữ liệu:

1. Edge ID chưa được dùng.
2. Source và target đều tồn tại.
3. Khuyên có được phép không?
4. Cạnh song song có được phép không?
5. Nếu đồ thị đơn, endpoint key chưa tồn tại.
6. Trọng số và thuộc tính có hợp lệ theo hợp đồng không?

Sau khi xác thực:

- Thêm edge vào bảng edges.
- Thêm edge ID vào adjacency index.
- Thêm edge ID vào endpoint index.

Các bước này tạo thành **một thao tác logic**. Không để truy vấn khác nhìn thấy trạng thái chỉ mới cập nhật một nửa.

### 5.1. Endpoint key cho đồ thị có hướng và vô hướng

Với cung có hướng:

~~~text
key(u -> v) = (u, v)
~~~

Đổi thứ tự đầu mút tạo quan hệ khác:

~~~text
(u, v) != (v, u)
~~~

Với cạnh vô hướng:

~~~text
key({u, v}) = frozenset({u, v})
~~~

frozenset biểu diễn cặp không có thứ tự mà không cần so sánh/sắp xếp ID. Với khuyên, frozenset({u, u}) tương đương frozenset({u}); vì thế khuyên được nhận diện nhất quán.

### 5.2. Thêm cạnh vô hướng

Với cạnh e = {u, v}:

~~~text
edges[eid] = (u, v)
adj[u][v].add(eid)
adj[v][u].add(eid)
endpoint_index[key({u,v})].add(eid)
~~~

Nếu u == v, chỉ cập nhật adj[u][u] một lần. Không được thêm cùng edge ID hai lần vào bucket của chính nó.

### 5.3. Thêm cung có hướng

Với cung e = (u, v):

~~~text
edges[eid] = (u, v)
out_adj[u][v].add(eid)
in_adj[v][u].add(eid)
endpoint_index[(u,v)].add(eid)
~~~

Không thêm cung vào out_adj[v][u] trừ khi ứng dụng thực sự có cung ngược riêng.

## 6. Xóa cạnh/cung: remove_edge

Xóa cạnh theo edge ID là cách rõ ràng nhất, đặc biệt khi đồ thị cho phép cạnh song song.

Quy trình:

1. Tìm edge trong bảng edges; nếu không tồn tại, trả False hoặc báo lỗi theo hợp đồng.
2. Đọc source, target và endpoint key từ chính bản ghi cạnh.
3. Xóa edge ID khỏi bảng edges.
4. Xóa edge ID khỏi các adjacency bucket tương ứng.
5. Nếu bucket rỗng, xóa luôn entry láng giềng.
6. Xóa edge ID khỏi endpoint index; nếu bucket rỗng, xóa endpoint key.

~~~text
remove_edge(eid):
    edge = edges[eid]
    lấy u, v từ edge
    xóa eid khỏi edges
    xóa eid khỏi adjacency của u và v
    xóa eid khỏi endpoint_index
~~~

### 6.1. Vì sao phải lấy đầu mút từ edge table?

Không nên yêu cầu caller truyền lại u và v để xóa. Caller có thể truyền nhầm đầu mút, khiến edge ID bị xóa khỏi bảng cạnh nhưng vẫn còn trong adjacency bucket khác. Bảng cạnh là nguồn dữ liệu chuẩn cho đầu mút của edge ID.

### 6.2. Xóa một cạnh trong đa đồ thị

Giả sử có:

~~~text
e1: A ----- B
e2: A ===== B
~~~

Xóa e1 chỉ bỏ ID e1 khỏi bucket A–B. Bucket vẫn phải tồn tại vì e2 còn hiệu lực.

Chỉ khi bucket không còn edge ID nào mới xóa entry láng giềng và endpoint key.

### 6.3. Xóa khuyên

Với khuyên e = (u, u) hoặc {u, u}, source và target trùng nhau. Code xóa phải tránh xử lý cùng adjacency bucket hai lần theo cách gây lỗi.

~~~python
if u == v:
    remove_from_bucket(u, u, edge_id)
else:
    remove_from_bucket(u, v, edge_id)
    remove_from_bucket(v, u, edge_id)
~~~

Trong đồ thị có hướng, khuyên vẫn xuất hiện trong out_adj[u][u] và in_adj[u][u], vì đây là hai chỉ mục khác nhau.

## 7. Xóa đỉnh: remove_vertex

Xóa một đỉnh phức tạp hơn vì đỉnh có thể là đầu mút của nhiều cạnh/cung.

Giả sử:

~~~text
A ----- B -----> C
        |
        v
        D
~~~

Nếu xóa B, phải xử lý các cạnh A–B, B→C và B→D. Nếu chỉ xóa B khỏi vertices, các cạnh sẽ trỏ tới đỉnh không còn tồn tại.

Có hai chính sách API phổ biến:

### 7.1. Chính sách RESTRICT: từ chối nếu còn cạnh liên thuộc

remove_vertex(v) chỉ thành công khi v không còn cạnh/cung đi vào hoặc đi ra.

Ưu điểm:

- Không vô tình xóa dữ liệu quan hệ.
- Caller phải chủ động xử lý cạnh trước.
- Phù hợp khi cạnh có ý nghĩa nghiệp vụ độc lập.

Nhược điểm:

- Caller cần truy vấn và xóa cạnh liên thuộc trước.
- Có thể phải thực hiện nhiều request/transaction.

### 7.2. Chính sách CASCADE: xóa tất cả cạnh liên thuộc

Khi xóa v, hệ thống tự xóa mọi cạnh có v là source hoặc target, sau đó mới xóa vertex.

Ưu điểm:

- Không để lại cạnh tham chiếu tới đỉnh đã xóa.
- API gọn cho mô hình mà cạnh chỉ tồn tại khi hai đầu mút tồn tại.

Nhược điểm:

- Một thao tác xóa đỉnh có thể xóa rất nhiều cạnh.
- Cần ghi nhận hoặc xác nhận tác động dây chuyền nếu dữ liệu quan hệ có giá trị độc lập.

Không có chính sách đúng cho mọi ứng dụng. Hợp đồng cần nêu rõ.

### 7.3. Xác định tập cạnh liên thuộc

Với đồ thị vô hướng, lấy tất cả edge ID trong adjacency của v.

Với đồ thị có hướng, lấy hợp của:

- Các edge ID trong out_adj[v] (cạnh đi ra).
- Các edge ID trong in_adj[v] (cạnh đi vào).

Dùng **set** để hợp nhất vì khuyên tại v xuất hiện trong cả out và in index nhưng chỉ là một cạnh.

### 7.4. Thứ tự xóa

Với CASCADE:

1. Xác thực vertex tồn tại.
2. Thu thập snapshot các edge ID liên thuộc.
3. Gọi remove_edge cho từng ID.
4. Xóa adjacency bucket của v.
5. Xóa vertex khỏi bảng vertices.

Không xóa vertex trước rồi mới tìm cạnh, vì lúc đó các chỉ mục có thể không còn đủ thông tin để tìm và dọn cạnh.

## 8. Cài đặt nhất quán bằng adjacency index và edge table

Phần này xây dựng một đồ thị dùng:

- Bảng đỉnh và bảng cạnh.
- Với đồ thị có hướng: out adjacency và in adjacency.
- Với đồ thị vô hướng: adjacency đối xứng.
- Endpoint index để tìm các cạnh theo cặp đầu mút.

Mỗi bucket adjacency ánh xạ một láng giềng tới **tập edge ID**. Vì vậy, cùng một cặp đỉnh có thể có nhiều cạnh khi allow_parallel được bật.

### 8.1. Kiểu dữ liệu cạnh

~~~python
from dataclasses import dataclass, field


@dataclass
class Edge:
    id: str
    source: str
    target: str
    weight: float | None = None
    attributes: dict = field(default_factory=dict)
~~~

Edge ID xác định cạnh; source/target xác định hai đầu mút; weight và attributes là dữ liệu có thể thay đổi theo nghiệp vụ.

### 8.2. Graph hỗ trợ add/remove

~~~python
class Graph:
    def __init__(
        self,
        directed=False,
        allow_parallel=False,
        allow_self_loops=False,
    ):
        self.directed = directed
        self.allow_parallel = allow_parallel
        self.allow_self_loops = allow_self_loops

        self.vertices = {}
        self.edges = {}
        self.endpoint_index = {}

        self.adj = {}
        self.out_adj = {}
        self.in_adj = {}

    def _endpoint_key(self, u, v):
        if self.directed:
            return (u, v)
        return frozenset((u, v))

    @staticmethod
    def _add_to_bucket(index, owner, neighbor, edge_id):
        index[owner].setdefault(neighbor, set()).add(edge_id)

    @staticmethod
    def _remove_from_bucket(index, owner, neighbor, edge_id):
        bucket = index[owner].get(neighbor)
        if bucket is None:
            raise RuntimeError("missing adjacency bucket")

        bucket.remove(edge_id)
        if not bucket:
            del index[owner][neighbor]

    def add_vertex(self, vertex_id, **attributes):
        if vertex_id in self.vertices:
            raise ValueError("duplicate vertex id")

        self.vertices[vertex_id] = dict(attributes)

        if self.directed:
            self.out_adj[vertex_id] = {}
            self.in_adj[vertex_id] = {}
        else:
            self.adj[vertex_id] = {}

    def add_edge(
        self,
        edge_id,
        source,
        target,
        weight=None,
        **attributes,
    ):
        # Xác thực mọi điều kiện trước khi ghi vào bất kỳ chỉ mục nào.
        if edge_id in self.edges:
            raise ValueError("duplicate edge id")
        if source not in self.vertices:
            raise KeyError("unknown source vertex")
        if target not in self.vertices:
            raise KeyError("unknown target vertex")
        if source == target and not self.allow_self_loops:
            raise ValueError("self-loops are not allowed")

        key = self._endpoint_key(source, target)
        existing = self.endpoint_index.get(key)
        if existing and not self.allow_parallel:
            raise ValueError("parallel edges are not allowed")

        edge = Edge(
            id=edge_id,
            source=source,
            target=target,
            weight=weight,
            attributes=dict(attributes),
        )

        # Sau khi xác thực, cập nhật các biểu diễn như một thao tác logic.
        self.edges[edge_id] = edge

        if self.directed:
            self._add_to_bucket(
                self.out_adj, source, target, edge_id
            )
            self._add_to_bucket(
                self.in_adj, target, source, edge_id
            )
        else:
            self._add_to_bucket(
                self.adj, source, target, edge_id
            )
            if source != target:
                self._add_to_bucket(
                    self.adj, target, source, edge_id
                )

        self.endpoint_index.setdefault(key, set()).add(edge_id)
        return edge

    def remove_edge(self, edge_id):
        edge = self.edges.get(edge_id)
        if edge is None:
            return False

        source = edge.source
        target = edge.target
        key = self._endpoint_key(source, target)

        if self.directed:
            self._remove_from_bucket(
                self.out_adj, source, target, edge_id
            )
            self._remove_from_bucket(
                self.in_adj, target, source, edge_id
            )
        else:
            self._remove_from_bucket(
                self.adj, source, target, edge_id
            )
            if source != target:
                self._remove_from_bucket(
                    self.adj, target, source, edge_id
                )

        endpoint_bucket = self.endpoint_index[key]
        endpoint_bucket.remove(edge_id)
        if not endpoint_bucket:
            del self.endpoint_index[key]

        del self.edges[edge_id]
        return True

    def incident_edge_ids(self, vertex_id):
        if vertex_id not in self.vertices:
            raise KeyError("unknown vertex id")

        if self.directed:
            edge_ids = set()
            for bucket in self.out_adj[vertex_id].values():
                edge_ids.update(bucket)
            for bucket in self.in_adj[vertex_id].values():
                edge_ids.update(bucket)
            return edge_ids

        edge_ids = set()
        for bucket in self.adj[vertex_id].values():
            edge_ids.update(bucket)
        return edge_ids

    def remove_vertex(self, vertex_id, policy="cascade"):
        if policy not in ("cascade", "restrict"):
            raise ValueError("policy must be cascade or restrict")

        if vertex_id not in self.vertices:
            return False

        incident = self.incident_edge_ids(vertex_id)
        if policy == "restrict" and incident:
            raise ValueError("vertex still has incident edges")

        # Dùng snapshot vì remove_edge sẽ thay đổi adjacency đang duyệt.
        for edge_id in list(incident):
            self.remove_edge(edge_id)

        if self.directed:
            del self.out_adj[vertex_id]
            del self.in_adj[vertex_id]
        else:
            del self.adj[vertex_id]

        del self.vertices[vertex_id]
        return True

    def neighbors(self, vertex_id):
        if vertex_id not in self.vertices:
            raise KeyError("unknown vertex id")

        if self.directed:
            # Với đồ thị có hướng, neighbors trả về successors.
            return set(self.out_adj[vertex_id])
        return set(self.adj[vertex_id])

    def successors(self, vertex_id):
        if not self.directed:
            raise TypeError("successors is for directed graphs")
        if vertex_id not in self.vertices:
            raise KeyError("unknown vertex id")
        return set(self.out_adj[vertex_id])

    def predecessors(self, vertex_id):
        if not self.directed:
            raise TypeError("predecessors is for directed graphs")
        if vertex_id not in self.vertices:
            raise KeyError("unknown vertex id")
        return set(self.in_adj[vertex_id])

    def edges_between(self, source, target):
        if source not in self.vertices or target not in self.vertices:
            raise KeyError("unknown endpoint")
        return set(
            self.endpoint_index.get(
                self._endpoint_key(source, target), set()
            )
        )
~~~

### 8.3. Vì sao xóa đỉnh phải dùng snapshot?

remove_vertex lấy tập edge ID liên thuộc trước. Sau đó mỗi lần remove_edge lại xóa phần tử khỏi adjacency bucket. Nếu duyệt trực tiếp bucket đang bị sửa, ta có thể bỏ sót cạnh hoặc gặp lỗi iterator.

Snapshot bằng set còn giúp một khuyên trong đồ thị có hướng chỉ bị xử lý một lần dù nó xuất hiện trong cả out_adj và in_adj.

### 8.4. Vì sao endpoint index dùng frozenset cho cạnh vô hướng?

Với ID đỉnh là chuỗi, số nguyên hoặc UUID, không phải lúc nào cũng có một phép so sánh tự nhiên để sắp xếp hai ID. frozenset cho phép biểu diễn cặp không có thứ tự:

~~~python
assert frozenset(("A", "B")) == frozenset(("B", "A"))
~~~

Với đồ thị có hướng, endpoint key là tuple nên A → B và B → A vẫn khác nhau.

## 9. Kiểm tra toàn bộ bất biến sau cập nhật

Một validator nên dựng lại các chỉ mục kỳ vọng từ bảng cạnh rồi so sánh với chỉ mục đang lưu. Như vậy có thể phát hiện cả:

- Cạnh thiếu trong adjacency.
- Edge ID mồ côi trong adjacency.
- Endpoint index trỏ tới cạnh đã xóa.
- Cạnh có đầu mút không còn tồn tại.
- Adjacency vô hướng không đối xứng.

~~~python
def validate_graph(graph):
    vertex_ids = set(graph.vertices)

    if graph.directed:
        assert set(graph.out_adj) == vertex_ids
        assert set(graph.in_adj) == vertex_ids
        expected_out = {v: {} for v in vertex_ids}
        expected_in = {v: {} for v in vertex_ids}
    else:
        assert set(graph.adj) == vertex_ids
        expected_adj = {v: {} for v in vertex_ids}

    expected_endpoints = {}

    for edge_id, edge in graph.edges.items():
        assert edge_id == edge.id
        assert edge.source in vertex_ids
        assert edge.target in vertex_ids
        assert edge.source != edge.target or graph.allow_self_loops

        key = graph._endpoint_key(edge.source, edge.target)
        expected_endpoints.setdefault(key, set()).add(edge_id)

        if graph.directed:
            expected_out[edge.source].setdefault(
                edge.target, set()
            ).add(edge_id)
            expected_in[edge.target].setdefault(
                edge.source, set()
            ).add(edge_id)
        else:
            expected_adj[edge.source].setdefault(
                edge.target, set()
            ).add(edge_id)
            if edge.source != edge.target:
                expected_adj[edge.target].setdefault(
                    edge.source, set()
                ).add(edge_id)

    assert graph.endpoint_index == expected_endpoints

    if graph.directed:
        assert graph.out_adj == expected_out
        assert graph.in_adj == expected_in
    else:
        assert graph.adj == expected_adj

    if not graph.allow_parallel:
        assert all(
            len(edge_ids) <= 1
            for edge_ids in graph.endpoint_index.values()
        )

    return True
~~~

Validator chạy O(V + E) theo số đỉnh, cạnh và bucket được duyệt, cộng chi phí hash key. Không nên gọi sau mọi thao tác trong production nếu chi phí này không phù hợp; nó rất hữu ích trong test, debug và kiểm tra dữ liệu nhập.

## 10. Kiểm thử thêm và xóa trên các loại đồ thị

Các test nên kiểm tra không chỉ kết quả trả về mà cả mọi chỉ mục sau mỗi thao tác.

### 10.1. Đồ thị vô hướng đơn

~~~python
g = Graph(directed=False)
g.add_vertex("A", label="Alpha")
g.add_vertex("B", label="Beta")
g.add_vertex("C", label="Gamma")

g.add_edge("e1", "A", "B", weight=5)
g.add_edge("e2", "B", "C", weight=7)

assert g.neighbors("A") == {"B"}
assert g.neighbors("B") == {"A", "C"}
assert g.edges_between("A", "B") == {"e1"}
assert g.edges_between("B", "A") == {"e1"}
assert validate_graph(g)

assert g.remove_edge("e1")
assert not g.remove_edge("e1")
assert g.neighbors("A") == set()
assert g.edges_between("A", "B") == set()
assert validate_graph(g)
~~~

Với cạnh vô hướng, truy vấn endpoint theo A–B và B–A phải trả cùng tập edge ID.

### 10.2. Đồ thị có hướng

~~~python
g = Graph(directed=True)
for vertex_id in ("A", "B", "C"):
    g.add_vertex(vertex_id)

g.add_edge("ab", "A", "B")
g.add_edge("ba", "B", "A")
g.add_edge("bc", "B", "C")

assert g.successors("A") == {"B"}
assert g.predecessors("A") == {"B"}
assert g.edges_between("A", "B") == {"ab"}
assert g.edges_between("B", "A") == {"ba"}
assert validate_graph(g)

g.remove_edge("ab")
assert g.edges_between("A", "B") == set()
assert g.edges_between("B", "A") == {"ba"}
assert validate_graph(g)
~~~

Hai cung ngược chiều là hai edge ID riêng. Xóa một cung không được xóa cung còn lại.

### 10.3. Cạnh song song

~~~python
g = Graph(allow_parallel=True)
g.add_vertex("A")
g.add_vertex("B")

g.add_edge("road-1", "A", "B", weight=10)
g.add_edge("road-2", "A", "B", weight=12)

assert g.edges_between("A", "B") == {"road-1", "road-2"}
assert validate_graph(g)

g.remove_edge("road-1")
assert g.edges_between("A", "B") == {"road-2"}
assert g.neighbors("A") == {"B"}
assert validate_graph(g)
~~~

Bucket láng giềng chỉ biến mất khi cạnh cuối cùng giữa A và B được xóa.

### 10.4. Khuyên

~~~python
g = Graph(allow_self_loops=True)
g.add_vertex("A")
g.add_edge("loop", "A", "A")

assert g.neighbors("A") == {"A"}
assert g.incident_edge_ids("A") == {"loop"}
assert validate_graph(g)

g.remove_edge("loop")
assert g.neighbors("A") == set()
assert validate_graph(g)
~~~

Trong đồ thị vô hướng, adjacency của A chỉ lưu edge ID của khuyên một lần để tránh xóa hai lần. Nếu tính degree, phải áp dụng quy ước khuyên đóng góp hai.

### 10.5. Xóa đỉnh theo hai chính sách

~~~python
g = Graph(directed=True)
for vertex_id in ("A", "B", "C"):
    g.add_vertex(vertex_id)
g.add_edge("ab", "A", "B")
g.add_edge("bc", "B", "C")

try:
    g.remove_vertex("B", policy="restrict")
except ValueError:
    pass

assert "B" in g.vertices
assert validate_graph(g)

assert g.remove_vertex("B", policy="cascade")
assert "B" not in g.vertices
assert "ab" not in g.edges
assert "bc" not in g.edges
assert g.neighbors("A") == set()
assert g.predecessors("C") == set()
assert validate_graph(g)
~~~

RESTRICT thất bại mà không thay đổi graph. CASCADE xóa mọi cạnh liên thuộc rồi mới xóa đỉnh.

## 11. Adjacency list và adjacency matrix khi cập nhật

Hai cách biểu diễn có chi phí cập nhật khác nhau.

### 11.1. Adjacency list

Mỗi đỉnh lưu các láng giềng và cạnh liên thuộc:

~~~text
adj[u] = {v1: {e1, e2}, v2: {e3}}
~~~

Ưu điểm:

- Bộ nhớ O(V + E).
- Duyệt láng giềng của u tốn O(deg(u)) (hoặc O(out-degree) với graph có hướng).
- Thêm cạnh thường O(1) trung bình nếu dùng hash map/set.
- Xóa cạnh O(1) trung bình nếu đã biết edge ID và bucket là set.
- Xóa đỉnh có thể duyệt đúng các cạnh liên thuộc thay vì quét mọi cặp đỉnh.

Nhược điểm:

- Kiểm tra có cạnh giữa u và v cần tra cứu map hoặc endpoint index.
- Nếu dùng list thuần và phải tìm/xóa một phần tử, có thể tốn O(deg(u)).
- Cần đồng bộ nhiều bucket trong đồ thị vô hướng hoặc có hướng.

### 11.2. Adjacency matrix

Ma trận kề dùng ô A[u][v] để biểu diễn có cạnh/cung hay không, hoặc lưu trọng số:

~~~text
      A  B  C
A     0  1  0
B     1  0  1
C     0  1  0
~~~

Ưu điểm:

- Kiểm tra có cạnh giữa hai đỉnh O(1).
- Thêm/xóa cạnh đơn giản O(1) nếu chỉ đổi ô và ma trận đã cấp phát.
- Phù hợp đồ thị dày, số đỉnh cố định.

Nhược điểm:

- Bộ nhớ O(V²), kể cả khi đồ thị rất thưa.
- Thêm đỉnh cần mở rộng cả hàng và cột.
- Xóa đỉnh thường cần xóa hàng/cột và cập nhật mapping ID → index, có thể O(V²).
- Một ô boolean/weight không biểu diễn được nhiều cạnh song song; cần lưu danh sách cạnh hoặc map trong mỗi ô.

### 11.3. So sánh chi phí cập nhật

Gọi V là số đỉnh, E là số cạnh và d(v) là số cạnh liên thuộc với v:

| Thao tác | Adjacency list + edge ID | Adjacency matrix |
| --- | --- | --- |
| Thêm đỉnh | O(1) trung bình để tạo bucket | O(V²) nếu cấp phát ma trận mới |
| Thêm cạnh | O(1) trung bình | O(1) nếu hai index đã có |
| Kiểm tra cạnh u–v | O(1) trung bình nếu có endpoint index; nếu không, phụ thuộc bậc | O(1) |
| Xóa cạnh theo edge ID | O(1) trung bình với bucket set và các index | O(1) nếu không có cạnh song song và biết hai index |
| Xóa đỉnh | O(d(v)) trung bình khi có index cạnh liên thuộc | O(V²) khi compact hàng/cột |
| Bộ nhớ | O(V + E) | O(V²) |

Các cận O(1) của hash map/set là trung bình/khấu hao theo mô hình băm thông thường. Nếu dùng list để lưu adjacency, chi phí xóa một edge ID cần tìm phần tử trong list.

### 11.4. Xóa đỉnh trong ma trận và vấn đề index

Nếu ID đỉnh được ánh xạ sang index:

~~~text
vertex_to_index = {A: 0, B: 1, C: 2}
~~~

Xóa B và dồn ma trận có thể tạo:

~~~text
vertex_to_index = {A: 0, C: 1}
~~~

Mọi tham chiếu dùng index 2 cũ phải được cập nhật. Không được giữ edge hoặc cache chứa index cũ mà không có versioning/mapping mới.

Một số hệ thống dùng tombstone để đánh dấu slot đã xóa, tránh dồn ma trận ngay lập tức. Đổi lại, truy vấn và cấp phát slot phải xử lý ô trống, còn ma trận có thể phình theo số đỉnh từng tồn tại.

## 12. Tính nguyên tử và cập nhật đồng thời

Trong một chương trình đơn luồng, ta có thể thực hiện các bước cập nhật liên tiếp. Nhưng trong hệ thống có nhiều request hoặc dữ liệu lưu bền vững, một thao tác add/remove cần có tính nguyên tử.

### 12.1. Validate trước, mutate sau

Trước khi ghi:

- Kiểm tra ID trùng.
- Kiểm tra endpoint tồn tại.
- Kiểm tra loop/parallel policy.
- Kiểm tra kiểu và miền giá trị thuộc tính.

Chỉ sau khi mọi điều kiện hợp lệ mới cập nhật các index. Điều này giảm khả năng để lại trạng thái nửa chừng do lỗi đầu vào.

Lớp Graph minh họa ở trên giả định một luồng ghi tại một thời điểm. Việc validate trước không tự tạo transaction hay bảo vệ khỏi hai thread cùng sửa graph; nếu có ghi đồng thời, cần khóa hoặc cơ chế đồng bộ bao trùm toàn bộ thao tác add/remove.

### 12.2. Transaction khi lưu trong cơ sở dữ liệu

Nếu vertices, edges và adjacency index nằm trong các bảng khác nhau, thao tác add_edge nên chạy trong một transaction:

~~~text
BEGIN
  validate source/target
  INSERT edge
  INSERT/update adjacency index
  INSERT/update endpoint index
COMMIT
~~~

Nếu một bước lỗi, ROLLBACK để mọi bảng quay về trạng thái trước thao tác.

Với remove_vertex CASCADE, xóa tất cả cạnh liên thuộc và đỉnh trong cùng transaction. Nếu hệ thống dùng foreign key, có thể dùng ON DELETE CASCADE khi semantics phù hợp; vẫn cần cập nhật các index/cache ngoài cơ sở dữ liệu.

### 12.3. Lock hoặc kiểm soát cạnh tranh

Hai request cùng lúc có thể cùng kiểm tra “chưa có cạnh” rồi cùng thêm một cạnh vào đồ thị đơn. Kiểm tra ở tầng ứng dụng không đủ để ngăn race condition.

Các lựa chọn:

- Unique constraint trên endpoint key đã chuẩn hóa.
- Transaction với isolation phù hợp.
- Lock theo graph hoặc theo cặp endpoint.
- Compare-and-swap/version check khi cập nhật snapshot.

Nếu dùng lock trong bộ nhớ, lock phải bao phủ cả bước kiểm tra lẫn mọi cập nhật edge table, adjacency và endpoint index. Chỉ khóa riêng từng dictionary có thể vẫn cho phép trạng thái trung gian bị một truy vấn khác quan sát.

Với đa đồ thị, unique constraint trên endpoint key không phù hợp nếu cạnh song song được phép; thay vào đó, edge ID vẫn phải duy nhất và endpoint index lưu nhiều ID.

### 12.4. Event, cache và chỉ mục phụ

Nếu một thao tác cập nhật phát sự kiện ra hệ thống khác, chỉ phát event sau khi transaction chính commit. Nếu phát trước rồi transaction rollback, consumer sẽ nhận một thay đổi không tồn tại.

Cache adjacency hoặc kết quả truy vấn phải được invalidation/update cùng version của graph. Một cache cũ có thể hiển thị cạnh đã xóa dù bảng chính đã đúng.

## 13. Thao tác cập nhật thuộc tính

Đổi label, weight hoặc metadata không phải lúc nào cũng cần xóa rồi thêm lại đối tượng.

### 13.1. Cập nhật thuộc tính đỉnh

Nếu chỉ đổi label:

~~~python
g.vertices["A"]["label"] = "Tên mới"
~~~

ID A giữ nguyên, nên mọi cạnh tham chiếu A vẫn hợp lệ.

### 13.2. Cập nhật trọng số cạnh

~~~python
g.edges["e1"].weight = 8
~~~

Nếu endpoint index chỉ phụ thuộc source/target, không cần sửa adjacency hoặc endpoint index. Nếu có thêm index theo trọng số, index đó phải được cập nhật đồng bộ.

### 13.3. Đổi đầu mút là thay đổi quan hệ

Nếu cạnh e1 chuyển từ A–B sang A–C, không được chỉ sửa source/target trong edge table. Cần:

1. Xóa edge ID khỏi adjacency bucket cũ.
2. Xóa khỏi endpoint index cũ.
3. Kiểm tra cặp đầu mút mới hợp lệ và không vi phạm parallel policy.
4. Cập nhật source/target trong edge record.
5. Thêm vào adjacency bucket và endpoint index mới.

Có thể cài đặt bằng transaction hoặc một phương thức rewire_edge chuyên biệt. Không sửa trực tiếp hai trường đầu mút từ bên ngoài Graph.

## 14. Những lỗi thường gặp khi thêm/xóa

1. **Chỉ xóa khỏi edge table:** adjacency vẫn chứa edge ID mồ côi.
2. **Chỉ xóa khỏi adjacency:** endpoint index vẫn báo cạnh tồn tại.
3. **Xóa đỉnh trước khi thu thập cạnh liên thuộc:** mất đường để tìm các cạnh cần dọn.
4. **Duyệt bucket trong lúc xóa khỏi chính bucket:** có thể bỏ sót phần tử hoặc gây lỗi iterator.
5. **Xóa cả bucket khi còn cạnh song song:** làm mất các cạnh vẫn tồn tại.
6. **Xử lý khuyên như hai cạnh khác nhau:** có thể xóa cùng edge ID hai lần.
7. **Đồng nhất cung ngược chiều:** xóa u → v có thể vô tình xóa v → u.
8. **Không xác thực endpoint trước khi mutate:** tạo cạnh treo.
9. **Ghi đè vertex ID trùng:** thay danh tính đối tượng mà cạnh vẫn tham chiếu.
10. **Quên xóa in_adj khi xóa cung:** predecessor query trả cạnh đã xóa.
11. **Không cập nhật index phụ khi rewire:** bảng cạnh và chỉ mục endpoint không còn khớp.
12. **Cho rằng O(1) hash là worst-case tuyệt đối:** chi phí hash map/set thường là trung bình/khấu hao.
13. **Không xác định RESTRICT hay CASCADE:** caller và graph có thể hiểu khác nhau về xóa đỉnh.
14. **Cập nhật nhiều bảng không có transaction:** lỗi giữa chừng để lại trạng thái nửa cập nhật.
15. **Phát event trước commit:** consumer có thể nhận thay đổi đã rollback.

## 15. Tự kiểm tra

**Câu 1.** Vì sao đồ thị thường cần cả edge table và adjacency index?

**Câu 2.** Nêu ít nhất bốn bất biến cần giữ khi cập nhật đồ thị.

**Câu 3.** Khi thêm cạnh u → v, những chỉ mục nào phải được cập nhật?

**Câu 4.** Vì sao endpoint key của cạnh vô hướng phải không phụ thuộc thứ tự đầu mút?

**Câu 5.** Vì sao xóa cạnh trong đa đồ thị phải theo edge ID?

**Câu 6.** Khi xóa một khuyên trong đồ thị có hướng, cần xóa khỏi những index nào?

**Câu 7.** Phân biệt chính sách RESTRICT và CASCADE khi xóa đỉnh.

**Câu 8.** Vì sao remove_vertex phải chụp snapshot edge ID liên thuộc trước khi xóa?

**Câu 9.** Khi nào bucket láng giềng được xóa khỏi adjacency list?

**Câu 10.** Adjacency list và adjacency matrix khác nhau thế nào về bộ nhớ và xóa đỉnh?

**Câu 11.** Vì sao validator nên dựng lại chỉ mục kỳ vọng từ edge table?

**Câu 12.** Vì sao kiểm tra duplicate ở tầng ứng dụng chưa đủ trong hệ thống đồng thời?

**Câu 13.** Đổi trọng số cạnh có cần sửa endpoint index không?

**Câu 14.** Đổi đầu mút cạnh cần cập nhật những cấu trúc nào?

**Câu 15.** Vì sao event chỉ nên phát sau khi transaction commit?

**Câu 16.** Nếu dùng adjacency list là list thuần thay vì set, chi phí xóa một edge ID có thể là bao nhiêu?

<details>
<summary>Gợi ý đáp án</summary>

1. Edge table lưu danh tính/thuộc tính của từng cạnh; adjacency index hỗ trợ truy vấn láng giềng hiệu quả.
2. Vertex ID duy nhất; mọi endpoint tồn tại; mỗi edge xuất hiện đúng trong adjacency; endpoint index khớp edge table; adjacency vô hướng đối xứng.
3. Edge table, out_adj[u][v], in_adj[v][u] và endpoint_index[(u,v)].
4. Vì {u,v} và {v,u} là cùng một cạnh vô hướng.
5. Vì nhiều cạnh có thể cùng đầu mút; xóa theo cặp sẽ không xác định được cạnh cụ thể.
6. out_adj[u][u], in_adj[u][u], endpoint index và edge table; mỗi index được cập nhật đúng một lần.
7. RESTRICT từ chối nếu còn cạnh; CASCADE tự xóa cạnh liên thuộc rồi xóa đỉnh.
8. remove_edge thay đổi bucket đang duyệt; snapshot tránh lỗi iterator và bảo đảm không bỏ sót ID.
9. Khi bucket không còn edge ID nào.
10. Adjacency list dùng O(V+E) và xóa đỉnh theo cạnh liên thuộc; matrix dùng O(V²), xóa đỉnh thường phải xóa hàng/cột O(V²).
11. Để phát hiện cả entry thiếu lẫn entry mồ côi, không chỉ kiểm tra những gì index hiện đang chứa.
12. Hai request có thể cùng qua bước kiểm tra trước khi một request ghi; cần unique constraint, transaction hoặc lock.
13. Không, nếu endpoint index chỉ phụ thuộc hai đầu mút; các index theo weight (nếu có) phải cập nhật.
14. Adjacency cũ, endpoint index cũ, edge record, adjacency mới và endpoint index mới; cần thực hiện nhất quán.
15. Nếu transaction rollback sau khi event phát, consumer sẽ thấy một thay đổi chưa từng commit.
16. O(deg(u)) để tìm edge ID trong list, rồi dịch/xóa phần tử tùy cách cài đặt.

</details>

## Ghi nhớ

Thêm/xóa đỉnh hoặc cạnh là cập nhật trên **nhiều biểu diễn của cùng một đồ thị**. Edge table lưu cạnh chuẩn; adjacency index phục vụ truy vấn láng giềng; endpoint index phục vụ tra cứu theo cặp đầu mút. Mỗi thao tác phải giữ các chỉ mục đồng bộ, không để cạnh mồ côi hoặc tham chiếu tới đỉnh đã xóa.

Khi thêm cạnh, xác thực ID, endpoint, khuyên và cạnh song song trước khi mutate. Khi xóa cạnh, đọc đầu mút từ edge record rồi dọn mọi index liên quan. Khi xóa đỉnh, chọn rõ RESTRICT hoặc CASCADE và thu thập snapshot các cạnh liên thuộc trước khi xóa. Adjacency list phù hợp đồ thị thưa và cập nhật theo bậc đỉnh; adjacency matrix phù hợp đồ thị dày, số đỉnh ổn định. Trong hệ thống lưu bền vững hoặc nhiều request đồng thời, dùng transaction, constraint/lock và phát event sau commit để giữ tính nhất quán.
