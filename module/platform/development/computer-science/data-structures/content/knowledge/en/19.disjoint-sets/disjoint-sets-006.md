# Nén đường đi, chia đôi đường đi và cập nhật cha

**Disjoint Set Union (DSU)**, còn gọi là **Union–Find**, quản lý nhiều tập hợp rời nhau. Mỗi phần tử thuộc đúng một tập; ta cần tìm đại diện của tập chứa phần tử đó và hợp nhất hai tập khi cần. DSU biểu diễn các tập bằng một **rừng cây**: mỗi nút trỏ tới cha, còn gốc tự làm cha và đại diện cho cả tập. Khi gọi `find`, ta có thể cập nhật các con trỏ cha trên đường đi để những lần tìm sau nhanh hơn. Kỹ thuật này gọi là **nén đường đi** (*path compression*); các biến thể **path splitting** và **path halving** cũng rút ngắn đường đi bằng cách cập nhật cha ngay trong lúc duyệt.

Bài thuộc chương **Tập hợp rời nhau** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Ta sẽ xây dựng bất biến của rừng DSU, lần theo từng thay đổi của mảng `parent`, cài đặt ba chiến lược tìm đại diện, kết hợp với union by size/rank, chứng minh vì sao các cập nhật vẫn giữ nguyên thành phần liên thông và phân tích độ phức tạp khấu hao. Trọng tâm là hiểu **khi nào được đổi `parent[x]`, nó phải trỏ tới ai và vì sao việc đó không làm thay đổi tập mà x thuộc về**.

## 1. DSU giải quyết bài toán nào?

Giả sử có n phần tử và ban đầu mỗi phần tử đứng trong một tập riêng. Hệ thống cần thực hiện hai thao tác chính:

- **Find(x):** tìm đại diện của tập chứa x.
- **Union(a, b):** hợp nhất tập chứa a và tập chứa b.

Ví dụ, một mạng lưới có các máy tính và các kết nối được thêm dần. Ta muốn biết hai máy có đang thuộc cùng một thành phần liên thông hay không. DSU có thể trả lời bằng cách so sánh đại diện của chúng.

Các ứng dụng thường gặp:

- Theo dõi các thành phần liên thông khi thêm cạnh vào đồ thị.
- Phát hiện một cạnh có nối hai thành phần đã liên thông hay không.
- Gom nhóm tài khoản, thiết bị hoặc đối tượng tương đương.
- Giải bài toán Kruskal để xây dựng cây khung nhỏ nhất.
- Theo dõi các nhóm được hợp nhất theo thời gian.

DSU hỗ trợ hợp nhất hiệu quả, nhưng không được thiết kế để tách một tập thành hai tập. Khi một phép union đã diễn ra, cấu trúc chuẩn không lưu đủ thông tin để hoàn tác tùy ý.

## 2. Biểu diễn mỗi tập bằng một cây

Mỗi tập là một cây có gốc. Mỗi nút lưu chỉ số cha trong mảng `parent`:

~~~text
Tập A:                 Tập B:

       0                     4
      / \                   /
     1   2                 5
    /
   3

parent[0] = 0           parent[4] = 4
parent[1] = 0           parent[5] = 4
parent[2] = 0
parent[3] = 1
~~~

Gốc là đại diện của tập. Quy ước quan trọng:

\[
parent[root]=root.
\]

Một phần tử x tìm đại diện bằng cách đi theo chuỗi cha:

\[
x,\ parent[x],\ parent[parent[x]],\ldots,root.
\]

Ta dừng khi `parent[x] == x`. Gốc tự trỏ về chính nó, vì vậy không cần dùng `None` để đánh dấu gốc.

## 3. Các bất biến của rừng DSU

Một DSU hợp lệ duy trì các tính chất sau:

1. Mỗi phần tử có đúng một con trỏ cha hợp lệ.
2. Mỗi nút thuộc cùng một thành phần với cha của nó.
3. Mỗi thành phần là một cây có đúng một gốc.
4. Gốc là nút duy nhất trong cây thỏa `parent[root] == root`.
5. Đi theo con trỏ cha từ bất kỳ nút nào cuối cùng cũng tới gốc; không có chu trình gồm nhiều nút.
6. Hai phần tử thuộc cùng tập khi và chỉ khi chúng có cùng gốc đại diện.

