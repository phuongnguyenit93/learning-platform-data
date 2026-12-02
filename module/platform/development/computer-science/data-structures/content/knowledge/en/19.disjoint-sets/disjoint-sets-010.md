# Ứng dụng thành phần liên thông tăng dần và phát hiện chu trình

Trong chương **Tập hợp rời nhau** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**, cấu trúc **Disjoint Set Union (DSU)**, còn gọi là **Union–Find**, giải quyết một dạng bài toán đồ thị rất phổ biến: các cạnh được thêm dần theo thời gian, và ta cần biết những đỉnh nào đã liên thông với nhau.

DSU duy trì một phân hoạch các đỉnh thành những tập hợp rời nhau. Hai thao tác cốt lõi là:

- `find(x)`: tìm đại diện của tập hợp chứa đỉnh `x`.
- `union(a,b)`: hợp nhất hai tập hợp đang chứa `a` và `b`.

Từ hai thao tác này, ta có thể trả lời truy vấn liên thông, đếm số thành phần liên thông sau mỗi lần thêm cạnh và phát hiện chu trình trong đồ thị vô hướng. Khi thêm cạnh `(u,v)`:

- Nếu `find(u)` và `find(v)` khác nhau, cạnh nối hai thành phần trước đó tách biệt; hợp nhất chúng.
- Nếu hai đại diện giống nhau, đã có một đường đi giữa `u` và `v`; cạnh mới khép kín một chu trình.

Kết hợp **path compression** và **union by size/rank**, các thao tác có thời gian khấu hao gần như hằng số, chính xác là O(α(n)) cho mỗi thao tác trong mô hình phân tích chuẩn.

Bài học xây dựng trực giác về phân hoạch, chứng minh tiêu chí phát hiện chu trình, cài đặt DSU bằng Python, theo dõi số thành phần liên thông, xử lý self-loop và cạnh song song, rồi phân tích giới hạn quan trọng: DSU tiêu chuẩn hỗ trợ hợp nhất tăng dần nhưng không tự xử lý việc xóa cạnh.

Trong bức tranh cấu trúc dữ liệu rộng hơn, mảng và danh sách liên kết lưu phần tử theo vị trí hoặc liên kết; stack và queue quản lý thứ tự truy cập; bảng băm hỗ trợ tra cứu khóa; cây và heap tổ chức dữ liệu phân cấp hoặc theo độ ưu tiên; đồ thị biểu diễn các quan hệ giữa đỉnh. DSU là cấu trúc chuyên biệt để duy trì quan hệ cùng thành phần khi các kết nối của đồ thị vô hướng được thêm dần.

## 1. Bài toán thành phần liên thông tăng dần

Xét mạng lưới có `n` thiết bị, đánh số từ `0` đến `n-1`. Ban đầu chưa có kết nối giữa các thiết bị. Theo thời gian, hệ thống nhận các liên kết hai chiều:

~~~text
Thời điểm 0:       Thêm (0, 1):       Thêm (1, 2):

0   1   2   3       0 --- 1   2   3       0 --- 1 --- 2   3

Thêm (3, 4):       Thêm (2, 0):

0 --- 1 --- 2   3 --- 4              0 --- 1 --- 2   3 --- 4
 \_________/                            \_________/
  một thành phần                         chu trình 0-1-2-0
~~~

Một thành phần liên thông là tập đỉnh mà mọi cặp đỉnh trong tập đều có đường đi nối với nhau. Đỉnh cô lập cũng là một thành phần liên thông có đúng một đỉnh.

Trong kịch bản thêm cạnh:

- Ban đầu có `n` thành phần, mỗi đỉnh là một thành phần riêng.
- Một cạnh nối hai thành phần khác nhau làm số thành phần giảm một.
- Một cạnh nối hai đỉnh đã cùng thành phần không làm thay đổi số thành phần và tạo ra chu trình trong đồ thị vô hướng.

### 1.1. Ví dụ truy vấn theo thời gian

Có 6 đỉnh `0, 1, 2, 3, 4, 5`. Ta thêm lần lượt:

| Bước | Cạnh mới | Thành phần sau khi thêm | Số thành phần | Có tạo chu trình? |
|---:|---|---|---:|---|
| 0 | Chưa có cạnh | `{0} {1} {2} {3} {4} {5}` | 6 | Không |
| 1 | `(0, 1)` | `{0,1} {2} {3} {4} {5}` | 5 | Không |
| 2 | `(1, 2)` | `{0,1,2} {3} {4} {5}` | 4 | Không |
| 3 | `(3, 4)` | `{0,1,2} {3,4} {5}` | 3 | Không |
| 4 | `(2, 0)` | `{0,1,2} {3,4} {5}` | 3 | **Có** |
| 5 | `(2, 3)` | `{0,1,2,3,4} {5}` | 2 | Không |
| 6 | `(4, 5)` | `{0,1,2,3,4,5}` | 1 | Không |

