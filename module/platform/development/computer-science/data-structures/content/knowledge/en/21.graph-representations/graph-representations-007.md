# Danh sách kề có thứ tự, tập kề và kiểm tra cạnh tồn tại

> **Chương:** Biểu diễn đồ thị  
> **Học phần:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

Khi lưu một đồ thị, ta thường cần làm ba việc: duyệt các đỉnh kề của một đỉnh, kiểm tra hai đỉnh có nối với nhau hay không, và cập nhật cạnh khi đồ thị thay đổi. Một **danh sách kề** (*adjacency list*) lưu các láng giềng theo một thứ tự xác định; một **tập kề** (*adjacency set*) lưu các láng giềng dưới dạng tập hợp để kiểm tra thành viên nhanh. Hai cách biểu diễn có cùng ý nghĩa đồ thị nhưng có đặc tính thao tác khác nhau.

Nếu chỉ dùng danh sách, việc kiểm tra một cạnh thường phải quét danh sách láng giềng. Nếu chỉ dùng tập, việc duyệt thường không có thứ tự mà ứng dụng có thể dựa vào. Một thiết kế kết hợp **danh sách có thứ tự và tập thành viên** giữ được thứ tự duyệt đồng thời hỗ trợ kiểm tra cạnh trung bình trong thời gian hằng số.

Bài học phân biệt rõ thứ tự chèn và thứ tự sắp xếp, đồ thị có hướng/vô hướng, quy tắc xử lý cạnh trùng và self-loop, cách duy trì bất biến khi thêm/xóa cạnh, cài đặt Python/C++, và chi phí theo bậc đỉnh. Mục tiêu là chọn cách biểu diễn phù hợp với truy vấn thực tế trong phạm vi `COMPUTER_SCIENCE_DATA_STRUCTURES`.

## 1. Đồ thị và quan hệ kề

Đồ thị được ký hiệu:

\[
G=(V,E),
\]

trong đó `V` là tập đỉnh (*vertices*) và `E` là tập cạnh (*edges*). Với đồ thị có hướng, một cạnh là cung có thứ tự `(u,v)`; với đồ thị vô hướng, cạnh `{u,v}` không phân biệt đầu mút.

Các đỉnh `u` và `v` được gọi là kề nhau nếu có cạnh nối chúng. Tập láng giềng của `u` là:

\[
Adj(u)=\{v\in V\mid (u,v)\in E\}
\]

với đồ thị có hướng theo quy ước cạnh đi ra từ `u`. Với đồ thị vô hướng, `v\in Adj(u)` tương đương `u\in Adj(v)`.

Ví dụ đồ thị vô hướng:

```text
       A ----- B
       |       |
       |       |
       C ----- D ----- E

Adj(A) = {B, C}
Adj(B) = {A, D}
Adj(C) = {A, D}
Adj(D) = {B, C, E}
Adj(E) = {D}
```

Bậc của đỉnh `u` trong đồ thị vô hướng đơn không có self-loop là số láng giềng:

\[
deg(u)=|Adj(u)|.
\]

Trong đồ thị có hướng, ta phân biệt bậc ra `outdeg(u)` và bậc vào `indeg(u)`. Danh sách kề thường lưu các đỉnh đi tới từ `u`; muốn truy vấn nhanh bậc vào hoặc các cạnh đi vào, có thể cần thêm biểu diễn ngược.

## 2. Danh sách kề có thứ tự

Một danh sách kề lưu các láng giềng trong một list/vector. Ví dụ:

```python
adj = {
    "A": ["B", "C"],
    "B": ["A", "D"],
    "C": ["A", "D"],
    "D": ["B", "C", "E"],
    "E": ["D"],
}
```

Danh sách có thể mang một trong hai ý nghĩa thứ tự thường gặp:

- **Thứ tự chèn:** láng giềng xuất hiện theo thứ tự cạnh được thêm vào đồ thị.
- **Thứ tự sắp xếp:** láng giềng luôn được giữ theo một comparator, chẳng hạn tăng dần theo mã đỉnh.

Hai quy ước này không giống nhau. Thứ tự chèn thuận tiện khi cần tái tạo lịch sử nhập dữ liệu hoặc muốn duyệt theo thứ tự thêm cạnh. Thứ tự sắp xếp hữu ích khi kết quả duyệt cần ổn định, dễ so sánh hoặc cần quy tắc phá hòa rõ ràng.

### 2.1. Kiểm tra cạnh trong danh sách

Với `adj[u]` là list có `deg(u)` phần tử, kiểm tra cạnh `u→v` bằng cách quét:

```python
def has_edge_list(adj, u, v):
    return v in adj[u]
```

Phép membership trên list so sánh lần lượt các phần tử. Trong trường hợp xấu nhất phải xem hết danh sách:

\[
T_{\mathrm{hasEdge}}(u)=O(deg(u)).
\]

Với đồ thị vô hướng, nếu bất biến đối xứng được giữ, chỉ cần kiểm tra `v in adj[u]`; không cần quét cả hai phía.