Path compression, splitting và halving chỉ thay đổi **cách nối các nút trong cùng một cây**. Chúng không chuyển nút sang cây khác và không thay đổi gốc đại diện. Vì vậy chúng không thay đổi quan hệ phân hoạch giữa các phần tử.

**Phân biệt hai loại cập nhật:** `union` thay đổi phân hoạch bằng cách nối hai gốc; `find` với nén đường đi chỉ thay đổi hình dạng cây bên trong một tập đã tồn tại.

## 4. Find cơ bản: đi cha cho tới gốc

Trước khi tối ưu, `find` chỉ đọc các con trỏ cha:

~~~python
def find_basic(parent, x):
    while parent[x] != x:
        x = parent[x]
    return x
~~~

Ví dụ:

~~~text
parent = [1, 2, 3, 3]

0 -> 1 -> 2 -> 3
               ^
               root
~~~

`find_basic(parent, 0)` đi qua 0, 1, 2 rồi trả về 3. Hàm không thay đổi mảng `parent`.

Nếu cây có chiều cao h, một lần find tốn O(h). Nếu union nối gốc tùy ý mà không cân bằng, cây có thể thành một dây dài n nút và find tốn O(n).

## 5. Nén đường đi đầy đủ (full path compression)

**Path compression** cập nhật mọi nút trên đường tìm về để chúng trỏ thẳng tới gốc. Sau khi gọi `find(x)`, đường đi từ x đã được làm phẳng:

~~~text
Trước:

0 -> 1 -> 2 -> 3
               ^
              root

Sau find(0):

0 --------\
1 ---------+--> 3
2 --------/
~~~

Với ví dụ `parent = [1, 2, 3, 3]`, sau `find(0)`:

~~~text
parent = [3, 3, 3, 3]
~~~

Mọi nút trên đường đi ban đầu giờ trỏ trực tiếp tới 3. Các phần tử khác trong cây nhưng không nằm trên đường đi có thể chưa được cập nhật.

## 6. Path compression bằng đệ quy

Mã đệ quy thể hiện định nghĩa trực tiếp:

~~~python
def find_compress_recursive(parent, x):
    if parent[x] != x:
        parent[x] = find_compress_recursive(parent, parent[x])
    return parent[x]


parent = [1, 2, 3, 3]
root = find_compress_recursive(parent, 0)

assert root == 3
assert parent == [3, 3, 3, 3]
~~~

Giải thích dòng cập nhật:

`parent[x] = find_compress_recursive(parent, parent[x])`

1. Gọi đệ quy trên cha hiện tại của x.
2. Lời gọi đệ quy tìm được gốc và nén phần còn lại của đường đi.
3. Gán cha trực tiếp của x bằng gốc vừa tìm.
4. Trả về gốc.

Khi lời gọi đệ quy quay ngược trở lại, từng nút trên stack đều được nối thẳng về cùng một root.

**Điểm cần lưu ý:** cách đệ quy dùng O(h) call stack cho một đường đi dài h. Nếu cấu trúc có thể chứa cây rất sâu hoặc không có union by size/rank, phiên bản lặp tránh giới hạn độ sâu đệ quy của ngôn ngữ.

## 7. Full compression bằng hai lượt lặp

Ta có thể đạt kết quả giống đệ quy mà không dùng call stack:

**Lượt 1:** đi theo cha để tìm root.

**Lượt 2:** đi lại đường cũ, đặt cha của từng nút bằng root.

~~~python
def find_compress_iterative(parent, x):
    root = x

    # Lượt 1: tìm gốc.
    while parent[root] != root:
        root = parent[root]

    # Lượt 2: nén mọi nút trên đường về gốc.
    while parent[x] != x:
        next_node = parent[x]
        parent[x] = root
        x = next_node

    return root


parent = [1, 2, 3, 3]
assert find_compress_iterative(parent, 0) == 3
assert parent == [3, 3, 3, 3]
~~~

Biến `next_node` phải được lưu **trước khi** thay `parent[x]`. Nếu ghi `parent[x] = root` rồi mới lấy `parent[x]` để đi tiếp, ta đã mất liên kết tới nút tiếp theo trên đường cũ và có thể dừng quá sớm.