Ở bước 4, đã có đường đi `2 → 1 → 0` trước khi thêm cạnh `(2,0)`. Cạnh mới khép kín chu trình `0 → 1 → 2 → 0`.

Ta muốn xử lý mỗi cạnh ngay khi nó xuất hiện, không cần duyệt lại toàn bộ đồ thị sau từng lần cập nhật. Đây chính là trường hợp DSU phù hợp.

## 2. DSU duy trì một phân hoạch

Một **phân hoạch (partition)** của tập đỉnh là cách chia toàn bộ đỉnh thành các nhóm sao cho:

1. Mỗi đỉnh thuộc đúng một nhóm.
2. Hai nhóm khác nhau không giao nhau.
3. Hợp của tất cả nhóm bằng tập đỉnh ban đầu.

DSU lưu phân hoạch đó bằng các cây đại diện. Mỗi nhóm tương ứng một cây; root của cây là **đại diện (representative)** của nhóm.

Ví dụ phân hoạch:

~~~text
Các tập hợp:

{0, 1, 2}      {3, 4}      {5}

Biểu diễn rừng DSU có thể là:

       0             3          5
      / \            |
     1   2            4
~~~

Hình dạng cây cụ thể phụ thuộc thứ tự union và cách nén đường đi. Điều quan trọng là các nút trong cùng cây có cùng đại diện root.

### 2.1. Đại diện không phải là nhãn cố định của nhóm

Nếu `find(2) == find(0)`, ta biết hai đỉnh cùng tập hợp. Giá trị đại diện chỉ là một định danh nội bộ, không nhất thiết là đỉnh nhỏ nhất hay đỉnh được chèn đầu tiên.

Khi hợp nhất, root nào trở thành cha phụ thuộc quy tắc union by size/rank. Vì vậy không nên viết logic nghiệp vụ giả định đại diện của một nhóm luôn là một giá trị cụ thể.

### 2.2. Bất biến cấu trúc

Với mảng `parent`:

- Nếu `parent[x] == x`, `x` là root và đại diện của tập hợp.
- Nếu `parent[x] != x`, `parent[x]` là cha của `x` trong rừng DSU.
- Lần theo `parent` từ bất kỳ đỉnh nào cuối cùng phải tới đúng một root.
- Không có chu trình cha trong một cây DSU.
- Mọi đỉnh trong cùng thành phần có chung root.

Mảng `parent` không lưu cạnh của đồ thị gốc. Nó lưu một **rừng đại diện** phục vụ truy vấn tập hợp. Các liên kết cha trong DSU có thể khác hoàn toàn những cạnh đã được thêm vào đồ thị.

## 3. Hai thao tác cốt lõi: find và union

### 3.1. find: tìm đại diện

Cách đơn giản nhất đi từ nút lên cha cho tới khi gặp root:

~~~text
FIND(x):
    while parent[x] != x:
        x = parent[x]
    return x
~~~

Ví dụ:

~~~text
parent:

0 → 0
1 → 0
2 → 1
3 → 2

find(3):
3 → 2 → 1 → 0
đại diện = 0
~~~

Nếu cây cao, mỗi lần find có thể đi qua nhiều liên kết. Ta cần kỹ thuật tối ưu.

### 3.2. Path compression: nén đường đi

Sau khi tìm được root, có thể đưa tất cả nút đã đi qua trỏ trực tiếp tới root:

~~~text
Trước find(3):           Sau find(3):

0                         0
↑                         ↑
1                         1
↑                         |
2                         2
↑                         |
3                         3
~~~

Khi đường đi được nén, những lần `find` sau trên các nút này ngắn hơn.

Một phiên bản đệ quy:

~~~python
def find(x):
    if parent[x] != x:
        parent[x] = find(parent[x])
    return parent[x]
~~~

Dòng `parent[x] = find(parent[x])` chính là path compression. Nó vừa tìm root, vừa cập nhật đường đi trên đường quay lui.

Có thể cài đặt iterative để tránh giới hạn độ sâu đệ quy của Python. Mã hoàn chỉnh ở mục 6 dùng hai lượt: lượt đầu tìm root, lượt hai nén mọi nút trên đường đi.

### 3.3. union: hợp nhất hai tập hợp

Để hợp nhất hai tập chứa `a` và `b`:

1. Tìm `root_a = find(a)`.
2. Tìm `root_b = find(b)`.
3. Nếu hai root giống nhau, chúng đã cùng tập hợp; không cần nối.
4. Nếu khác nhau, nối một root làm con của root còn lại.

~~~text
Trước:                     Sau union(a, b):

    root_a                     root_a
      |                         /  \
   nhóm A                    nhóm A root_b
                                  |
                               nhóm B
~~~

Phép union chỉ nối **hai root**, không nối trực tiếp hai đỉnh đầu vào. Điều này giữ cho mỗi tập hợp luôn là một cây.

Giá trị trả về thường là boolean:

- `True`: hai tập khác nhau đã được hợp nhất.
- `False`: hai phần tử đã cùng tập hợp, không có thay đổi phân hoạch.

