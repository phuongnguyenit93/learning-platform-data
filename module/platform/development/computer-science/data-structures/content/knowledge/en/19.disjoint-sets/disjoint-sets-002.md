# Các phép make-set, find và union

> **Học phần:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Phạm vi:** Xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị. Học bất biến, thao tác và độ phức tạp về thời gian, bộ nhớ để lựa chọn cấu trúc phù hợp với từng bài toán.  
> **Chương:** Tập hợp rời nhau

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô hình hóa các nhóm phần tử không giao nhau bằng cấu trúc **Disjoint Set Union (DSU)**, còn gọi là Union-Find.
2. Phát biểu ý nghĩa và hợp đồng của ba thao tác **make_set**, **find** và **union**.
3. Giải thích vai trò của đại diện (representative) và vì sao đại diện không nhất thiết là phần tử nhỏ nhất.
4. So sánh hai cách cài đặt cơ bản: quick-find và quick-union.
5. Dùng **union by size/rank** để giữ cây DSU nông.
6. Dùng **path compression** hoặc path halving để rút ngắn đường đi trong find.
7. Phân tích chi phí khấu hao gần hằng số O(α(n)) của DSU được tối ưu.
8. Cài đặt DSU bằng Python và áp dụng vào kiểm tra kết nối, phát hiện chu trình, đếm thành phần liên thông.

## 1. Bài toán: các nhóm hợp nhất theo thời gian

Một ứng dụng quản lý các thiết bị. Ban đầu mỗi thiết bị thuộc một nhóm riêng. Khi có thông tin hai thiết bị cùng thuộc một mạng, ta cần hợp nhất hai nhóm. Sau nhiều lần hợp nhất, ứng dụng cần trả lời nhanh:

- Hai thiết bị có thuộc cùng một nhóm không?
- Nhóm chứa một thiết bị có đại diện là ai?
- Nếu nối hai nhóm lại, có thực sự tạo ra một nhóm mới không?

Ta có thể lưu danh sách thành viên của từng nhóm, nhưng mỗi lần hợp nhất có thể phải cập nhật nhiều phần tử. DSU tổ chức dữ liệu để hai thao tác quan trọng:

- **find(x):** tìm đại diện của nhóm chứa x.
- **union(a, b):** hợp nhất hai nhóm chứa a và b.

DSU đặc biệt hiệu quả khi các nhóm chỉ **gộp lại**, không thường xuyên tách ra.

Ví dụ, ban đầu:

~~~text
{A}  {B}  {C}  {D}  {E}  {F}
~~~

Sau **union(A, B)** và **union(C, D)**:

~~~text
{A, B}  {C, D}  {E}  {F}
~~~

Sau **union(B, C)**:

~~~text
{A, B, C, D}  {E}  {F}
~~~

Các nhóm luôn tạo thành một **phân hoạch**: mỗi phần tử thuộc đúng một tập, các tập đôi một không giao nhau và hợp của chúng bằng toàn bộ phần tử đang quản lý.

## 2. Mô hình phân hoạch và đại diện

Giả sử tập phần tử là:

~~~text
U = {0, 1, 2, 3, 4, 5}
~~~

Một phân hoạch có thể là:

~~~text
P = {{0, 2, 5}, {1, 4}, {3}}
~~~

Ba tập con này:

- Không rỗng.
- Không giao nhau từng đôi một.
- Hợp lại thành U.

DSU biểu diễn mỗi tập con bằng một **cây có gốc**. Gốc của cây là đại diện (representative) của tập. Mỗi nút lưu liên kết tới cha; gốc tự làm cha của chính nó.

Ví dụ:

~~~text
       0             1          3
      / \           |
     2   5          4
~~~

Ở đây:

- **find(2) = 0**, **find(5) = 0**.
- **find(4) = 1**.
- **find(3) = 3**.

Đại diện chỉ là một định danh dùng để nhận biết các phần tử cùng tập. Nó **không nhất thiết là phần tử nhỏ nhất**, phần tử được tạo đầu tiên hoặc phần tử có ý nghĩa nghiệp vụ đặc biệt.

### 2.1. Bất biến của DSU

Với biểu diễn bằng parent array:

1. Mỗi phần tử có đúng một parent.
2. Nếu x là root thì **parent[x] = x**.
3. Lặp theo parent từ một phần tử bất kỳ cuối cùng phải đến một root.
4. Các cây khác nhau không có nút chung.
5. Hai phần tử thuộc cùng tập khi và chỉ khi chúng có cùng root.

Các liên kết parent tạo thành một rừng cây (forest). Không có chu trình parent ngoài self-loop của root.

### 2.2. Vì sao không dùng cây nhị phân tìm kiếm?

DSU không cần sắp xếp phần tử theo khóa. Câu hỏi chính là **có cùng thành phần hay không**, và thao tác chính là gộp hai thành phần. Vì thế một cây cha-con đơn giản là đủ; không cần thứ tự trái/phải như BST.

## 3. Ba phép toán cốt lõi

### 3.1. make_set(x)

Tạo một tập chỉ chứa x:

~~~text
make_set(x):
    parent[x] = x
    size[x] = 1
~~~

Sau khi tạo:

~~~text
{x}
  |
 root = x
~~~

Nếu x đã được khởi tạo, API phải quy định rõ: từ chối, trả trạng thái không thay đổi, hay bỏ qua. Không nên âm thầm reset parent của x vì điều đó có thể tách x khỏi nhóm cũ và phá phân hoạch.