Hai lượt lặp dùng O(1) bộ nhớ phụ và cập nhật mọi nút trên đường đi. Đây là lựa chọn tốt khi muốn full compression nhưng không muốn dùng đệ quy.

## 8. Path splitting: cập nhật cha thành ông

**Path splitting** cập nhật cha của mỗi nút đang đi qua thành **ông hiện tại** (grandparent), rồi tiếp tục duyệt từ cha cũ. Như vậy, mỗi nút trên đường đi được xử lý một lần:

~~~text
parent[x] = parent[parent[x]]
x = cha cũ của x
~~~

Mã:

~~~python
def find_path_splitting(parent, x):
    while parent[x] != x:
        old_parent = parent[x]
        parent[x] = parent[old_parent]
        x = old_parent
    return x


parent = [1, 2, 3, 3]
assert find_path_splitting(parent, 0) == 3
assert parent == [2, 3, 3, 3]
~~~

Với đường `0 → 1 → 2 → 3`:

1. Đang ở 0: cha cũ là 1, ông là 2. Cập nhật `parent[0] = 2`, rồi đi tiếp từ 1.
2. Đang ở 1: cha cũ là 2, ông là 3. Cập nhật `parent[1] = 3`, rồi đi tiếp từ 2.
3. Đang ở 2: cha là 3 và ông cũng là 3. Gán `parent[2] = 3`, rồi đi tới 3.
4. Ở 3 là root, kết thúc.

Kết quả:

~~~text
0 -> 2 -> 3
1 ------> 3
2 ------> 3
~~~

Nút 0 không nhất thiết trỏ thẳng tới root sau một lần splitting. Tuy nhiên đường đi của nó đã ngắn hơn; những lần find tiếp theo tiếp tục rút ngắn.

## 9. Path halving: cập nhật và nhảy qua một tầng

**Path halving** cũng nối nút đang xét với ông, nhưng sau khi cập nhật, nó chuyển biến hiện tại tới **cha mới** (tức ông cũ). Vì vậy nó thường cập nhật khoảng một nửa số nút trên đường đi:

~~~python
def find_path_halving(parent, x):
    while parent[x] != x:
        parent[x] = parent[parent[x]]
        x = parent[x]
    return x


parent = [1, 2, 3, 3]
assert find_path_halving(parent, 0) == 3
assert parent == [2, 2, 3, 3]
~~~

Theo đường `0 → 1 → 2 → 3`:

1. Ở 0: cập nhật `parent[0] = 2`; chuyển x từ 0 sang 2.
2. Ở 2: cập nhật `parent[2] = 3`; chuyển x sang 3.
3. Ở 3 là root, kết thúc.

Nút 1 không được cập nhật trong lượt này và vẫn trỏ tới 2. Tuy nhiên, cả 0 và 1 giờ đều cách root ít tầng hơn so với ban đầu.

**Điểm phân biệt:** splitting tiếp tục từ cha cũ; halving tiếp tục từ cha mới sau khi bỏ qua một tầng. Hai vòng lặp trông gần giống nhau nhưng thay đổi những nút khác nhau.

## 10. So sánh ba cách cập nhật cha

Với cùng một đường ban đầu:

~~~text
0 -> 1 -> 2 -> 3(root)
~~~

Kết quả sau một lần `find(0)`:

| Chiến lược | Mảng parent sau find | Cách tiếp tục |
| --- | --- | --- |
| Full compression | `[3, 3, 3, 3]` | Nén toàn bộ đường về root |
| Path splitting | `[2, 3, 3, 3]` | Đi tiếp từ cha cũ |
| Path halving | `[2, 2, 3, 3]` | Đi tiếp từ cha mới (ông cũ) |

Các chiến lược đều trả về root 3 và giữ nguyên tập hợp. Chúng khác nhau ở số con trỏ được cập nhật trong một lần find và hình dạng cây sau lần gọi đó.

| Tiêu chí | Full compression | Splitting | Halving |
| --- | --- | --- | --- |
| Nút được cập nhật | Mọi nút trên đường | Mọi nút được duyệt | Thường khoảng mỗi nút thứ hai |
| Số lượt duyệt đường | Hai lượt với bản lặp; một lượt đệ quy | Một lượt | Một lượt, nhảy hai tầng |
| Kết quả sau một lần find | Các nút trên đường trỏ thẳng root | Đường được rút ngắn từng bước | Đường được rút ngắn từng bước |
| Bộ nhớ phụ | O(1) với bản lặp; O(h) call stack với đệ quy | O(1) | O(1) |
| Bảo đảm với union by size/rank | Amortized gần hằng số | Amortized gần hằng số | Amortized gần hằng số |