### 2.2. Thêm và xóa cạnh

Nếu chấp nhận cạnh trùng, append một láng giềng vào list mất thời gian khấu hao `O(1)`. Nhưng với **đồ thị đơn** không cho cạnh trùng, phải kiểm tra cạnh đã tồn tại trước khi append; tổng chi phí thêm cạnh lúc này là `O(deg(u))`.

Xóa một láng giềng khỏi list thường cần tìm vị trí rồi dịch các phần tử phía sau, nên tốn `O(deg(u))`.

Với đồ thị vô hướng, mỗi cạnh `{u,v}` được biểu diễn ở cả hai danh sách:

- `v` nằm trong `adj[u]`.
- `u` nằm trong `adj[v]`.

Do đó thêm/xóa cạnh vô hướng phải cập nhật cả hai phía. Nếu chỉ cập nhật một phía, đồ thị được lưu sẽ không còn đối xứng.

### 2.3. Danh sách sắp xếp và tìm kiếm nhị phân

Nếu mỗi danh sách luôn được sắp xếp theo thứ tự khóa, có thể dùng binary search để kiểm tra thành viên:

\[
T_{\mathrm{hasEdge}}(u)=O(\log deg(u)).
\]

Tuy nhiên, chèn một phần tử vào giữa list/vector vẫn cần dịch phần tử, nên mất `O(deg(u))`. Duy trì danh sách sắp xếp phù hợp khi truy vấn thành viên nhiều hơn cập nhật, hoặc khi thứ tự duyệt tăng dần là yêu cầu quan trọng.

Không được dùng binary search trên danh sách đã bị thêm phần tử tùy ý mà chưa sắp xếp lại; khi đó kết quả tìm kiếm không còn đáng tin cậy.

## 3. Tập kề (adjacency set)

Tập kề lưu láng giềng bằng một cấu trúc set:

```python
adj_set = {
    "A": {"B", "C"},
    "B": {"A", "D"},
    "C": {"A", "D"},
    "D": {"B", "C", "E"},
    "E": {"D"},
}
```

Tập hợp không chứa phần tử trùng. Với hash set như `set` trong Python hoặc `std::unordered_set` trong C++, kiểm tra thành viên có thời gian **trung bình/kỳ vọng** `O(1)`:

```python
def has_edge_set(adj_set, u, v):
    return v in adj_set[u]
```

Đây không phải bảo đảm `O(1)` trong mọi trường hợp. Khi va chạm hash nhiều hoặc hash của khóa có chi phí cao, thao tác có thể chậm hơn; cận xấu nhất của một hash set có thể tăng tới tuyến tính theo số phần tử trong tập.

### 3.1. Tập có thứ tự và tập băm

Cần phân biệt:

- **Hash set:** thường có membership trung bình `O(1)`; thứ tự duyệt không phải hợp đồng mà chương trình nên dựa vào.
- **Ordered set/tree set:** giữ thứ tự theo comparator; tìm, thêm, xóa thường `O(log deg(u))`.
- **Sorted list:** cũng duyệt theo thứ tự; binary search `O(log deg(u))` nhưng chèn/xóa vẫn cần dịch `O(deg(u))`.

Tên gọi “set” không tự nói lên độ phức tạp. Cần biết container cụ thể là hash-based hay tree-based.

### 3.2. Ưu và nhược điểm của tập kề

**Ưu điểm:**

- Kiểm tra cạnh nhanh theo kỳ vọng với hash set.
- Không cần tự kiểm tra trùng trước khi thêm; thao tác add không tạo phần tử thứ hai giống nhau.
- Xóa một láng giềng nhanh theo kỳ vọng.
- Biểu đạt trực tiếp ý nghĩa “tập láng giềng”.

**Hạn chế:**

- Không có thứ tự chèn/sắp xếp ổn định theo hợp đồng chung.
- Tốn bộ nhớ metadata/hash table hơn list đơn giản.
- Duyệt toàn bộ láng giềng vẫn cần `O(deg(u))`.
- Nếu ứng dụng cần thứ tự kết quả, phải sắp xếp khi truy vấn hoặc dùng cấu trúc khác.

## 4. Kết hợp danh sách có thứ tự và tập thành viên

Một ứng dụng có thể vừa cần duyệt láng giềng theo thứ tự chèn, vừa gọi `has_edge(u,v)` nhiều lần. Khi ấy có thể giữ hai chỉ mục cho cùng một tập láng giềng:

- `ordered[u]`: list lưu thứ tự duyệt.
- `members[u]`: set dùng kiểm tra thành viên.

Bất biến trung tâm:

\[
set(ordered[u])=members[u]
\]

và list không có phần tử trùng:

\[
|ordered[u]|=|members[u]|.
\]

Với đồ thị vô hướng, còn cần bất biến đối xứng:

\[
v\in members[u]\iff u\in members[v].
\]