### 3.2. find(x)

Trả về đại diện của tập chứa x:

~~~text
find(x):
    đi theo parent từ x đến root
    return root
~~~

Nếu:

~~~text
      A
     /
    B
   /
  C
~~~

thì **find(C) = A**.

Hai phần tử a và b thuộc cùng tập khi:

~~~text
find(a) == find(b)
~~~

### 3.3. union(a, b)

Hợp nhất hai tập chứa a và b:

~~~text
union(a, b):
    ra = find(a)
    rb = find(b)

    nếu ra == rb:
        không có gì để gộp
    ngược lại:
        nối một root vào root còn lại
~~~

Chỉ được nối **root với root**. Nếu gắn một phần tử bất kỳ làm con của phần tử khác mà không xét đại diện, có thể phá cấu trúc hoặc tạo chu trình.

Ví dụ:

~~~text
Trước:
   A       C
  /       /
 B       D

union(B, D)

Sau (một khả năng):
     A
    / \
   B   C
      /
     D
~~~

Kết quả là một tập gồm A, B, C, D. Đại diện mới trong ví dụ là A.

### 3.4. Kiểm tra kết nối

Ta thường viết thêm hàm tiện ích:

~~~python
def connected(a, b):
    return find(a) == find(b)
~~~

**connected** không cần lưu trạng thái mới; nó chỉ so sánh hai đại diện.

## 4. Cách cài đặt đơn giản thứ nhất: quick-find

Quick-find lưu **component[x]** là mã nhóm của phần tử x. Hai phần tử cùng tập khi mã nhóm bằng nhau.

Ví dụ:

~~~text
index:      0  1  2  3  4  5
component: [0, 1, 0, 3, 1, 5]
~~~

Phân hoạch tương ứng:

~~~text
{0, 2}  {1, 4}  {3}  {5}
~~~

### 4.1. Mã Python

~~~python
class QuickFind:
    def __init__(self, n):
        self.component = list(range(n))

    def find(self, x):
        return self.component[x]

    def union(self, a, b):
        component_a = self.find(a)
        component_b = self.find(b)

        if component_a == component_b:
            return False

        for i in range(len(self.component)):
            if self.component[i] == component_b:
                self.component[i] = component_a

        return True

    def connected(self, a, b):
        return self.find(a) == self.find(b)
~~~

### 4.2. Độ phức tạp quick-find

| Thao tác | Chi phí |
| --- | --- |
| Khởi tạo n phần tử | O(n) |
| find | O(1) |
| connected | O(1) |
| union | O(n) |

Find rất nhanh vì chỉ đọc một ô mảng. Nhưng union phải quét toàn bộ mảng để đổi mã của một nhóm. Nếu có nhiều lần hợp nhất, tổng chi phí có thể lớn.

## 5. Cách cài đặt đơn giản thứ hai: quick-union

Quick-union lưu **parent[x]**. Root là phần tử có parent trỏ về chính nó. Find đi theo chuỗi parent đến root.

~~~text
parent: [0, 0, 1, 3, 3, 4]

0 là root của 0, 1, 2
3 là root của 3, 4, 5
~~~

~~~text
    0             3
    |             |
    1             4
    |             |
    2             5
~~~

### 5.1. Mã Python

~~~python
class QuickUnion:
    def __init__(self, n):
        self.parent = list(range(n))

    def find(self, x):
        while self.parent[x] != x:
            x = self.parent[x]
        return x

    def union(self, a, b):
        root_a = self.find(a)
        root_b = self.find(b)

        if root_a == root_b:
            return False

        self.parent[root_b] = root_a
        return True

    def connected(self, a, b):
        return self.find(a) == self.find(b)
~~~

### 5.2. Vấn đề: cây có thể bị lệch

Nếu lần lượt gọi:

~~~python
union(1, 0)
union(2, 1)
union(3, 2)
union(4, 3)
~~~

với quy tắc luôn nối root thứ hai vào root thứ nhất, một số thứ tự hợp nhất có thể tạo đường dài:

~~~text
0
|
1
|
2
|
3
|
4
~~~

Khi đó **find(0)** phải đi qua O(n) parent để đến root 4. Quick-union không tự bảo đảm cây nông.

## 6. Union by size: gắn cây nhỏ vào cây lớn

Để tránh tạo cây cao không cần thiết, ta lưu kích thước của mỗi tập tại root:

~~~text
size[root] = số phần tử trong cây có root đó
~~~

Khi hợp nhất hai tập:

1. Tìm root của a và b.
2. Nếu cùng root, trả về không thay đổi.
3. So sánh size của hai root.
4. Gắn root của cây nhỏ hơn vào root của cây lớn hơn.
5. Cộng kích thước vào root mới.

Ví dụ:

~~~text
Cây A có 2 nút:       Cây B có 4 nút:

    A                     D
   /                     / \
  B                     E   F
                       |
                       G
~~~

Gắn root A vào root D. Chiều cao mới có thể tăng một mức trong lần gộp này, nhưng quy tắc gắn cây nhỏ vào cây lớn bảo đảm mỗi lần độ sâu của một nút tăng thì kích thước thành phần chứa nó ít nhất gấp đôi.

### 6.1. Mã Python