Trong thực tế, splitting và halving thường được chọn vì chỉ cần một lượt duyệt lặp, còn full compression có thể làm đường sau find phẳng hoàn toàn. Hiệu năng thực tế còn phụ thuộc cache, số lần ghi mảng và môi trường chạy.

## 11. Vì sao thay cha bằng tổ tiên vẫn đúng?

Giả sử x đang trỏ tới cha p, và p trỏ tới ông g:

~~~text
    x
    |
    v
    p
    |
    v
    g
    |
    v
   ...
    |
   root
~~~

Vì x, p và g nằm trên cùng một đường cha, chúng thuộc **cùng một thành phần**. Thay `parent[x] = p` bằng `parent[x] = g` chỉ bỏ qua một nút trung gian. x vẫn tới cùng root và không thể sang thành phần khác.

Một cập nhật hợp lệ cần thỏa:

- Đích mới là một tổ tiên của x trong cây trước cập nhật.
- Đường từ đích mới vẫn dẫn tới root cũ.
- Không thay con trỏ cha của root.
- Không tạo cạnh ngược từ tổ tiên xuống hậu duệ.

Full compression, splitting và halving đều chỉ nối tới root hoặc ông là tổ tiên. Vì thế chúng không tạo chu trình và không thay đổi đại diện.

**Không được gán cha tùy ý.** Nếu `parent[x]` được đặt thành một nút thuộc cây khác, DSU sẽ hợp nhất hai tập một cách sai lệch dù không có thao tác union.

## 12. Union by size: giữ cây thấp ngay từ đầu

Path compression làm cây thấp dần khi find được gọi. Ta còn có thể tránh tạo cây cao bằng cách luôn nối cây nhỏ vào cây lớn. Đây là **union by size**:

1. Tìm root của a và b.
2. Nếu hai root giống nhau, hai phần tử đã cùng tập; không làm gì.
3. So sánh kích thước hai cây.
4. Đặt root của cây nhỏ làm con của root cây lớn.
5. Cộng kích thước vào root mới.

~~~text
Cây A có 2 nút:          Cây B có 4 nút:

      rA                       rB
      |                      / | \
      a                     b  c  d

Union(A, B):

             rB
           / | \
          b  c  d
         /
       rA
       |
       a
~~~

Ta nối rA dưới rB vì cây B lớn hơn. Root rB vẫn là đại diện; kích thước mới là 6.

Nếu luôn nối cây nhỏ vào cây lớn, chiều cao trước khi nén không vượt O(log n). Lý do: mỗi lần một nút tăng thêm một tầng, kích thước cây chứa nó ít nhất tăng gấp đôi.

## 13. Union by rank: dùng hạng thay cho kích thước

**Union by rank** lưu một ước lượng giới hạn chiều cao cho mỗi root:

- Nếu rank hai root khác nhau, nối root rank thấp vào root rank cao.
- Nếu rank bằng nhau, chọn một root làm cha và tăng rank của root đó lên 1.

~~~python
def union_by_rank(parent, rank, root_a, root_b):
    if root_a == root_b:
        return root_a

    if rank[root_a] < rank[root_b]:
        parent[root_a] = root_b
        return root_b

    if rank[root_a] > rank[root_b]:
        parent[root_b] = root_a
        return root_a

    parent[root_b] = root_a
    rank[root_a] += 1
    return root_a
~~~

Rank **không còn là chiều cao thực tế chính xác** sau khi path compression làm phẳng cây. Nó là metadata dùng để quyết định hướng nối; giá trị rank chỉ tăng trong trường hợp hai root có rank bằng nhau.

Union by size và union by rank là hai chiến lược thay thế nhau phổ biến. Không cần dùng đồng thời cả hai, dù một triển khai có thể lưu thêm metadata cho mục đích khác.

## 14. Cài đặt DSU hoàn chỉnh với union by size

Lớp sau cung cấp ba biến thể find để có thể so sánh. `union` dùng full compression; các phương thức find khác vẫn có thể được gọi độc lập để quan sát cập nhật cha.