Giá trị boolean này cũng là chìa khóa để phát hiện chu trình.

## 4. Union by size và union by rank

Nếu luôn nối root thứ nhất dưới root thứ hai, cây DSU có thể trở nên cao. Để hạn chế chiều cao, ta chọn root có cây lớn hơn làm cha.

### 4.1. Union by size

Mỗi root lưu số phần tử trong tập hợp của nó:

- `size[root]` là kích thước tập hợp.
- Khi hợp nhất hai root, root có size lớn hơn làm cha.
- Cộng size của root con vào size root cha.

~~~text
Trước:

Root A, size=4        Root B, size=2
      A                     B
     / \                    |
    ...                    ...

Sau:

          A, size=6
          /      \
      nhóm A      B
                  |
                nhóm B
~~~

Nếu hai size bằng nhau, có thể chọn root nào làm cha; mã sẽ chọn root thứ nhất.

**Vì sao quy tắc này hữu ích?** Mỗi khi chiều sâu của một nút tăng, nó phải thuộc một cây có kích thước ít nhất gấp đôi cây cũ. Một nút ban đầu thuộc cây có một phần tử; kích thước cây chứa nó không thể vượt quá `n`. Vì thế chiều sâu trước khi nén đường đi bị chặn bởi O(log n).

### 4.2. Union by rank

Một biến thể khác lưu `rank[root]`, thường được hiểu là cận trên của chiều cao cây:

- Nếu rank hai root khác nhau, root có rank lớn hơn làm cha.
- Nếu rank bằng nhau, chọn một root làm cha và tăng rank của root đó một đơn vị.

Rank không nhất thiết bằng chiều cao thực sau path compression, vì nén đường đi có thể làm cây thấp đi nhưng rank không giảm.

Union by size và union by rank là hai cách thay thế nhau để chọn root cha. Không cần dùng đồng thời cả hai trong một implementation cơ bản.

### 4.3. Kết hợp với path compression

Khi dùng cả path compression và union by size/rank, chuỗi thao tác có tổng thời gian gần tuyến tính:

\[
O(m\alpha(n))
\]

với `m` là số thao tác DSU và `n` là số phần tử.

`α(n)` là hàm Ackermann nghịch đảo. Nó tăng cực kỳ chậm; với mọi kích thước đầu vào có thể gặp trong thực tế, giá trị này rất nhỏ. Vì vậy ta thường mô tả thao tác DSU là **gần O(1) khấu hao**, nhưng không nên viết chính xác là O(1) trong phân tích lý thuyết.

## 5. Ứng dụng 1: cập nhật và truy vấn thành phần liên thông

Khi một cạnh vô hướng `(u, v)` được thêm vào đồ thị, nó chỉ có thể:

- Kết nối hai thành phần khác nhau thành một thành phần.
- Nối hai đỉnh vốn đã cùng thành phần.

DSU trả lời được hai trường hợp bằng một lần `union`.

### 5.1. Cập nhật số thành phần

Ban đầu có `n` đỉnh riêng lẻ:

\[
components=n
\]

Mỗi lần union thành công, số thành phần giảm một:

\[
components\leftarrow components-1
\]

Nếu union thất bại vì hai đỉnh đã cùng thành phần, số thành phần không đổi.

Ví dụ có 6 đỉnh:

~~~text
Ban đầu: components = 6

union(0, 1) thành công → 5
union(1, 2) thành công → 4
union(3, 4) thành công → 3
union(2, 0) thất bại  → 3
union(2, 3) thành công → 2
union(4, 5) thành công → 1
~~~

Không cần duyệt lại mọi đỉnh để đếm thành phần sau từng cạnh.

### 5.2. Trả lời truy vấn hai đỉnh có liên thông không

Hai đỉnh thuộc cùng thành phần khi và chỉ khi chúng có cùng root:

~~~python
def connected(a, b):
    return find(a) == find(b)
~~~

Ví dụ sau các cạnh `(0,1)`, `(1,2)`, `(3,4)`:

- `connected(0, 2)` là `True`.
- `connected(0, 4)` là `False`.
- `connected(3, 4)` là `True`.

Mỗi truy vấn dùng hai lần find.

### 5.3. Khi nào DSU tốt hơn BFS/DFS?

| Nhu cầu | DSU | BFS/DFS |
|---|---|---|
| Thêm cạnh vô hướng tăng dần | Rất phù hợp | Phải quản lý và duyệt lại cấu trúc |
| Hỏi hai đỉnh có cùng thành phần không | O(α(n)) khấu hao | O(V+E) cho một lần duyệt toàn thành phần nếu không lưu kết quả |
| Đếm số thành phần sau mỗi lần union | Cập nhật O(1) sau find | Thường cần duyệt đồ thị |
| Lấy đường đi cụ thể giữa hai đỉnh | Không cung cấp | Có thể truy vết parent trong BFS/DFS |
| Duyệt toàn bộ đỉnh trong một thành phần | Không trực tiếp | Phù hợp |
| Xóa cạnh và chia thành phần | DSU cơ bản không hỗ trợ | Có thể tính lại bằng duyệt đồ thị |