~~~python
class DisjointSet:
    def __init__(self, n):
        self.parent = list(range(n))
        self.size = [1] * n
        self.components = n

    def find(self, x):
        while self.parent[x] != x:
            x = self.parent[x]
        return x

    def union(self, a, b):
        root_a = self.find(a)
        root_b = self.find(b)

        if root_a == root_b:
            return False

        if self.size[root_a] < self.size[root_b]:
            root_a, root_b = root_b, root_a

        self.parent[root_b] = root_a
        self.size[root_a] += self.size[root_b]
        self.components -= 1
        return True

    def connected(self, a, b):
        return self.find(a) == self.find(b)

    def component_size(self, x):
        return self.size[self.find(x)]
~~~

### 6.2. Vì sao union by size giới hạn chiều cao O(log n)?

Xét một nút x. Độ sâu của x chỉ tăng khi **root của cây chứa x** bị gắn xuống dưới một root khác.

Khi đó cây mới được gắn vào có kích thước ít nhất bằng cây cũ, vì ta luôn gắn cây nhỏ vào cây lớn. Kích thước thành phần chứa x sau lần tăng độ sâu vì thế ít nhất gấp đôi:

~~~text
size_mới >= 2 * size_cũ
~~~

Ban đầu mỗi cây có ít nhất 1 nút. Sau k lần tăng độ sâu:

~~~text
2^k <= n
~~~

Suy ra:

~~~text
k <= log2(n)
~~~

Vậy chiều cao của mọi cây DSU được duy trì bằng union by size là O(log n), kể cả khi chưa dùng path compression.

### 6.3. Chỉ size ở root có ý nghĩa

Sau khi root của cây nhỏ bị gắn vào cây lớn:

- **size[root_lớn]** được cập nhật.
- **size[root_nhỏ]** không còn được dùng để quyết định union.
- Khi cần kích thước tập của x, phải lấy **size[find(x)]**.

Không đọc **size[x]** trực tiếp nếu x không phải root.

## 7. Union by rank: gắn cây có rank thấp vào cây có rank cao

Một cách cân bằng khác là lưu **rank** thay vì kích thước.

Rank là một cận trên của chiều cao cây được duy trì bởi quy tắc union by rank. Khi có path compression, chiều cao thực tế có thể giảm nhưng rank không cần giảm theo:

- Mỗi nút mới là root có rank 0.
- Khi hai root có rank khác nhau, gắn root rank thấp vào root rank cao.
- Khi hai root có rank bằng nhau, chọn một root làm cha và tăng rank của root đó thêm 1.

~~~python
class DisjointSetByRank:
    def __init__(self, n):
        self.parent = list(range(n))
        self.rank = [0] * n
        self.components = n

    def find(self, x):
        while self.parent[x] != x:
            x = self.parent[x]
        return x

    def union(self, a, b):
        root_a = self.find(a)
        root_b = self.find(b)

        if root_a == root_b:
            return False

        if self.rank[root_a] < self.rank[root_b]:
            root_a, root_b = root_b, root_a

        self.parent[root_b] = root_a

        if self.rank[root_a] == self.rank[root_b]:
            self.rank[root_a] += 1

        self.components -= 1
        return True
~~~

### 7.1. Vì sao rank chỉ tăng khi hai rank bằng nhau?

Nếu cây rank 2 được gắn vào cây rank 5, chiều cao của cây lớn không tăng: nó vốn đã có một đường dài hơn. Cận rank 5 vẫn đủ.

Nếu hai cây đều rank 3, khi gắn một cây vào cây kia, đường dài nhất có thể tăng thêm một tầng. Ta tăng rank root mới lên 4 để tiếp tục giữ cận.

### 7.2. Kích thước thành phần và rank khác nhau

| Thuộc tính | Size | Rank |
| --- | --- | --- |
| Ý nghĩa | Số nút trong thành phần | Cận cấu trúc được xây từ các lần gộp cây cùng rank |
| Cập nhật | Cộng size khi union thành công | Chỉ tăng 1 khi hai root có rank bằng nhau |
| Có cần lưu ở nút không phải root? | Giá trị không còn dùng để gộp | Giá trị không còn dùng để gộp |
| Mục đích | Gắn cây nhỏ vào cây lớn | Gắn cây rank thấp vào cây rank cao |

Cả union by size và union by rank đều bảo đảm chiều cao O(log n) khi dùng mà không cần path compression.

## 8. Path compression: nén đường đi trong find

Union by size/rank giữ cây không quá cao, nhưng mỗi find vẫn phải đi từ x lên root. **Path compression** rút ngắn đường đi bằng cách cho các nút trên đường trỏ thẳng tới root.

Trước find(C):

~~~text
    A  (root)
    |
    B
    |
    C
    |
    D
~~~

Sau find(D) có path compression:

~~~text
      A  (root)
    / | \
   B  C  D
~~~

Kết quả find không đổi; chỉ cấu trúc parent được làm phẳng. Những lần find sau trên các nút đó sẽ nhanh hơn.

### 8.1. Cài đặt đệ quy

~~~python
def find(self, x):
    if self.parent[x] != x:
        self.parent[x] = self.find(self.parent[x])
    return self.parent[x]
~~~

Nếu x không phải root, gọi find cha của x rồi cập nhật parent[x] thành root trả về. Khi đệ quy quay lại, mọi nút trên đường đi được nối trực tiếp tới root.

### 8.2. Cài đặt lặp với path halving

Path halving cập nhật mỗi nút để trỏ tới **ông** của nó, rút ngắn đường đi khoảng một nửa sau mỗi lượt:

~~~python
def find(self, x):
    while self.parent[x] != x:
        self.parent[x] = self.parent[self.parent[x]]
        x = self.parent[x]
    return x