~~~python
class DisjointSet:
    def __init__(self, n):
        if n < 0:
            raise ValueError("Số phần tử không được âm")
        self.parent = list(range(n))
        self.size = [1] * n

    def _check(self, x):
        if x < 0 or x >= len(self.parent):
            raise IndexError("Phần tử nằm ngoài miền DSU")

    def find_basic(self, x):
        self._check(x)
        while self.parent[x] != x:
            x = self.parent[x]
        return x

    def find_compress(self, x):
        self._check(x)
        if self.parent[x] != x:
            self.parent[x] = self.find_compress(self.parent[x])
        return self.parent[x]

    def find_compress_iterative(self, x):
        self._check(x)
        root = x
        while self.parent[root] != root:
            root = self.parent[root]

        while self.parent[x] != x:
            next_node = self.parent[x]
            self.parent[x] = root
            x = next_node
        return root

    def find_splitting(self, x):
        self._check(x)
        while self.parent[x] != x:
            old_parent = self.parent[x]
            self.parent[x] = self.parent[old_parent]
            x = old_parent
        return x

    def find_halving(self, x):
        self._check(x)
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a, b):
        root_a = self.find_compress(a)
        root_b = self.find_compress(b)

        if root_a == root_b:
            return False

        if self.size[root_a] < self.size[root_b]:
            root_a, root_b = root_b, root_a

        self.parent[root_b] = root_a
        self.size[root_a] += self.size[root_b]
        return True

    def connected(self, a, b):
        return self.find_compress(a) == self.find_compress(b)

    def component_size(self, x):
        root = self.find_compress(x)
        return self.size[root]


dsu = DisjointSet(6)
assert dsu.union(0, 1)
assert dsu.union(1, 2)
assert dsu.union(3, 4)
assert dsu.connected(0, 2)
assert not dsu.connected(0, 4)
assert dsu.component_size(1) == 3
assert not dsu.union(0, 2)  # Đã cùng thành phần.
~~~

`size[root]` chỉ có ý nghĩa chính xác tại root. Sau khi một root bị nối vào root khác, không cần cập nhật size của nút không còn là root; `component_size(x)` luôn tìm root trước khi đọc size.

## 15. Quan sát ba chiến lược trên cùng một cây

Để so sánh công bằng, tạo ba mảng parent giống nhau:

~~~python
initial = [1, 2, 3, 3]

parent_full = initial.copy()
parent_split = initial.copy()
parent_half = initial.copy()

root_full = find_compress_iterative(parent_full, 0)
root_split = find_path_splitting(parent_split, 0)
root_half = find_path_halving(parent_half, 0)

assert root_full == root_split == root_half == 3
assert parent_full == [3, 3, 3, 3]
assert parent_split == [2, 3, 3, 3]
assert parent_half == [2, 2, 3, 3]
~~~

Kết quả cho thấy cả ba đều trả về cùng root. Mảng parent khác nhau vì chiến lược cập nhật khác nhau, nhưng mỗi mảng vẫn mô tả cùng một tập hợp.

Nếu tiếp tục gọi find cho 0, các đường sẽ ngày càng ngắn. Với full compression, 0 đã trỏ thẳng tới root sau lần đầu; với splitting/halving, một lần gọi sau có thể rút ngắn thêm các nút chưa được cập nhật.

## 16. Kết hợp find và union trong bài toán thành phần liên thông

Cho đồ thị vô hướng với n đỉnh, mỗi cạnh (u, v) cho biết hai đỉnh được nối với nhau. Ta khởi tạo DSU với n tập đơn và hợp nhất hai đầu mỗi cạnh:

~~~python
def connected_components_dsu(n, edges):
    dsu = DisjointSet(n)
    for u, v in edges:
        dsu.union(u, v)

    groups = {}
    for vertex in range(n):
        root = dsu.find_compress(vertex)
        groups.setdefault(root, []).append(vertex)

    return list(groups.values())


edges = [(0, 1), (1, 2), (3, 4)]
groups = connected_components_dsu(6, edges)
assert sorted(sorted(group) for group in groups) == [
    [0, 1, 2], [3, 4], [5]
]
~~~