DSU là cấu trúc theo dõi **quan hệ cùng thành phần**, không phải cấu trúc lưu đầy đủ đường đi hay danh sách kề.

## 6. Cài đặt Disjoint Set Union bằng Python

Ta dùng:

- `parent`: mảng cha.
- `size`: kích thước tập hợp tại root.
- `components`: số tập hợp hiện tại.

Các đỉnh được đánh số liên tục từ `0` tới `n-1`.

~~~python
class DisjointSet:
    def __init__(self, n: int):
        if not isinstance(n, int) or isinstance(n, bool):
            raise TypeError("Số phần tử phải là số nguyên")
        if n < 0:
            raise ValueError("Số phần tử không được âm")

        self.parent = list(range(n))
        self.size = [1] * n
        self.components = n

    def _check(self, x: int) -> None:
        if not isinstance(x, int) or isinstance(x, bool):
            raise TypeError("Chỉ số đỉnh phải là số nguyên")
        if x < 0 or x >= len(self.parent):
            raise IndexError("Đỉnh nằm ngoài phạm vi DSU")

    def find(self, x: int) -> int:
        """Tìm root và nén toàn bộ đường đi."""
        self._check(x)

        root = x
        while self.parent[root] != root:
            root = self.parent[root]

        # Nén đường đi: mọi nút trên đường trỏ thẳng tới root.
        while x != root:
            next_node = self.parent[x]
            self.parent[x] = root
            x = next_node

        return root

    def union(self, a: int, b: int) -> bool:
        """Hợp nhất hai tập; True nếu có thay đổi."""
        root_a = self.find(a)
        root_b = self.find(b)

        if root_a == root_b:
            return False

        # Root của tập lớn hơn làm cha.
        if self.size[root_a] < self.size[root_b]:
            root_a, root_b = root_b, root_a

        self.parent[root_b] = root_a
        self.size[root_a] += self.size[root_b]
        self.components -= 1

        return True

    def connected(self, a: int, b: int) -> bool:
        return self.find(a) == self.find(b)

    def component_size(self, x: int) -> int:
        root = self.find(x)
        return self.size[root]

    def count_components(self) -> int:
        return self.components

    def __len__(self) -> int:
        return len(self.parent)
~~~

### 6.1. Vì sao chỉ cập nhật size ở root?

Sau union, root nhỏ hơn trở thành con. `size[root_b]` cũ không còn là kích thước của một tập hợp độc lập, nên mã chỉ cập nhật `size[root_a]`.

Bất biến là:

- `size[r]` chính xác khi `r` là root.
- `size[x]` tại node không phải root có thể là giá trị cũ và không được dùng trực tiếp.
- Muốn lấy kích thước tập chứa `x`, phải gọi `find(x)` rồi đọc `size[root]`.

### 6.2. Hàm thêm cạnh và phát hiện chu trình

Với đồ thị vô hướng, cạnh mới tạo chu trình nếu hai đầu đã liên thông trước khi thêm:

~~~python
def add_undirected_edge(
    dsu: DisjointSet,
    u: int,
    v: int,
) -> bool:
    """
    Thêm cạnh vào phân hoạch DSU.
    Trả True nếu cạnh này khép kín một chu trình.
    """
    merged = dsu.union(u, v)
    return not merged
~~~

Hàm trả về `True` khi `union` trả `False`, nghĩa là hai đầu cạnh đã cùng thành phần.

### 6.3. Xử lý luồng cạnh tăng dần

~~~python
n = 6
dsu = DisjointSet(n)

edges = [
    (0, 1),
    (1, 2),
    (3, 4),
    (2, 0),
    (2, 3),
    (4, 5),
]

cycle_edges = []

for u, v in edges:
    creates_cycle = add_undirected_edge(dsu, u, v)

    if creates_cycle:
        cycle_edges.append((u, v))

    print(
        (u, v),
        "cycle =", creates_cycle,
        "components =", dsu.count_components(),
    )

assert cycle_edges == [(2, 0)]
assert dsu.count_components() == 1
assert dsu.connected(0, 5)
assert dsu.component_size(3) == 6
~~~

Đoạn mã xử lý mỗi cạnh ngay khi nhận. DSU không cần biết toàn bộ danh sách cạnh từ đầu.

## 7. Chứng minh tiêu chí phát hiện chu trình

Đây là lý do DSU có thể phát hiện chu trình trong đồ thị vô hướng mà không cần chạy DFS.

Xét đồ thị trước khi thêm cạnh `e=(u,v)`.

### 7.1. Nếu hai đầu đã cùng thành phần, cạnh mới tạo chu trình

Nếu `find(u)=find(v)`, theo định nghĩa thành phần liên thông, đã tồn tại một đường đi từ `u` tới `v` trong đồ thị trước đó.

Khi thêm cạnh mới `(u,v)`, ta có đường đi cũ cộng với cạnh mới:

~~~text
Đường đi cũ:

u ─── a ─── b ─── v

Thêm cạnh mới:

u ─── a ─── b ─── v
 \_______________/
       cạnh mới
~~~

Hai đầu đường đi được nối lại bằng cạnh mới, tạo thành một chu trình. Vì vậy cạnh này được đánh dấu là cạnh tạo chu trình.

### 7.2. Nếu hai đầu thuộc hai thành phần khác nhau, cạnh mới không tạo chu trình

Nếu `find(u)≠find(v)`, trước khi thêm cạnh không tồn tại đường đi nào từ `u` tới `v`. Nếu đã có đường đi, hai đỉnh phải thuộc cùng thành phần.

Thêm cạnh giữa hai thành phần rời nhau chỉ nối chúng thành một thành phần lớn hơn. Không có đường đi cũ để tạo thành vòng khép kín, nên cạnh mới không tạo chu trình.

### 7.3. Kết luận

\[
\text{Cạnh }(u,v)\text{ tạo chu trình}
\iff find(u)=find(v)
\]

Điều kiện này áp dụng cho **đồ thị vô hướng**. Với đồ thị có hướng, hai đỉnh cùng thành phần liên thông yếu không đủ để kết luận cạnh mới tạo chu trình có hướng; DSU tiêu chuẩn không giải quyết bài toán phát hiện chu trình có hướng.

## 8. Self-loop, cạnh song song và quy ước đồ thị

Cần xác định loại đồ thị trước khi diễn giải kết quả phát hiện chu trình.

### 8.1. Self-loop: cạnh từ một đỉnh tới chính nó

Cạnh `(u,u)` luôn có hai đầu cùng tập hợp:

\[
find(u)=find(u)
\]

Do đó `union(u,u)` trả `False`, và hàm `add_undirected_edge` đánh dấu cạnh tạo chu trình.

Theo quy ước đồ thị vô hướng cho phép self-loop, đây là chu trình độ dài 1. Nếu bài toán chỉ cho phép đồ thị đơn không có self-loop, đầu vào có thể từ chối loại cạnh này trước khi gọi DSU.

### 8.2. Cạnh song song

Giả sử đã thêm `(0,1)` rồi lại nhận `(0,1)` lần thứ hai.

- Lần đầu nối hai thành phần, `union` trả `True`.
- Lần thứ hai hai đầu đã cùng thành phần, `union` trả `False`.

Trong **multigraph** (đồ thị đa cạnh), hai cạnh song song tạo chu trình độ dài 2 theo quy ước thường dùng cho multigraph.

Trong **simple graph** (đồ thị đơn), cạnh trùng không được xem là một cạnh mới hợp lệ. Nếu nguồn dữ liệu có thể gửi lặp, cần khử trùng hoặc bỏ qua cạnh đã tồn tại trước khi gọi DSU. Nếu không, DSU sẽ xem lần lặp đó như một cạnh song song và báo chu trình.

Kiểm tra nhanh hai trường hợp đặc biệt:

~~~python
loop_dsu = DisjointSet(1)
assert add_undirected_edge(loop_dsu, 0, 0)  # self-loop tạo chu trình

multi_dsu = DisjointSet(2)
assert not add_undirected_edge(multi_dsu, 0, 1)  # cạnh đầu nối hai nhóm
assert add_undirected_edge(multi_dsu, 0, 1)      # cạnh song song khép chu trình
~~~

### 8.3. Cạnh tạo chu trình và cạnh dư

Một cạnh bị DSU từ chối không làm thay đổi phân hoạch. Nó được gọi là cạnh dư đối với rừng bao trùm mà DSU đang xây.

Nếu đồ thị vô hướng có `n` đỉnh, `m` cạnh và `c` thành phần liên thông, số cạnh dư là:

\[
m-n+c
\]

Lý do:

- Mỗi thành phần có `v_i` đỉnh cần đúng `v_i-1` cạnh để tạo một cây khung.
- Tổng số cạnh của một rừng khung là `n-c`.
- Các cạnh còn lại là `m-(n-c)=m-n+c`.

Khi xử lý toàn bộ cạnh bằng DSU, mỗi union thành công tương ứng một cạnh của rừng khung; mỗi union thất bại tương ứng một cạnh dư. Công thức này cũng là số chu trình độc lập (cycle rank), không nhất thiết là số lượng mọi chu trình đơn có thể liệt kê.

## 9. Ứng dụng 2: xây dựng rừng khung và đếm chu trình độc lập

Khi đọc cạnh theo thứ tự, ta có thể lưu các cạnh làm union thành công thành một **rừng khung (spanning forest)**:

~~~python
def build_spanning_forest(n: int, edges):
    dsu = DisjointSet(n)
    forest_edges = []
    cycle_edges = []

    for u, v in edges:
        if dsu.union(u, v):
            forest_edges.append((u, v))
        else:
            cycle_edges.append((u, v))

    return dsu, forest_edges, cycle_edges
~~~

Sau khi xử lý hết cạnh:

- `forest_edges` nối tất cả đỉnh trong mỗi thành phần.
- Không có chu trình trong các cạnh được chấp nhận.
- Mỗi cạnh trong `cycle_edges` có hai đầu đã được nối bởi một đường đi trong rừng hiện tại.
- Số cạnh rừng bằng `n-c`.
- Số cạnh dư bằng `m-n+c` nếu đếm cả self-loop/cạnh song song theo quy ước multigraph.

Ví dụ:

~~~python
edges = [
    (0, 1),
    (1, 2),
    (2, 0),
    (3, 4),
    (4, 5),
    (5, 3),
]

dsu, forest, redundant = build_spanning_forest(6, edges)

assert len(forest) == 4
assert len(redundant) == 2
assert dsu.count_components() == 2

assert len(redundant) == len(edges) - 6 + dsu.count_components()
~~~

Hai thành phần `{0,1,2}` và `{3,4,5}` mỗi thành phần có một chu trình tam giác. Rừng khung giữ hai cạnh trong mỗi tam giác; cạnh thứ ba ở mỗi thành phần là cạnh dư.

## 10. Những bài toán DSU phù hợp và không phù hợp

### 10.1. Phù hợp: liên thông tăng dần

DSU phù hợp khi:

- Tập đỉnh đã biết hoặc có thể ánh xạ về chỉ số.
- Cạnh mới chỉ được thêm vào.
- Cần trả lời nhiều truy vấn hai đỉnh có liên thông không.
- Cần biết số thành phần hiện tại.
- Cần phát hiện cạnh mới khép chu trình vô hướng.

Một hệ thống mạng có thể dùng DSU để theo dõi nhóm thiết bị đã kết nối. Một trò chơi có thể dùng DSU để theo dõi vùng đất đã được nối qua các con đường mới. Một thuật toán xử lý cạnh theo thứ tự có thể dùng DSU để duy trì các thành phần mà không duyệt lại đồ thị.

### 10.2. Không phù hợp: xóa cạnh tùy ý

DSU tiêu chuẩn chỉ biết hợp nhất tập hợp. Khi xóa một cạnh, thành phần có thể:

- Vẫn liên thông nhờ một đường thay thế.
- Bị chia thành hai hoặc nhiều phần.

DSU không lưu đầy đủ các cạnh để xác định điều đó. Phân hoạch của DSU chỉ có thể co lại số nhóm qua union, không có thao tác chuẩn để tách một nhóm.

Ví dụ:

~~~text
Trước khi xóa:

0 ─── 1 ─── 2

Xóa cạnh (1, 2):

0 ─── 1       2
~~~

Nếu chỉ nhìn DSU, ba đỉnh đã nằm trong cùng tập hợp; DSU không biết cạnh `(0,1)` và `(1,2)` là những liên kết cụ thể nào để tách nhóm.

Nếu bài toán có xóa cạnh, có thể cần:

- BFS/DFS trên đồ thị hiện tại.
- Thuật toán offline dynamic connectivity với DSU rollback và segment tree theo thời gian.
- Cấu trúc dynamic connectivity chuyên biệt cho cập nhật online.

Đó là các bài toán nâng cao, không phải khả năng của DSU tiêu chuẩn.

### 10.3. Không phù hợp: tìm đường đi cụ thể

DSU trả lời được `connected(u, v)`, nhưng không trả về chuỗi đỉnh trên một đường đi từ `u` tới `v`. Muốn lấy đường đi, cần lưu đồ thị bằng danh sách kề và chạy BFS/DFS hoặc dùng cấu trúc khác.

### 10.4. Không phù hợp: chu trình có hướng

Trong đồ thị có hướng, việc hai đỉnh cùng thành phần liên thông yếu không cho biết có đường đi theo đúng chiều từ `u` tới `v` hoặc ngược lại. Phát hiện chu trình có hướng thường dùng DFS với trạng thái màu, topological sorting hoặc thuật toán SCC.

Không nên áp dụng điều kiện `find(u) == find(v)` để kết luận chu trình có hướng.

## 11. Độ phức tạp thời gian và bộ nhớ

Gọi `n` là số đỉnh, `m` là số cạnh được xử lý, `q` là số truy vấn liên thông và `α(n)` là hàm Ackermann nghịch đảo.

Với path compression và union by size/rank:

| Thao tác | Độ phức tạp khấu hao |
|---|---:|
| Khởi tạo DSU | O(n) |
| `find(x)` | O(α(n)) |
| `union(a,b)` | O(α(n)) |
| `connected(a,b)` | O(α(n)) |
| Thêm một cạnh và phát hiện chu trình | O(α(n)) |
| Xử lý m cạnh | O(m α(n)) |
| Xử lý m cạnh và q truy vấn | O((m+q) α(n)) |
| Bộ nhớ DSU | O(n) |

### 11.1. So sánh với duyệt đồ thị

Nếu sau mỗi cạnh lại chạy BFS/DFS để xác định thành phần, tổng chi phí có thể rất lớn. Với DSU, mỗi cạnh chỉ cần hai lần find và tối đa một lần nối root.