```text
                 Đỉnh u
                   |
          +--------+--------+
          |                 |
       ordered[u]        members[u]
       [B, C, E]          {B, C, E}
          |                 |
     Duyệt theo thứ tự   Kiểm tra v thuộc tập?
          +--------+--------+
                   |
             Cùng một Adj(u)
```

### 4.1. Khi nào cấu trúc kết hợp hữu ích?

Cấu trúc kết hợp hợp lý khi:

- Duyệt láng giềng thường xuyên và cần thứ tự xác định.
- Kiểm tra cạnh cũng thường xuyên, đặc biệt trong BFS/DFS có nhiều lần kiểm tra.
- Đồ thị được cập nhật vừa phải và bộ nhớ bổ sung chấp nhận được.
- Thứ tự chèn là một phần của kết quả hoặc quy tắc xử lý.

Nếu đồ thị chỉ được đọc một lần và mỗi đỉnh được duyệt đúng một lần, list đơn giản có thể đủ. Nếu ứng dụng chỉ hỏi cạnh tồn tại và không quan tâm thứ tự, set có thể đủ. Không nên lưu hai cấu trúc chỉ vì “nhanh hơn” nếu workload không cần cả hai.

## 5. Bất biến của đồ thị có hướng và vô hướng

### 5.1. Đồ thị có hướng

Cạnh `u→v` chỉ yêu cầu `v` nằm trong danh sách/tập kề đi ra của `u`:

\[
v\in Adj(u).
\]

Không suy ra `u\in Adj(v)`. Ví dụ:

```text
A ---> B
^      |
|      v
D <--- C

Adj(A) = {B}
Adj(B) = {C}
Adj(C) = {D}
Adj(D) = {A}
```

Khi thêm cung `u→v`, chỉ cập nhật cấu trúc của `u`. Nếu cần truy vấn nhanh các cạnh đi vào một đỉnh, duy trì thêm danh sách kề ngược `incoming[v]`.

### 5.2. Đồ thị vô hướng

Cạnh `{u,v}` phải được lưu ở cả hai đầu:

\[
v\in Adj(u)\quad\text{và}\quad u\in Adj(v).
\]

```python
def add_undirected_edge(adj, u, v):
    if v not in adj[u]:
        adj[u].append(v)
    if u not in adj[v]:
        adj[v].append(u)
```

Đoạn code minh họa dùng list; hai phép kiểm tra membership đều tuyến tính theo bậc đỉnh. Với list và set kết hợp, cập nhật thành viên có thể nhanh hơn nhưng vẫn phải cập nhật cả hai phía.

### 5.3. Không tạo đỉnh chưa tồn tại một cách vô ý

Một API cần định nghĩa rõ việc thêm cạnh với đỉnh chưa có trong `V`:

- Tự động thêm hai đầu mút vào đồ thị; hoặc
- Từ chối và yêu cầu caller thêm đỉnh trước.

Cả hai chính sách đều hợp lệ nếu được ghi rõ. Ví dụ Python ở phần 7 chọn **tự động thêm đỉnh** khi gọi `add_edge`.

## 6. Cạnh trùng, self-loop và đồ thị đa cạnh

Cách biểu diễn phải khớp loại đồ thị mà ứng dụng cần.

### 6.1. Đồ thị đơn

Đồ thị đơn có tối đa một cạnh giữa một cặp đỉnh và không có self-loop. Đây là mô hình được dùng trong các ví dụ cài đặt chính của bài học:

- Một cặp `u,v` chỉ xuất hiện một lần.
- Thêm lại cạnh đã tồn tại không làm thay đổi đồ thị.
- Tập kề tự nhiên loại bỏ phần tử trùng.
- List cần kiểm tra membership trước khi append.

Chính sách này làm cho list và set có cùng nội dung logic.

### 6.2. Self-loop

Self-loop là cạnh nối một đỉnh với chính nó. Bài học chính từ chối self-loop để giữ ví dụ đơn giản và tránh nhập nhằng trong cách đếm bậc.

Nếu ứng dụng cho phép self-loop, cần thống nhất cách lưu. Với đồ thị vô hướng, tập kề của `u` có thể chứa `u` đúng một lần, nhưng theo quy ước toán học, self-loop đóng góp **2** vào bậc của đỉnh. Nếu dùng độ dài list/set trực tiếp làm bậc, phải điều chỉnh quy tắc đếm hoặc lưu loop riêng.

### 6.3. Đồ thị đa cạnh

Đồ thị đa cạnh cho phép nhiều cạnh giữa cùng hai đỉnh. Một set láng giềng không thể biểu diễn số lượng cạnh song song, vì nó chỉ giữ một phần tử `v`.

Có thể dùng:

- Danh sách các bản ghi cạnh, mỗi bản ghi có `edge_id`.
- Map từ cặp đỉnh sang danh sách trọng số/ID cạnh.
- Map đếm số cạnh song song nếu chỉ cần multiplicity.

Ví dụ:

```python
parallel_edges = {
    "A": {
        "B": [5, 8],  # hai cạnh A-B có trọng số khác nhau
    }
}
```