~~~

Ví dụ:

~~~text
Trước:
  A
  |
  B
  |
  C
  |
  D
  |
  E

Path halving trong quá trình find(E):
  A
 / \
B   C
   / \
  D   E
~~~

Sau đường đi E → D → C → B → A, path halving cho E trỏ tới C, D trỏ tới C và C trỏ tới A; B vẫn trỏ tới A. Hình minh họa thể hiện đúng các liên kết sau lần find này.

### 8.3. Path splitting

Một biến thể gần giống là path splitting: tại mỗi nút, gán parent của nút đó thành ông hiện tại, rồi tiếp tục đi theo parent cũ:

~~~python
def find(self, x):
    while self.parent[x] != x:
        old_parent = self.parent[x]
        self.parent[x] = self.parent[old_parent]
        x = old_parent
    return x
~~~

Path compression toàn phần, path halving và path splitting đều là kỹ thuật làm phẳng đường đi. Khi kết hợp với union by size/rank, chúng đạt cùng cận khấu hao tiệm cận \(O(\alpha(n))\).

### 8.4. Path compression toàn phần và path halving

| Biến thể | Cách cập nhật | Đặc điểm |
| --- | --- | --- |
| Path compression | Khi đệ quy quay lui, mọi nút trên đường trỏ thẳng root | Làm phẳng đường đi đã truy cập |
| Path halving | Mỗi nút được xét trỏ tới ông của nó | Cập nhật tại chỗ, thường dùng vòng lặp |
| Path splitting | Mỗi nút được xét trỏ tới ông, rồi tiếp tục theo parent cũ | Cũng rút ngắn đường đi trong lúc duyệt |

Không cần lưu chiều cao mới sau path compression. Metadata size/rank dùng để quyết định union vẫn được quản lý ở root theo quy tắc riêng.

## 9. DSU hoàn chỉnh: union by size và path compression

Đây là phiên bản thường dùng trong thực tế:

~~~python
class DSU:
    def __init__(self, n):
        if n < 0:
            raise ValueError("n must be non-negative")

        self.parent = list(range(n))
        self.size = [1] * n
        self.components = n

    def _check(self, x):
        if x < 0 or x >= len(self.parent):
            raise IndexError("element out of range")

    def make_set(self):
        """Thêm một phần tử mới và trả về ID của nó."""
        x = len(self.parent)
        self.parent.append(x)
        self.size.append(1)
        self.components += 1
        return x

    def find(self, x):
        self._check(x)
        if self.parent[x] != x:
            self.parent[x] = self.find(self.parent[x])
        return self.parent[x]

    def union(self, a, b):
        root_a = self.find(a)
        root_b = self.find(b)

        if root_a == root_b:
            return False

        if self.size[root_a] < self.size[root_b]:
            root_a, root_b = root_b, root_a

        self.parent[root_b] = root_a
        self.size[root_a] += self.size[root_b]
        self.components -= 1
        return True

    def connected(self, a, b):
        return self.find(a) == self.find(b)

    def component_size(self, x):
        return self.size[self.find(x)]

    def count_components(self):
        return self.components
~~~

Trong phiên bản này:

- Constructor tạo n singleton sets.
- **make_set()** thêm một phần tử mới với ID tiếp theo.
- **find(x)** dùng path compression.
- **union(a, b)** dùng union by size.
- **components** theo dõi số tập hiện tại.
- **component_size(x)** đọc size tại root của x.

### 9.1. Vì sao make_set không nhận x?

Khi DSU dùng mảng đánh chỉ số từ 0 đến n−1, cách an toàn là để cấu trúc tự cấp ID mới bằng độ dài hiện tại. Như vậy không thể vô tình tạo hai lần cùng một ID.

Nếu ứng dụng dùng khóa tùy ý như tên người hoặc UUID, có thể thêm một lớp map từ khóa sang ID số nguyên; phần DSU lõi vẫn giữ mảng parent/size.

### 9.2. Phiên bản iterative find

Nếu muốn tránh đệ quy, thay find trong lớp bằng path halving:

~~~python
def find(self, x):
    self._check(x)
    while self.parent[x] != x:
        self.parent[x] = self.parent[self.parent[x]]
        x = self.parent[x]
    return x
~~~

Với union by size, cây có chiều cao O(log n), nên bản đệ quy ở trên cũng có độ sâu lời gọi bị chặn O(log n). Bản lặp vẫn hữu ích khi muốn không phụ thuộc call stack hoặc dùng trong môi trường có giới hạn đệ quy thấp.

## 10. Theo dõi một chuỗi make-set, find và union

Khởi tạo sáu phần tử:

~~~python
dsu = DSU(6)
~~~

Ban đầu:

~~~text
parent = [0, 1, 2, 3, 4, 5]
size   = [1, 1, 1, 1, 1, 1]
components = 6
~~~

Mỗi phần tử là root của một tập riêng.

### 10.1. Hợp nhất hai cặp

~~~python
dsu.union(0, 1)
dsu.union(2, 3)
~~~

Một trạng thái có thể có:

~~~text
parent = [0, 0, 2, 2, 4, 5]
size   = [2, 1, 2, 1, 1, 1]
components = 4
~~~

Các tập:

~~~text
{0, 1}  {2, 3}  {4}  {5}
~~~

### 10.2. Hợp nhất qua phần tử không phải root

~~~python
dsu.union(1, 3)
~~~