Mỗi cạnh thực hiện một union. Sau khi xử lý cạnh, các đỉnh có cùng root thuộc cùng thành phần liên thông. Duyệt toàn bộ đỉnh và gom theo root tạo ra danh sách thành phần.

Path compression làm cho những lần tìm root lặp lại nhanh hơn. Tuy nhiên, DSU chỉ quản lý **quan hệ liên thông**, không lưu đường đi cụ thể giữa hai đỉnh. Nếu cần khôi phục một đường đi trong đồ thị, cần cấu trúc lưu cạnh/cha của thuật toán đồ thị riêng.

## 17. Độ phức tạp: vì sao gần như hằng số?

Đặt:

- n là số phần tử.
- m là số thao tác find/union sau khi khởi tạo.
- h là chiều cao hiện tại của một cây DSU.
- \(\alpha(n)\) là hàm Ackermann nghịch đảo, tăng cực kỳ chậm.

| Cấu hình | Chi phí find |
| --- | --- |
| Không cân bằng, không nén | O(h), có thể O(n) |
| Union by size/rank, không nén | O(log n) worst-case |
| Path compression cùng union by size/rank | O(α(n)) khấu hao |
| Path splitting/halving cùng union by size/rank | O(α(n)) khấu hao |

Với union by size/rank kết hợp một trong các kỹ thuật nén đường đi, tổng chi phí cho một chuỗi thao tác là:

\[
O((n+m)\alpha(n)).
\]

Trong thực tế, \(\alpha(n)\) rất nhỏ với mọi kích thước dữ liệu có thể gặp, nên các thao tác thường được xem là gần O(1) khấu hao.

**Khấu hao không có nghĩa mọi lần find đều mất O(1).** Một lần đầu tiên trên đường dài vẫn có thể đi qua nhiều cha; chi phí thấp là trung bình trên cả chuỗi thao tác nhờ các lần tìm trước đã làm cây phẳng hơn.

## 18. Khi nào nên chọn compression, splitting hay halving?

Ba kỹ thuật đều có cùng mục tiêu rút ngắn đường đi. Lựa chọn phụ thuộc cách cài đặt và môi trường:

- **Full compression đệ quy:** ngắn, dễ đọc, diễn đạt trực tiếp; call stack tăng theo chiều cao đường đi.
- **Full compression hai lượt:** không đệ quy, nén mọi nút trên đường về root; phải duyệt đường hai lần.
- **Path splitting:** một lượt, cập nhật cha cho mọi nút được đi qua; tiếp tục theo cha cũ.
- **Path halving:** một lượt, cập nhật và nhảy qua một tầng; thường thực hiện ít lần ghi hơn splitting.

Nếu cần giải thích đơn giản trong bài học, full compression dễ minh họa nhất. Nếu triển khai DSU hiệu năng cao, splitting hoặc halving là những lựa chọn phổ biến. Không có quy tắc rằng một biến thể luôn nhanh nhất trên mọi máy và mọi phân phối thao tác; hãy benchmark nếu hiệu năng thực tế là yếu tố quyết định.

## 19. Lỗi thường gặp và cách kiểm tra

### Các lỗi thường gặp

| Lỗi | Hậu quả | Cách tránh |
| --- | --- | --- |
| Dừng find khi `parent[x]` khác root nhưng không kiểm tra gốc | Có thể trả về nút trung gian | Lặp tới khi `parent[x] == x` |
| Nén cha trước khi lưu cha cũ | Mất đường đi để tiếp tục lượt cập nhật | Lưu `next_node` hoặc `old_parent` trước |
| Nhầm splitting với halving | Cập nhật sai tập nút hoặc vòng lặp đi sai | Splitting đi cha cũ; halving đi cha mới |
| Gán parent tới một nút tùy ý | Có thể hợp nhất nhầm hai tập hoặc tạo chu trình | Chỉ nối tới tổ tiên trong cùng cây |
| Thay parent của root | Làm mất điều kiện root tự làm cha | Root luôn giữ `parent[root] == root` |
| Cập nhật size tại nút không phải root rồi đọc nó | Trả kích thước thành phần sai | Chỉ đọc size sau khi tìm root |
| Dùng compression nhưng union nối root tùy ý | Cây có thể vẫn rất sâu trước lần find | Kết hợp union by size/rank |
| Cho rằng rank là chiều cao thực sau compression | Dùng metadata sai trong union | Rank là giới hạn/ước lượng, không giảm sau nén |
| Dùng DSU để tách tập | Không thể khôi phục quan hệ trước union | Chọn cấu trúc khác nếu cần delete/rollback |
| Cho rằng DSU lưu đường đi đồ thị | Không truy xuất được các cạnh trên đường | Lưu adjacency/parent của thuật toán riêng |
| Không kiểm tra chỉ số phần tử | Truy cập mảng ngoài phạm vi | Xác thực miền chỉ số ở API |