Nếu cạnh song song có cùng trọng số nhưng là hai thực thể riêng, vẫn cần lưu ID hoặc số lượng; chỉ lưu một trọng số sẽ làm mất thông tin.

## 7. Ví dụ Python: giữ thứ tự và kiểm tra cạnh nhanh

Cài đặt sau biểu diễn **đồ thị đơn, không self-loop**. Mỗi đỉnh có một list giữ thứ tự chèn và một set làm chỉ mục membership. Đồ thị có hướng chỉ cập nhật đầu đi ra; đồ thị vô hướng cập nhật hai phía.

```python
from collections.abc import Hashable
from typing import Generic, TypeVar

V = TypeVar("V", bound=Hashable)


class OrderedAdjacencyGraph(Generic[V]):
    def __init__(self, directed: bool = False):
        self.directed = directed
        self.ordered: dict[V, list[V]] = {}
        self.members: dict[V, set[V]] = {}

    def add_vertex(self, vertex: V) -> None:
        if vertex not in self.ordered:
            self.ordered[vertex] = []
            self.members[vertex] = set()

    def add_edge(self, u: V, v: V) -> bool:
        """Thêm cạnh; trả False nếu cạnh đã tồn tại."""
        if u == v:
            raise ValueError("self-loops are not supported")

        self.add_vertex(u)
        self.add_vertex(v)

        if v in self.members[u]:
            return False

        self.ordered[u].append(v)
        self.members[u].add(v)

        if not self.directed:
            self.ordered[v].append(u)
            self.members[v].add(u)

        return True

    def has_edge(self, u: V, v: V) -> bool:
        return u in self.members and v in self.members[u]

    def neighbors(self, u: V) -> tuple[V, ...]:
        """Trả snapshot theo thứ tự chèn, không lộ list nội bộ."""
        if u not in self.ordered:
            raise KeyError(u)
        return tuple(self.ordered[u])

    def remove_edge(self, u: V, v: V) -> bool:
        if not self.has_edge(u, v):
            return False

        self.members[u].remove(v)
        self.ordered[u].remove(v)

        if not self.directed:
            self.members[v].remove(u)
            self.ordered[v].remove(u)

        return True

    def validate(self) -> bool:
        """Kiểm tra list/set đồng nhất và tính đối xứng nếu vô hướng."""
        if self.ordered.keys() != self.members.keys():
            raise AssertionError("vertex indexes differ")

        for u, neighbors in self.ordered.items():
            neighbor_set = self.members[u]

            if len(neighbors) != len(neighbor_set):
                raise AssertionError("duplicate neighbor in ordered list")
            if set(neighbors) != neighbor_set:
                raise AssertionError("ordered list and membership set differ")

            for v in neighbors:
                if v not in self.ordered:
                    raise AssertionError("neighbor is not a graph vertex")
                if u == v:
                    raise AssertionError("self-loop found")

                if not self.directed and u not in self.members[v]:
                    raise AssertionError("undirected adjacency is asymmetric")

        return True


graph = OrderedAdjacencyGraph[str](directed=False)

graph.add_edge("A", "B")
graph.add_edge("A", "C")
graph.add_edge("B", "D")

assert graph.neighbors("A") == ("B", "C")
assert graph.has_edge("A", "B")
assert not graph.has_edge("A", "D")
assert not graph.add_edge("A", "B")  # cạnh trùng
assert graph.remove_edge("A", "B")
assert not graph.has_edge("A", "B")
assert graph.has_edge("B", "A") is False
assert graph.validate()
```

### 7.1. Bất biến được giữ ở đâu?

- `add_vertex` tạo đồng thời list rỗng và set rỗng cho cùng một đỉnh.
- `add_edge` kiểm tra set trước, rồi thêm vào cả list và set.
- Với đồ thị vô hướng, thao tác thêm cũng cập nhật phía ngược.
- `remove_edge` xóa khỏi cả list và set; đồ thị vô hướng xóa cả hai chiều.
- `neighbors` trả tuple snapshot để caller không thể sửa list nội bộ mà làm lệch set.
- `validate` phát hiện list có phần tử trùng, list/set không đồng nhất hoặc cạnh vô hướng thiếu phía đối xứng.

Trong code thực tế, các bước cập nhật hai phía cần được xem như một thao tác logic. Nếu có nhiều thread cùng sửa đồ thị, cần khóa hoặc cơ chế đồng bộ để không có lúc một phía đã cập nhật nhưng phía kia chưa cập nhật.

### 7.2. Lưu ý về khóa đỉnh

Ví dụ dùng đỉnh có thể hash được và so sánh bằng nhau nhất quán. Python yêu cầu đối tượng làm key trong dict/set có hash ổn định trong thời gian nó nằm trong container. Không sửa trường tham gia `__hash__`/`__eq__` của một đỉnh sau khi đưa nó vào đồ thị; nếu hash thay đổi, membership và tra cứu có thể hỏng.

Nếu đỉnh là đối tượng phức tạp, có thể dùng ID bất biến làm khóa và lưu payload ở một bảng riêng.