Hàm union không nối trực tiếp 1 với 3. Nó gọi find để tìm root của mỗi phần tử, rồi gắn một root vào root kia.

Kết quả phân hoạch:

~~~text
{0, 1, 2, 3}  {4}  {5}
~~~

Đại diện cụ thể phụ thuộc thứ tự và chính sách tie-break trong union by size. Cả hai lựa chọn root đều biểu diễn cùng một phân hoạch.

### 10.3. Truy vấn

~~~python
assert dsu.connected(0, 3)
assert dsu.connected(1, 2)
assert not dsu.connected(0, 4)
assert dsu.component_size(3) == 4
assert dsu.count_components() == 3
~~~

Các lệnh find có thể làm thay đổi parent do path compression, nhưng không thay đổi phân hoạch hoặc số thành phần.

### 10.4. Thêm phần tử mới

~~~python
new_id = dsu.make_set()
assert new_id == 6
assert dsu.count_components() == 4
assert dsu.component_size(new_id) == 1
~~~

Phần tử mới là singleton set. Nó chưa thuộc nhóm nào khác cho đến khi được union.

## 11. Độ phức tạp: từ quick-union đến DSU tối ưu

Gọi:

- n là số phần tử được quản lý.
- m là tổng số thao tác sau khi khởi tạo.
- h là chiều cao cây parent.

| Cách cài đặt | find | union | Ghi chú |
| --- | --- | --- | --- |
| Quick-find | O(1) | O(n) | Union quét và đổi mã nhóm |
| Quick-union | O(h), xấu nhất O(n) | O(h) | Có thể tạo cây lệch |
| Union by size/rank | O(log n) worst-case | O(log n) worst-case | Chiều cao được chặn O(log n) |
| Union by size/rank + path compression | O(α(n)) amortized | O(α(n)) amortized | Cấu hình DSU thực tế phổ biến |

**make_set** cho một phần tử mới tốn O(1) (khấu hao nếu mảng phải tăng dung lượng). **connected(a, b)** cần hai lần find nên có O(α(n)) khấu hao; **component_size(x)** cần một find rồi đọc size ở root, cũng O(α(n)) khấu hao. Khởi tạo n phần tử bằng mảng parent/size tốn O(n) thời gian và O(n) bộ nhớ.

### 11.1. Hàm inverse Ackermann α(n)

Hàm Ackermann tăng cực nhanh. Hàm nghịch đảo của nó, thường ký hiệu **α(n)**, tăng cực kỳ chậm. Với mọi kích thước dữ liệu có thể gặp trong thực tế, α(n) chỉ là một số nguyên rất nhỏ.

Do đó, ta thường nói find/union của DSU tối ưu có chi phí **gần như hằng số khấu hao**. Tuy nhiên, về mặt toán học, không nên thay α(n) bằng O(1) tuyệt đối cho mọi n.

### 11.2. Cận cho cả chuỗi thao tác

Với n phần tử ban đầu và m thao tác find/union, DSU dùng union by size/rank cùng path compression có tổng thời gian:

~~~text
O(n + m α(n))
~~~

Trong đó:

- O(n) là chi phí khởi tạo.
- O(m α(n)) là tổng chi phí khấu hao của chuỗi thao tác.

Nếu tính thêm k thao tác make_set để thêm phần tử, có thể cộng O(k) cho các lần tạo mới và dùng N là tổng số phần tử tối đa trong giai đoạn xét.

### 11.3. Worst-case một thao tác và amortized

O(α(n)) là **cận khấu hao**, không có nghĩa mọi lần find độc lập đều mất đúng một lượng công việc gần hằng số.

Ngay cả khi union by size bảo đảm chiều cao O(log n), một find đầu tiên trên đường sâu vẫn có thể đi qua O(log n) parent. Path compression làm những lần sau trên đường đó rẻ hơn.

Vì thế cần phân biệt:

- **Worst-case trước một trạng thái:** find có thể O(log n) với union by size/rank.
- **Amortized trên cả chuỗi:** find/union có cận O(α(n)) mỗi thao tác.

## 12. Vì sao path compression và union by size bổ trợ nhau?

Hai kỹ thuật giải quyết hai vấn đề khác nhau:

- **Union by size/rank** hạn chế việc cây cao lên khi gộp.
- **Path compression** tận dụng mỗi lần find để rút ngắn các đường đi đã truy cập.

Nếu chỉ dùng union by size, chiều cao vẫn O(log n), nhưng các đường đi không tự ngắn thêm sau truy vấn.

Nếu chỉ dùng path compression mà không có quy tắc gộp cân bằng, một số chuỗi thao tác vẫn có thể tạo cây rất sâu trước khi đường đi được nén.

Kết hợp cả hai cho cận khấu hao O(α(n)).

### 12.1. Hình dung trước và sau nhiều truy vấn

Trước khi nén:

~~~text
       R
       |
       A
       |
       B
       |
       C
       |
       D
~~~

Sau khi find(D) với path compression toàn phần:

~~~text
       R
    / / \ \
   A B   C D
~~~

Lần find tiếp theo của A, B, C hoặc D chỉ cần rất ít bước để đến R.

## 13. Một số hợp đồng và trường hợp biên

### 13.1. Union hai phần tử đã cùng tập

Nếu:

~~~python
dsu.union(0, 1)
dsu.union(0, 1)
~~~

Lần thứ hai phải nhận ra hai root giống nhau và không thay đổi cấu trúc:

- Không giảm components lần nữa.
- Không cộng size hai lần.
- Không tạo self-loop sai.

Trong lớp DSU ở phần 9, union trả **False** khi hai phần tử đã cùng tập, và True khi thực sự gộp hai tập.

### 13.2. Find phần tử không hợp lệ

Lớp DSU ở phần 9 dùng ID nguyên từ 0 đến n−1 (và các ID được make_set tạo thêm). Phần tử âm hoặc lớn hơn miền hiện tại phát sinh IndexError.

Nếu dùng nhãn tùy ý, cần kiểm tra nhãn tồn tại trong map trước khi chuyển sang ID nội bộ.

### 13.3. Tập rỗng

DSU có thể khởi tạo với n = 0:

~~~python
empty = DSU(0)
assert empty.count_components() == 0
assert empty.parent == []
~~~

Không có phần tử hợp lệ để gọi find hoặc union. Các lời gọi đó phải phát sinh lỗi theo hợp đồng.

### 13.4. Đại diện có thể thay đổi

Sau khi union hai tập, root mới có thể là một trong hai root cũ tùy size/rank. Nếu ứng dụng lưu root làm ID nghiệp vụ lâu dài, nó có thể trở nên lỗi thời sau lần union tiếp theo.

Hãy gọi find khi cần biết đại diện hiện tại. Nếu cần một nhãn ổn định như ID nhóm nhỏ nhất, hãy lưu nhãn đó như metadata tại root và cập nhật metadata khi union; không ép DSU phải chọn root nhỏ nhất vì điều đó có thể làm mất lợi ích cân bằng.

### 13.5. Không hỗ trợ tách tập trực tiếp

Union chỉ hợp nhất hai tập. DSU chuẩn không có thao tác split để đưa một phần tử hoặc nhóm con ra khỏi tập hiện tại.

Nếu bài toán cần chia nhóm thường xuyên, cần cấu trúc khác hoặc thiết kế offline theo thời gian. Không thể chỉ đổi một parent pointer tùy ý để tách tập vì nhiều hậu duệ có thể đang phụ thuộc vào nút đó.
## 14. Ứng dụng: kiểm tra kết nối trong đồ thị vô hướng

Cho đồ thị vô hướng có n đỉnh và các cạnh được thêm lần lượt. Ta muốn trả lời hai đỉnh u, v có nằm trong cùng thành phần liên thông không.

Khởi tạo DSU với n đỉnh. Với mỗi cạnh (u, v), gọi union(u, v). Sau khi xử lý các cạnh, u và v liên thông khi:

~~~python
dsu.connected(u, v)
~~~

Ví dụ:

~~~text
Đỉnh: 0, 1, 2, 3, 4, 5
Cạnh: (0,1), (1,2), (3,4)

Thành phần:
{0,1,2}  {3,4}  {5}
~~~

Kết quả:

~~~python
graph_dsu = DSU(6)
for u, v in [(0, 1), (1, 2), (3, 4)]:
    graph_dsu.union(u, v)

assert graph_dsu.connected(0, 2)
assert graph_dsu.connected(3, 4)
assert not graph_dsu.connected(0, 4)
assert graph_dsu.count_components() == 3
~~~

DSU phù hợp vì cạnh mới chỉ hợp nhất các thành phần; ta không cần truy vết đường đi cụ thể giữa hai đỉnh.

## 15. Ứng dụng: phát hiện chu trình trong đồ thị vô hướng

Khi xét một cạnh (u, v):

- Nếu find(u) khác find(v), cạnh nối hai thành phần trước đó tách biệt; ta union chúng.
- Nếu find(u) bằng find(v), u và v đã có đường nối trong các cạnh đã xét. Thêm cạnh (u, v) sẽ tạo chu trình trong đồ thị vô hướng.

~~~python
def has_undirected_cycle(n, edges):
    dsu = DSU(n)

    for u, v in edges:
        if dsu.find(u) == dsu.find(v):
            return True
        dsu.union(u, v)

    return False
~~~

Ví dụ:

~~~python
assert not has_undirected_cycle(
    4, [(0, 1), (1, 2), (2, 3)]
)

assert has_undirected_cycle(
    3, [(0, 1), (1, 2), (2, 0)]
)
~~~

**Phạm vi:** cách kiểm tra này dành cho đồ thị vô hướng và quy ước cạnh được xét như các cạnh riêng. Với đồ thị có hướng, điều kiện hai đỉnh cùng DSU không tương đương phát hiện chu trình có hướng.

Nếu đồ thị cho phép cạnh song song, cạnh thứ hai nối cùng hai đỉnh sẽ tạo chu trình độ dài 2 theo mô hình đa đồ thị; nếu ứng dụng không xem cạnh song song là chu trình, phải loại trùng cạnh theo hợp đồng riêng.

## 16. Ứng dụng: Kruskal tìm cây khung nhỏ nhất

Thuật toán Kruskal xây dựng minimum spanning tree (MST) bằng cách xét cạnh theo trọng số tăng dần:

1. Sắp xếp cạnh theo trọng số.
2. Khởi tạo mỗi đỉnh là một thành phần riêng.
3. Với mỗi cạnh (u, v) theo thứ tự:
   - Nếu u và v đã cùng thành phần, bỏ cạnh để tránh chu trình.
   - Nếu khác thành phần, thêm cạnh vào MST và union hai thành phần.
4. Dừng khi đã chọn n−1 cạnh hoặc đã xét hết cạnh.