### Checklist kiểm tra

Sau một chuỗi union/find:

1. Mọi `parent[x]` đều là chỉ số hợp lệ.
2. Mọi root tự trỏ về chính nó.
3. Đi theo parent từ mỗi phần tử đều kết thúc ở một root.
4. Find trước và sau compression trả cùng root.
5. Compression/splitting/halving không làm thay đổi kết quả `connected(a, b)`.
6. Union hai phần tử cùng tập không làm thay đổi số thành phần.
7. Union hai tập khác nhau làm số thành phần giảm đúng một.
8. `size[root]` bằng số phần tử thực tế của thành phần nếu triển khai duy trì size.

## 20. Quy trình áp dụng và câu hỏi tự kiểm tra

Khi triển khai DSU:

1. **Khởi tạo:** mỗi phần tử là root của tập riêng, `parent[x] = x`.
2. **Tìm đại diện:** đi theo parent tới root.
3. **Chọn chiến lược find:** full compression, splitting hoặc halving.
4. **Cập nhật cha an toàn:** chỉ nối một nút tới root/tổ tiên cùng cây; lưu cha cũ trước khi ghi đè.
5. **Hợp nhất:** tìm hai root; nếu khác nhau, nối cây nhỏ vào cây lớn hoặc dùng rank.
6. **Duy trì metadata:** size chỉ đọc tại root; rank tăng khi hai root có rank bằng nhau.
7. **Kiểm tra:** xác nhận các lần find trước/sau nén trả cùng đại diện và quan hệ connected không đổi.
8. **Phân tích chuỗi thao tác:** dùng O(α(n)) khấu hao khi kết hợp nén đường đi với union by size/rank.

### Câu hỏi tự kiểm tra

1. Vì sao DSU được biểu diễn bằng một rừng cây thay vì một cây duy nhất?
2. Điều kiện nào nhận biết root trong mảng parent?
3. Find cơ bản có thể tốn O(n) trong trường hợp nào?
4. Full path compression cập nhật những nút nào?
5. Vì sao bản đệ quy cần gán `parent[x]` sau khi lời gọi find trên cha trả về?
6. Bản full compression hai lượt cần lưu biến nào để không mất đường cũ?
7. Path splitting khác path halving ở câu lệnh cập nhật và bước tiến của x ra sao?
8. Với đường 0 → 1 → 2 → 3, mảng parent thay đổi thế nào sau mỗi biến thể?
9. Vì sao nối x tới ông vẫn giữ nguyên thành phần của x?
10. Union by size bảo đảm chiều cao O(log n) bằng lập luận kích thước tăng gấp đôi như thế nào?
11. Rank có còn là chiều cao thực của cây sau path compression không?
12. Vì sao cần kết hợp union by size/rank với nén đường đi để có O(α(n)) khấu hao?
13. Tại sao một lần find riêng lẻ vẫn có thể phải đi qua nhiều nút?
14. DSU có thể hỗ trợ tách một tập sau union không? Vì sao?
15. Vì sao DSU trả lời được hai đỉnh có cùng thành phần nhưng không khôi phục đường đi cụ thể giữa chúng?

**Ghi nhớ:** DSU biểu diễn mỗi tập bằng một cây, trong đó **root tự làm cha và là đại diện**. Full path compression nối mọi nút trên đường tìm thẳng về root; path splitting nối nút hiện tại tới ông rồi đi tiếp theo cha cũ; path halving cũng nối tới ông nhưng nhảy tiếp theo cha mới. Mọi cập nhật đều phải trỏ tới một tổ tiên trong cùng cây để giữ nguyên thành phần. Kết hợp một trong các kỹ thuật này với **union by size hoặc rank** cho chi phí **O(α(n)) khấu hao** trên một chuỗi thao tác.