## 8. Ví dụ C++: vector có thứ tự kèm unordered_set

Với đỉnh được đánh số từ `0` đến `n-1`, có thể lưu hai container cho mỗi đỉnh:

- `ordered[u]`: `std::vector<int>` giữ thứ tự thêm cạnh.
- `members[u]`: `std::unordered_set<int>` kiểm tra cạnh theo kỳ vọng.

Ví dụ dùng C++17:

```cpp
#include <cstddef>
#include <stdexcept>
#include <unordered_set>
#include <vector>

class OrderedGraph {
public:
    explicit OrderedGraph(int vertex_count, bool directed = false)
        : directed_(directed),
          ordered_(checked_size(vertex_count)),
          members_(checked_size(vertex_count)) {}

    bool add_edge(int u, int v) {
        check_vertex(u);
        check_vertex(v);

        if (u == v) {
            throw std::invalid_argument("self-loops are not supported");
        }

        if (members_[u].find(v) != members_[u].end()) {
            return false;
        }

        ordered_[u].push_back(v);
        members_[u].insert(v);

        if (!directed_) {
            ordered_[v].push_back(u);
            members_[v].insert(u);
        }

        return true;
    }

    bool has_edge(int u, int v) const {
        check_vertex(u);
        check_vertex(v);
        return members_[u].find(v) != members_[u].end();
    }

    const std::vector<int>& neighbors(int u) const {
        check_vertex(u);
        return ordered_[u];
    }

private:
    bool directed_;
    std::vector<std::vector<int>> ordered_;
    std::vector<std::unordered_set<int>> members_;

    static std::size_t checked_size(int count) {
        if (count < 0) {
            throw std::invalid_argument("negative vertex count");
        }
        return static_cast<std::size_t>(count);
    }
    void check_vertex(int u) const {
        if (u < 0 || static_cast<std::size_t>(u) >= ordered_.size()) {
            throw std::out_of_range("vertex id out of range");
        }
    }
};
```

Trong C++17, `unordered_set::find` là cách kiểm tra membership trung bình `O(1)`. Ví dụ chỉ minh họa thêm cạnh và truy vấn; nếu cần xóa cạnh, phải xóa khỏi cả vector và set, đồng thời xóa phía đối diện khi đồ thị vô hướng.

`neighbors` trả tham chiếu const để caller đọc thứ tự mà không sửa vector. Nếu caller giữ tham chiếu này trong khi đồ thị thay đổi, thao tác vector có thể làm iterator/tham chiếu bị vô hiệu; API lớn hơn nên quy định rõ vòng đời snapshot hoặc khóa đọc.

Ví dụ tập trung vào bất biến của biểu diễn và giả định cấp phát bộ nhớ thành công, không có cập nhật đồng thời. Trong thư viện production, nếu cần bảo đảm mạnh khi cấp phát thất bại, thao tác thêm cạnh vô hướng nên có rollback để tránh cập nhật thành công một phía nhưng thất bại ở phía còn lại.

## 9. Độ phức tạp theo bậc đỉnh

Gọi `d=deg(u)` là số láng giềng của đỉnh `u`. So sánh các lựa chọn:

| Thao tác trên `Adj(u)` | List theo thứ tự chèn | Sorted list | Hash set | List + hash set |
|---|---:|---:|---:|---:|
| Kiểm tra `v∈Adj(u)` | `O(d)` | `O(log d)` | `O(1)` kỳ vọng | `O(1)` kỳ vọng |
| Thêm láng giềng mới, không xét trùng | `O(1)` khấu hao | `O(d)` | `O(1)` kỳ vọng | `O(1)` khấu hao/kỳ vọng |
| Thêm và từ chối trùng | `O(d)` | `O(d)` do dịch | `O(1)` kỳ vọng | `O(1)` kỳ vọng |
| Xóa láng giềng | `O(d)` | `O(d)` | `O(1)` kỳ vọng | `O(d)` do xóa khỏi list |
| Duyệt mọi láng giềng | `O(d)` | `O(d)` | `O(d)` | `O(d)` theo thứ tự |
| Thứ tự duyệt | Thứ tự chèn | Thứ tự comparator | Không cam kết | Thứ tự chèn |

Bảng giả định list/vector dùng mảng động, sorted list cần dịch phần tử khi chèn, và hash set có hash phân bố đủ tốt. Chi phí hash là kỳ vọng/trung bình, không phải cận xấu nhất tuyệt đối.

### 9.1. Chi phí trên toàn đồ thị

Với đồ thị có `|V|` đỉnh và `|E|` cạnh:

- Tổng số phần tử láng giềng của đồ thị có hướng là `|E|`.
- Tổng số phần tử láng giềng của đồ thị vô hướng đơn không self-loop là `2|E|` vì mỗi cạnh xuất hiện ở hai đầu.
- Danh sách kề có tổng dung lượng `O(|V|+|E|)`, bao gồm cả các đỉnh cô lập.
- Tập kề cũng có `O(|V|+|E|)` phần tử logic nhưng thường có overhead bộ nhớ cao hơn do hash table.
- Biểu diễn kết hợp list + set lưu mỗi quan hệ kề hai lần trong hai container, nên tăng bộ nhớ đáng kể.