~~~python
def kruskal(n, edges):
    # edges gồm các tuple (weight, u, v)
    ordered = sorted(edges)
    dsu = DSU(n)
    mst = []
    total_weight = 0

    for weight, u, v in ordered:
        if dsu.union(u, v):
            mst.append((u, v, weight))
            total_weight += weight
            if len(mst) == n - 1:
                break

    return mst, total_weight
~~~

Ví dụ:

~~~python
edges = [
    (4, 0, 1),
    (1, 0, 2),
    (3, 1, 2),
    (2, 1, 3),
    (5, 2, 3),
]

mst, weight = kruskal(4, edges)
assert len(mst) == 3
assert weight == 6
~~~

Trong ví dụ, các cạnh trọng số 1, 2 và 3 tạo thành cây khung có tổng trọng số 6. Nếu đồ thị không liên thông, thuật toán trả về một **minimum spanning forest** (rừng khung nhỏ nhất), không thể tạo một cây khung duy nhất bao phủ mọi đỉnh.

### 16.1. Độ phức tạp Kruskal

Với V đỉnh và E cạnh:

- Sắp xếp cạnh: O(E log E).
- Các phép find/union: O(E α(V)) khấu hao.

Tổng thời gian:

~~~text
O(E log E + E α(V))
    = O(E log E)
~~~

Trong Kruskal, chi phí sắp xếp cạnh thường chi phối; DSU giúp kiểm tra và hợp nhất thành phần rất nhanh.

## 17. Những điều DSU không làm

DSU trả lời câu hỏi **có cùng thành phần hay không**. Nó không lưu đầy đủ cấu trúc kết nối gốc của đồ thị.

Không thể chỉ từ parent array của DSU để:

- Tìm đường đi ngắn nhất giữa hai đỉnh.
- Liệt kê các cạnh trong đường đi ban đầu.
- Khôi phục cây khung gốc của đồ thị.
- Tách một thành phần sau khi xóa cạnh tùy ý.

Các parent link của DSU là liên kết phục vụ đại diện nhóm, không nhất thiết là cạnh thật trong đồ thị.

Nếu cần đường đi, dùng BFS/DFS hoặc thuật toán đường đi phù hợp. Nếu cần cập nhật kết nối động có cả xóa cạnh, DSU thông thường không đủ; cần cấu trúc dynamic connectivity phức tạp hơn hoặc xử lý offline theo thời gian.

## 18. Kiểm tra bất biến và kiểm thử DSU

### 18.1. Kiểm tra parent hợp lệ

Một kiểm tra cơ bản:

~~~python
def assert_dsu_parent_forest(dsu):
    n = len(dsu.parent)

    for x in range(n):
        assert 0 <= dsu.parent[x] < n

    roots = 0
    for x in range(n):
        if dsu.parent[x] == x:
            roots += 1

    assert roots == dsu.components
~~~

Hàm này kiểm tra miền parent và số root. Trong cấu trúc DSU được tạo qua API hợp lệ, không có chu trình nhiều nút. Nếu kiểm tra một parent array không đáng tin cậy được nhập từ ngoài, cần thêm phát hiện chu trình để tránh vòng lặp vô hạn khi find.

### 18.2. Kiểm tra size tại root

~~~python
def assert_root_sizes(dsu):
    counts = [0] * len(dsu.parent)

    for x in range(len(dsu.parent)):
        counts[dsu.find(x)] += 1

    for root, count in enumerate(counts):
        if dsu.parent[root] == root:
            assert dsu.size[root] == count
~~~

Gọi find trong quá trình kiểm tra có thể nén đường đi; điều đó không đổi phân hoạch.

### 18.3. Kiểm tra chuỗi thao tác

~~~python
dsu = DSU(5)

assert dsu.count_components() == 5
assert dsu.union(0, 1) is True
assert dsu.union(1, 2) is True
assert dsu.union(0, 2) is False

assert dsu.connected(0, 2)
assert not dsu.connected(0, 3)
assert dsu.component_size(1) == 3
assert dsu.count_components() == 3

new_id = dsu.make_set()
assert new_id == 5
assert dsu.count_components() == 4

assert_dsu_parent_forest(dsu)
assert_root_sizes(dsu)
~~~

### 18.4. Những trường hợp nên có trong test

- Khởi tạo 0 phần tử, 1 phần tử và nhiều phần tử.
- Union một phần tử với chính nó.
- Union hai phần tử đã cùng tập nhiều lần.
- Gộp các thành phần có size bằng nhau.
- Gộp cây nhỏ vào cây lớn và ngược lại.
- Find nhiều lần trên cùng một đường để quan sát path compression.
- Gọi find/union với ID ngoài phạm vi.
- Kiểm tra components giảm đúng một sau mỗi union thành công.
- Kiểm tra component_size trả đúng số thành viên.

## 19. Các lỗi thường gặp