Tuy nhiên, nếu chỉ cần phân tích một đồ thị tĩnh duy nhất và muốn lấy danh sách thành phần hoặc đường đi, một lần BFS/DFS O(n+m) có thể đơn giản hơn. DSU nổi bật ở tình huống **nhiều cập nhật thêm cạnh và nhiều truy vấn liên thông xen kẽ**.

### 11.2. Vì sao tổng thời gian gần tuyến tính?

Xử lý `m` cạnh gọi một số hằng lần thao tác find/union cho mỗi cạnh. Với hai heuristic:

- Path compression làm ngắn các đường đi đã được truy vấn.
- Union by size/rank hạn chế việc tạo cây cao ngay từ đầu.

Phân tích chuẩn cho tổng chi phí O(m α(n)) sau khởi tạo O(n). Vì α(n) tăng rất chậm, tổng thời gian thực tế gần O(n+m).

Đây là **cận khấu hao cho cả chuỗi thao tác**, không phải khẳng định mọi lời gọi `find` riêng lẻ luôn chạy trong thời gian hằng số.

## 12. Các biến thể triển khai và lựa chọn đại diện

### 12.1. Dùng rank thay size

Nếu dùng rank, khởi tạo `rank[x] = 0`. Khi hai root có rank bằng nhau, chọn một root làm cha và tăng rank của nó.

Đoạn code là phương thức thay thế `union` trong một lớp DSU dùng rank thay cho mảng size; cần khởi tạo `self.rank = [0] * n` trong `__init__`.

~~~python
def union_by_rank(self, a, b):
    ra = self.find(a)
    rb = self.find(b)

    if ra == rb:
        return False

    if self.rank[ra] < self.rank[rb]:
        ra, rb = rb, ra

    self.parent[rb] = ra

    if self.rank[ra] == self.rank[rb]:
        self.rank[ra] += 1

    self.components -= 1
    return True
~~~

Không được so sánh rank của node không phải root để chọn cha. Chỉ rank tại hai root hiện tại có ý nghĩa trong quyết định union.

### 12.2. Ép đại diện theo nhãn nhỏ nhất

Một số bài toán muốn đại diện luôn là đỉnh có nhãn nhỏ nhất trong nhóm. Khi đó có thể lưu `minimum[root]` riêng:

Đây là phần mở rộng cho lớp ở mục 6: thêm `self.minimum = list(range(n))` trong `__init__`, rồi dùng các phương thức sau.


~~~python
def union_with_minimum(self, a, b):
    ra = self.find(a)
    rb = self.find(b)

    if ra == rb:
        return False

    # Vẫn chọn root theo size để giữ cây thấp.
    if self.size[ra] < self.size[rb]:
        ra, rb = rb, ra

    self.parent[rb] = ra
    self.size[ra] += self.size[rb]
    self.minimum[ra] = min(self.minimum[ra], self.minimum[rb])
    self.components -= 1
    return True

def component_minimum(self, x):
    return self.minimum[self.find(x)]
~~~

Ta không cần ép root vật lý thành nhãn nhỏ nhất. Tách **đại diện cấu trúc** khỏi **metadata nghiệp vụ** giúp vừa giữ hiệu năng union by size vừa trả được nhãn nhỏ nhất của thành phần.

## 13. Những lỗi thường gặp

1. **Nối trực tiếp `parent[a] = b` mà không tìm root.** Có thể tạo cây DSU sai hoặc không hợp nhất đúng hai tập.
2. **Không kiểm tra hai root đã giống nhau.** Có thể tăng size hoặc giảm component count dù phân hoạch không đổi.
3. **Quên giảm `components` khi union thành công.** Bộ đếm không còn phản ánh số thành phần.
4. **Giảm `components` cả khi union thất bại.** Số thành phần bị nhỏ hơn thực tế.
5. **Cập nhật size ở node không phải root.** Kích thước tập hợp phải được lưu và đọc tại root.
6. **Dùng union không có size/rank.** Cây có thể cao và find chậm hơn.
7. **Nhầm parent của DSU với cạnh đồ thị.** Parent pointer là liên kết đại diện, không phải nhất thiết là cạnh gốc.
8. **Kết luận đồ thị có chu trình chỉ từ số thành phần.** Cần biết cạnh đang thêm có union thành công hay không; component count riêng lẻ không chỉ ra cạnh nào khép chu trình.
9. **Dùng DSU cho đồ thị có hướng.** Tiêu chí hai đỉnh cùng tập không phát hiện chu trình có hướng.
10. **Bỏ qua self-loop hoặc cạnh song song mà không xác định quy ước.** Chúng có thể được xem là chu trình trong multigraph.
11. **Cho rằng DSU trả về đường đi giữa hai đỉnh.** DSU chỉ trả lời quan hệ cùng tập hợp.
12. **Cố xóa một cạnh bằng cách sửa `parent` tùy ý.** DSU không lưu đủ thông tin để tách một thành phần đúng cách.
13. **Coi mỗi `find` là O(1) chính xác.** Cận lý thuyết là O(α(n)) khấu hao khi kết hợp hai heuristic.
14. **Đọc `size[x]` khi `x` không phải root.** Phải lấy `size[find(x)]`.
15. **Quên kiểm tra chỉ số đỉnh.** Chỉ số âm trong Python có thể trỏ tới phần tử cuối mảng nếu không kiểm tra trước.
16. **Giả định đại diện luôn là đỉnh nhỏ nhất.** Root do union by size/rank quyết định; nếu cần nhãn nhỏ nhất, lưu metadata riêng.