### 9.2. Kiểm tra cạnh so với ma trận kề

Ma trận kề `A` dùng `A[u][v]` để biểu diễn có cạnh hay không:

- Kiểm tra cạnh: `O(1)`.
- Duyệt láng giềng của một đỉnh: `O(|V|)` vì phải quét cả hàng.
- Bộ nhớ: `O(|V|^2)`.

Danh sách/tập kề phù hợp hơn khi đồ thị thưa (*sparse*), tức `|E|` nhỏ hơn nhiều so với `|V|^2`. Ma trận kề có thể phù hợp với đồ thị dày (*dense*) hoặc khi kiểm tra cạnh là thao tác áp đảo và số đỉnh vừa phải.

## 10. Chính sách thứ tự: chèn hay sắp xếp?

Một API cần nói rõ thứ tự mà `neighbors(u)` trả về. Có ba lựa chọn:

1. **Thứ tự chèn:** mỗi lần thêm cạnh mới, append vào cuối list. Dễ cài đặt và giữ lịch sử thêm cạnh.
2. **Thứ tự comparator:** chèn vào đúng vị trí để list luôn sắp xếp. Kết quả duyệt ổn định theo khóa, nhưng cập nhật tốn thời gian dịch.
3. **Sắp xếp khi truy vấn:** lưu list theo thứ tự chèn, nhưng tạo bản sao đã sắp xếp khi cần kết quả chuẩn hóa. Chi phí mỗi truy vấn là `O(d log d)`.

Không nên dựa vào thứ tự duyệt của hash set để tạo output có tính tái lập. Nếu thuật toán BFS/DFS cần thứ tự phá hòa ổn định, hãy dùng list có thứ tự hoặc sắp xếp láng giềng trước khi duyệt.

### 10.1. Thứ tự có thể làm thay đổi kết quả thuật toán

BFS luôn tìm được khoảng cách ngắn nhất theo số cạnh trong đồ thị không trọng số, bất kể thứ tự xét láng giềng. Nhưng nếu có nhiều đường đi ngắn nhất, thứ tự duyệt có thể quyết định đường đi nào được ghi nhận đầu tiên.

Tương tự, DFS có thể tạo cây DFS khác nhau khi thứ tự láng giềng thay đổi. Vì vậy thứ tự không làm thay đổi tập cạnh của đồ thị, nhưng có thể làm thay đổi **kết quả cụ thể** mà thuật toán chọn khi có nhiều đáp án hợp lệ.

## 11. Trọng số và dữ liệu gắn với cạnh

Với đồ thị có trọng số, danh sách láng giềng có thể lưu cặp `(neighbor, weight)`:

```python
weighted_adj = {
    "A": [("B", 4), ("C", 7)],
    "B": [("A", 4)],
    "C": [("A", 7)],
}
```

Nếu cần kiểm tra cạnh tồn tại thường xuyên, có thể dùng:

```python
weighted_members = {
    "A": {"B", "C"},
    "B": {"A"},
    "C": {"A"},
}

weights = {
    ("A", "B"): 4,
    ("A", "C"): 7,
    ("B", "A"): 4,
    ("C", "A"): 7,
}
```

Với đồ thị vô hướng, nếu lưu trọng số theo cặp có thứ tự, phải chuẩn hóa khóa cạnh (ví dụ sắp xếp hai ID) hoặc cập nhật cả hai chiều. Cách khác là `dict[u][v] = weight`, trong đó mỗi đỉnh ánh xạ tới một dict láng giềng và trọng số.

Một dict láng giềng vừa lưu membership vừa lưu trọng số:

```python
weighted_adj = {
    "A": {"B": 4, "C": 7},
    "B": {"A": 4},
    "C": {"A": 7},
}

has_edge = "B" in weighted_adj["A"]
weight = weighted_adj["A"].get("B")
```

Cấu trúc này tiện cho đồ thị đơn có trọng số: membership trung bình `O(1)` và lấy trọng số cũng trung bình `O(1)`. Nó không tự biểu diễn được nhiều cạnh song song giữa cùng một cặp đỉnh; muốn hỗ trợ multigraph cần lưu danh sách edge record hoặc danh sách trọng số.

## 12. Duy trì tính nhất quán khi cập nhật

Khi lưu nhiều chỉ mục cho cùng một đồ thị, mỗi thao tác cập nhật phải giữ chúng đồng bộ.

Với cấu trúc list + set:

- Thêm cạnh mới: kiểm tra membership, thêm vào set và list.
- Xóa cạnh: xóa khỏi set và list.
- Thêm đỉnh: tạo cả list và set rỗng.
- Xóa đỉnh: phải xóa mọi cạnh đi ra và mọi cạnh đi vào; trong đồ thị vô hướng, mỗi láng giềng cũng phải bỏ liên kết ngược.
- Đồ thị có hướng: nếu lưu thêm `incoming`, mọi thao tác thêm/xóa phải cập nhật cả `outgoing` và `incoming`.