1. **Nối phần tử thay vì nối root:** union phải tìm đại diện trước khi thay parent.
2. **Không kiểm tra root đã bằng nhau:** có thể đếm giảm components hoặc cộng size nhiều lần.
3. **Gắn cây lớn vào cây nhỏ:** làm tăng chiều cao không cần thiết, phá bảo đảm O(log n) của union by size.
4. **Cập nhật size ở nút không phải root:** chỉ metadata tại root đang đại diện cho thành phần mới có ý nghĩa.
5. **Nhầm rank với size:** rank không phải số phần tử; chỉ tăng khi hai root có rank bằng nhau.
6. **Cho rằng path compression tự cân bằng mọi thứ:** cần kết hợp với union by size/rank để có cận inverse Ackermann chuẩn.
7. **Quên gán parent của root mới:** nếu không, hai cây vẫn tách rời.
8. **Coi đại diện là ID ổn định:** root có thể thay đổi sau union tiếp theo.
9. **Đọc size[x] khi x không phải root:** phải dùng size[find(x)].
10. **Dùng DSU để tìm đường đi:** parent link của DSU không phải cạnh gốc trong đồ thị.
11. **Dùng DSU chuẩn cho thao tác split/xóa cạnh:** cấu trúc không hỗ trợ tách tập hiệu quả.
12. **Áp dụng kiểm tra chu trình DSU cho đồ thị có hướng:** điều kiện liên thông vô hướng không phát hiện đúng chu trình có hướng.
13. **Nói mỗi find luôn O(1):** cận O(α(n)) là khấu hao, không phải O(1) worst-case tuyệt đối.
14. **Không xác định hợp đồng phần tử chưa tồn tại:** cần kiểm tra ID/nhãn trước khi truy cập parent array.

## 20. Tự kiểm tra

**Câu 1.** DSU biểu diễn loại quan hệ nào giữa các phần tử?

**Câu 2.** Ba thao tác make_set, find và union có ý nghĩa gì?

**Câu 3.** Vì sao đại diện của một tập không nhất thiết là phần tử nhỏ nhất?

**Câu 4.** Quick-find có ưu và nhược điểm độ phức tạp nào?

**Câu 5.** Quick-union có thể trở thành O(n) cho find trong trường hợp nào?

**Câu 6.** Union by size chọn root nào làm cha?

**Câu 7.** Vì sao union by size giới hạn chiều cao O(log n)?

**Câu 8.** Rank khác size ở điểm nào?

**Câu 9.** Path compression thay đổi những parent link nào?

**Câu 10.** Path halving khác path compression toàn phần ra sao?

**Câu 11.** Vì sao cần kết hợp union by size/rank với path compression?

**Câu 12.** Phát biểu cận tổng cho n phần tử và m thao tác find/union.

**Câu 13.** O(α(n)) có nghĩa mọi find riêng lẻ worst-case O(1) không?

**Câu 14.** Khi union hai phần tử đã cùng tập, components và size thay đổi thế nào?

**Câu 15.** Vì sao DSU dùng trong Kruskal để bỏ cạnh tạo chu trình?

**Câu 16.** Vì sao parent array của DSU không thể dùng để khôi phục đường đi gốc của đồ thị?

<details>
<summary>Gợi ý đáp án</summary>

1. Quan hệ phân hoạch thành các tập đôi một rời nhau; mỗi phần tử thuộc đúng một tập.
2. make_set tạo singleton; find trả đại diện; union hợp nhất hai tập chứa hai phần tử.
3. Đại diện là root do chính sách gộp quyết định; ưu tiên là cân bằng size/rank chứ không phải thứ tự khóa.
4. Quick-find: find O(1), union O(n); hợp khi truy vấn find áp đảo và ít union.
5. Khi các lần union tạo thành cây parent lệch dài, một find ở cuối đường phải đi O(n) nút.
6. Root của cây có size nhỏ hơn được gắn làm con của root cây lớn hơn.
7. Mỗi lần độ sâu một nút tăng, kích thước thành phần chứa nó ít nhất gấp đôi; điều này chỉ xảy ra tối đa log2(n) lần.
8. Size là số phần tử; rank là cận cấu trúc tăng khi hợp nhất hai root cùng rank.
9. Các nút trên đường từ x đến root được nối trực tiếp tới root khi đệ quy quay lui.
10. Path halving cho nút được xét trỏ tới ông trong lúc duyệt; path compression toàn phần nối mọi nút trên đường thẳng tới root.
11. Union by size/rank ngăn cây cao; path compression làm ngắn đường đi đã truy cập. Kết hợp cho cận khấu hao O(α(n)).
12. O(n + m α(n)), gồm khởi tạo n phần tử và m thao tác.
13. Không. Đây là cận khấu hao cho chuỗi; một find riêng lẻ có thể O(log n) dưới union by size/rank.
14. Không thay đổi gì; union trả về trạng thái không gộp, không giảm components và không cộng size lần nữa.
15. Nếu hai đầu cạnh đã cùng thành phần, đã có đường nối giữa chúng; thêm cạnh vô hướng sẽ tạo chu trình.
16. Parent link được tạo để đại diện nhóm và có thể thay đổi do union/path compression; nó không phải cạnh gốc trong đồ thị.

</details>

## Ghi nhớ

**DSU (Union-Find)** duy trì một phân hoạch thành các tập rời nhau. **make_set** tạo singleton, **find** trả đại diện của tập và **union** hợp nhất hai tập bằng cách nối hai root. Với parent array, root tự làm cha của nó; hai phần tử cùng tập khi có cùng root.

Quick-find có find O(1) nhưng union O(n); quick-union có thể tạo cây cao O(n). **Union by size/rank** giữ chiều cao O(log n), còn **path compression/path halving** rút ngắn đường đi trong find. Kết hợp hai kỹ thuật cho tổng chi phí **O(n + m α(n))** với n phần tử và m thao tác. DSU rất phù hợp cho kết nối động chỉ có gộp nhóm, phát hiện chu trình vô hướng và Kruskal; nó không hỗ trợ tách tập hoặc khôi phục đường đi gốc.