## 14. Tự kiểm tra

**Câu 1.** DSU duy trì thông tin gì?

**Đáp án:** Một phân hoạch các phần tử thành những tập hợp rời nhau, thường biểu diễn bằng một rừng cây đại diện.

**Câu 2.** `find(x)` trả về gì?

**Đáp án:** Root đại diện của tập hợp chứa `x`.

**Câu 3.** `union(a,b)` trả `False` trong trường hợp nào?

**Đáp án:** Khi `a` và `b` đã có cùng đại diện, nghĩa là chúng thuộc cùng tập hợp.

**Câu 4.** Path compression làm gì?

**Đáp án:** Khi tìm root, nó cập nhật các nút trên đường đi để trỏ trực tiếp tới root, giúp những lần find sau nhanh hơn.

**Câu 5.** Union by size chọn root nào làm cha?

**Đáp án:** Root có tập hợp lớn hơn; nếu bằng nhau có thể chọn một root theo quy ước rồi cộng size.

**Câu 6.** Vì sao union thành công làm số thành phần giảm một?

**Đáp án:** Hai tập rời nhau được thay bằng một tập hợp chứa cả hai, nên tổng số nhóm giảm đúng một.

**Câu 7.** Khi thêm cạnh vô hướng `(u,v)`, điều kiện nào cho biết cạnh tạo chu trình?

**Đáp án:** `find(u) == find(v)` trước khi thêm cạnh, vì đã có đường đi giữa hai đầu.

**Câu 8.** Nếu hai đầu cạnh thuộc hai thành phần khác nhau thì điều gì xảy ra?

**Đáp án:** Cạnh nối hai thành phần thành một thành phần; nó không tạo chu trình và `union` trả `True`.

**Câu 9.** Self-loop `(u,u)` được xử lý thế nào?

**Đáp án:** Hai đầu luôn cùng tập hợp nên union trả `False`; trong multigraph có self-loop, cạnh đó tạo chu trình độ dài 1.

**Câu 10.** Cạnh song song được diễn giải thế nào?

**Đáp án:** Trong multigraph, cạnh song song thứ hai nối hai đỉnh đã liên thông và tạo chu trình độ dài 2. Trong simple graph, phải khử hoặc bỏ qua cạnh trùng theo quy ước đầu vào.

**Câu 11.** Vì sao DSU tiêu chuẩn không hỗ trợ xóa cạnh tùy ý?

**Đáp án:** DSU chỉ hợp nhất tập hợp; nó không lưu đầy đủ cấu trúc cạnh để biết một thành phần có bị chia sau khi xóa hay không.

**Câu 12.** Độ phức tạp khấu hao của find/union với path compression và union by size là bao nhiêu?

**Đáp án:** O(α(n)), trong đó α là hàm Ackermann nghịch đảo.

**Câu 13.** DSU có trả được đường đi cụ thể giữa hai đỉnh không?

**Đáp án:** Không. Nó chỉ xác định hai đỉnh có cùng thành phần; cần BFS/DFS trên danh sách kề để truy vết đường đi.

**Câu 14.** Nếu cần trả về nhãn nhỏ nhất trong thành phần, có phải ép root luôn là nhãn nhỏ nhất không?

**Đáp án:** Không. Có thể giữ root theo union by size và lưu `minimum[root]` như metadata riêng.

## Ghi nhớ

- DSU/Union–Find duy trì phân hoạch các đỉnh thành những tập hợp rời nhau.
- `find(x)` trả về đại diện; `union(a,b)` hợp nhất hai tập nếu chúng khác nhau.
- Path compression nén đường đi về root; union by size/rank hạn chế chiều cao cây.
- Khi thêm cạnh vô hướng `(u,v)`, nếu hai đầu đã cùng đại diện thì cạnh mới khép kín chu trình; nếu khác đại diện thì nó nối hai thành phần.
- Mỗi union thành công làm số thành phần giảm đúng một; có thể duy trì `components` mà không duyệt lại đồ thị.
- Self-loop và cạnh song song cần được diễn giải theo quy ước simple graph hay multigraph.
- Với path compression và union by size/rank, chuỗi thao tác có thời gian O(m α(n)) và bộ nhớ O(n).
- DSU tiêu chuẩn phù hợp với cập nhật thêm cạnh tăng dần; nó không trực tiếp hỗ trợ xóa cạnh, truy vết đường đi hoặc phát hiện chu trình có hướng.