Không cho caller sửa trực tiếp list nội bộ. Nếu họ tự append vào list mà không thêm vào set, `has_edge` có thể trả sai; nếu tự xóa trong set mà không xóa list, traversal có thể vẫn thấy cạnh đã bị xóa.

### 12.1. Xóa đỉnh có thể tốn nhiều hơn xóa cạnh

Với đồ thị vô hướng, nếu biết `u` có `d` láng giềng, xóa đỉnh `u` cần xóa liên kết ở mỗi láng giềng. Với list + set, xóa từng liên kết khỏi list của láng giềng có thể tốn tổng:

\[
O\left(\sum_{v\in Adj(u)} deg(v)\right)
\]

trong cài đặt list thông thường. Nếu đồ thị có hướng và không lưu danh sách cạnh vào, tìm mọi cạnh đi vào `u` có thể phải quét toàn bộ đồ thị. Một chỉ mục `incoming` giúp thao tác đó hiệu quả hơn.

Đây là ví dụ cho thấy chọn cấu trúc dữ liệu phải dựa trên toàn bộ workload, không chỉ một truy vấn `has_edge`.

## 13. Những trường hợp biên cần xác định

- **Đỉnh cô lập:** phải có entry rỗng trong cả list và set; không có cạnh vẫn là một đỉnh hợp lệ.
- **Cạnh trùng:** đồ thị đơn bỏ qua lần thêm thứ hai hoặc trả trạng thái duplicate.
- **Self-loop:** cho phép hay từ chối; nếu cho phép, quy tắc lưu và tính bậc phải rõ.
- **Đồ thị vô hướng:** thêm/xóa phải cập nhật hai đầu mút.
- **Đồ thị có hướng:** không tự thêm cạnh ngược.
- **Đỉnh chưa tồn tại:** tự tạo hoặc từ chối theo hợp đồng API.
- **Đỉnh không hash được:** không dùng trực tiếp làm key của dict/set; ánh xạ sang ID bất biến.
- **Khóa hash thay đổi:** không sửa dữ liệu ảnh hưởng `__hash__`/`__eq__` khi đỉnh đang nằm trong set/dict.
- **Đồ thị đa cạnh:** set láng giềng không đủ để giữ multiplicity hoặc ID cạnh.
- **Thứ tự đầu ra:** không dựa vào hash set; quy định thứ tự chèn hoặc comparator.
- **Cập nhật đồng thời:** cần đồng bộ để list/set và hai phía của cạnh không ở trạng thái lệch nhau.
- **Iterator đang hoạt động:** không sửa container trong khi duyệt nếu API chưa quy định hành vi; dùng snapshot khi cần.

## 14. Chọn biểu diễn theo workload

| Nhu cầu chính | Biểu diễn gợi ý | Lý do |
|---|---|---|
| Đồ thị thưa, chủ yếu duyệt láng giềng | List kề | Gọn và duyệt `O(deg(u))` |
| Thêm cạnh nhanh, kiểm tra trùng nhanh | Set kề | Membership/add trung bình `O(1)` |
| Duyệt theo thứ tự chèn và kiểm tra cạnh thường xuyên | List + hash set | Giữ thứ tự và membership nhanh |
| Duyệt láng giềng theo khóa | Sorted list hoặc ordered set | Thứ tự xác định |
| Đồ thị dày, kiểm tra cạnh liên tục | Ma trận kề | Membership `O(1)`, đổi lại bộ nhớ `O(V^2)` |
| Đồ thị có trọng số đơn | Dict láng giềng → weight | Kiểm tra cạnh và lấy trọng số cùng lúc |
| Đồ thị đa cạnh | Edge list / neighbor → edge records | Giữ nhiều cạnh giữa cùng cặp đỉnh |

Không có biểu diễn tốt nhất cho mọi đồ thị. Nếu kiểm tra cạnh rất ít, thêm set có thể chỉ làm tăng bộ nhớ và chi phí đồng bộ. Nếu cần thứ tự kết quả và membership cùng lúc, cấu trúc kết hợp có thể xứng đáng với phần bộ nhớ thêm.

## 15. Bài tập tự luyện và gợi ý

**Bài 1 — Lập danh sách kề.** Với đồ thị vô hướng có cạnh `{A,B}`, `{A,C}` và `{B,D}`, hãy viết `Adj` của bốn đỉnh.

*Gợi ý:* `Adj(A)={B,C}`, `Adj(B)={A,D}`, `Adj(C)={A}`, `Adj(D)={B}`.

**Bài 2 — Có hướng hay vô hướng?** Nếu có cung `A→B`, có bắt buộc `A` xuất hiện trong `Adj(B)` không?

*Gợi ý:* Không. Chỉ đồ thị vô hướng mới có tính đối xứng này.

**Bài 3 — Độ phức tạp list.** Đỉnh `u` có 120 láng giềng. Kiểm tra một cạnh bằng list có cận xấu nhất theo bậc là bao nhiêu?

*Gợi ý:* `O(deg(u))=O(120)` phép so sánh, tức tuyến tính theo số láng giềng.

**Bài 4 — Hash set.** Vì sao nói membership của hash set là trung bình `O(1)` thay vì luôn luôn `O(1)`?

*Gợi ý:* Va chạm hash hoặc hash tốn kém có thể làm thao tác chậm hơn; cận xấu nhất có thể tuyến tính.

**Bài 5 — Thứ tự duyệt.** Hai tập kề có cùng phần tử nhưng khác thứ tự khi chuyển thành list. Đồ thị có thay đổi không? Kết quả DFS có thể thay đổi không?

*Gợi ý:* Tập cạnh không đổi; cây DFS và thứ tự thăm có thể khác.

**Bài 6 — Bất biến list/set.** Nếu `ordered[u]=[A,B]` nhưng `members[u]={A,C}`, lỗi gì xảy ra?

*Gợi ý:* Hai chỉ mục không cùng biểu diễn `Adj(u)`; membership cho B sai và C sai so với traversal.

**Bài 7 — Cạnh vô hướng.** Khi thêm cạnh `{u,v}`, vì sao phải cập nhật cả `Adj(u)` và `Adj(v)`?

*Gợi ý:* Quan hệ kề vô hướng đối xứng; thiếu một phía làm biểu diễn không hợp lệ.

**Bài 8 — Sorted list.** Binary search kiểm tra membership `O(log d)`, nhưng vì sao chèn vẫn có thể `O(d)`?

*Gợi ý:* Phải dịch các phần tử phía sau để giữ thứ tự trong mảng liên tục.

**Bài 9 — Cạnh trùng.** Một đồ thị đơn nhận lệnh thêm cạnh `(A,B)` hai lần. Tập kề xử lý tự nhiên thế nào?

*Gợi ý:* Lần đầu thêm; lần hai không tạo phần tử mới và có thể trả `False`/duplicate.

**Bài 10 — Self-loop.** Nếu cho phép cạnh `{u,u}`, vì sao độ dài tập kề của `u` không nhất thiết bằng bậc toán học của `u`?

*Gợi ý:* Tập chứa u một lần, trong khi self-loop đóng góp hai vào bậc của đồ thị vô hướng.

**Bài 11 — Đồ thị đa cạnh.** Vì sao một set láng giềng không thể biểu diễn hai cạnh song song giữa A và B?

*Gợi ý:* Hai lần xuất hiện của B bị gộp thành một phần tử; cần edge ID, list cạnh hoặc multiplicity.

**Bài 12 — Trọng số.** Thiết kế một cấu trúc cho phép kiểm tra A-B và lấy trọng số của cạnh trong thời gian kỳ vọng hằng số.

*Gợi ý:* `dict[A][B]=weight`; key B vừa xác nhận cạnh vừa lấy giá trị.

**Bài 13 — Bộ nhớ.** Với đồ thị vô hướng có E cạnh, tổng số phần tử trong tất cả danh sách kề là bao nhiêu?

*Gợi ý:* `2E` vì mỗi cạnh được lưu ở hai đầu mút.

**Bài 14 — Ma trận kề.** Khi nào ma trận kề có thể phù hợp hơn list kề?

*Gợi ý:* Đồ thị dày, số đỉnh vừa phải hoặc membership truy vấn liên tục; đánh đổi bộ nhớ `O(V^2)`.

**Bài 15 — Xóa đỉnh.** Vì sao xóa một đỉnh trong đồ thị có hướng khó nếu chỉ lưu cạnh đi ra?

*Gợi ý:* Cần tìm tất cả cạnh đi vào; nếu không có incoming index, có thể phải quét mọi danh sách kề.

**Bài 16 — Chọn cấu trúc.** Một ứng dụng cần duyệt láng giềng theo thứ tự thêm vào, đồng thời kiểm tra cạnh hàng triệu lần. Nên chọn gì và bất biến nào phải giữ?

*Gợi ý:* List + hash set; `set(ordered[u]) == members[u]`, list không trùng, và nếu vô hướng thì quan hệ phải đối xứng.

---

**Điểm cần nắm:** Danh sách kề có thứ tự giữ thứ tự chèn hoặc thứ tự comparator và duyệt `O(deg(u))`, nhưng kiểm tra cạnh mất `O(deg(u))` nếu quét list. Hash set kiểm tra thành viên trung bình `O(1)` nhưng không cung cấp thứ tự duyệt ổn định theo hợp đồng. Kết hợp list + set giữ được cả hai, với bất biến `set(ordered[u]) == members[u]`; đồ thị vô hướng còn phải cập nhật đối xứng ở hai đầu mút. Xác định rõ chính sách cạnh trùng, self-loop, trọng số và đa cạnh trước khi chọn cấu trúc, rồi phân tích chi phí theo bậc đỉnh và workload thực tế.
