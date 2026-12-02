# Bài toán quản lý các nhóm không giao nhau

Một nền tảng mạng xã hội cần biết hai tài khoản có thuộc cùng một nhóm kết nối hay không. Một hệ thống mạng cần ghép các máy tính thành những mạng liên thông. Một thuật toán xây cây khung nhỏ nhất cần biết khi thêm một cạnh thì hai đỉnh đã nằm trong cùng thành phần hay chưa. Những bài toán này có một điểm chung: **các phần tử được chia thành những nhóm rời nhau, và các nhóm có thể được hợp nhất theo thời gian**.

Cấu trúc dữ liệu **Disjoint Set Union (DSU)**, còn gọi là **Union-Find** hoặc tập hợp rời nhau, được thiết kế cho đúng kiểu công việc đó. DSU duy trì một phân hoạch của tập phần tử: mỗi phần tử thuộc đúng một nhóm; hai nhóm khác nhau không có phần tử chung. Ta có thể tạo nhóm đơn, tìm đại diện của nhóm chứa một phần tử, và hợp nhất hai nhóm. Với hai kỹ thuật tối ưu **union by size/rank** và **path compression**, các thao tác có chi phí khấu hao gần như hằng số, thường được biểu diễn bằng hàm Ackermann ngược \(\alpha(n)\).

Bài thuộc chương **Tập hợp rời nhau** của mô-đun **COMPUTER_SCIENCE_DATA_STRUCTURES**. Mô-đun xây dựng nền tảng qua **mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị**, tập trung vào bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này giới thiệu bài toán quản lý các nhóm không giao nhau, mô hình phân hoạch, ba thao tác cốt lõi và lý do DSU hiệu quả khi các nhóm chỉ được hợp nhất.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích một phân hoạch của tập phần tử và ý nghĩa của các nhóm đôi một rời nhau.
2. Nhận diện bài toán phù hợp với DSU: thêm quan hệ kết nối và hỏi hai phần tử có cùng thành phần hay không.
3. Mô tả ba thao tác `make_set`, `find` và `union`.
4. Giải thích cách biểu diễn DSU bằng một rừng cây và vì sao gốc của mỗi cây là đại diện nhóm.
5. Phát biểu các bất biến của mảng `parent` và cách nhận biết một root.
6. Phân biệt cách hợp nhất ngây thơ với union by size hoặc union by rank.
7. Mô tả path compression và cách nó làm phẳng đường đi khi gọi `find`.
8. Cài đặt DSU bằng Python với union by size và path compression.
9. Phân tích độ phức tạp khấu hao \(O(\alpha(n))\) của chuỗi thao tác tối ưu.
10. Áp dụng DSU cho kiểm tra liên thông, phát hiện chu trình trong đồ thị vô hướng và Kruskal.
11. Nhận biết giới hạn của DSU cơ bản, đặc biệt khi cần xóa quan hệ hoặc tách một nhóm.
12. Chọn DSU thay cho BFS/DFS hoặc cấu trúc khác dựa trên kiểu cập nhật và truy vấn.

## 2. Bài toán phân hoạch: các nhóm rời nhau là gì?

### 2.1. Tập phần tử được chia thành các nhóm

Giả sử có sáu máy tính:

\[
U=\{A,B,C,D,E,F\}.
\]

Ban đầu, mỗi máy tính đứng riêng trong một nhóm:

\[
\{\{A\},\{B\},\{C\},\{D\},\{E\},\{F\}\}.
\]

Sau khi biết A kết nối với B, và B kết nối với C, ta hợp nhất các nhóm liên quan:

\[
\{\{A,B,C\},\{D\},\{E\},\{F\}\}.
\]

Sau đó, nếu D kết nối với E:

\[
\{\{A,B,C\},\{D,E\},\{F\}\}.
\]

Mỗi phần tử thuộc đúng một nhóm. Hai nhóm khác nhau không chứa cùng một phần tử. Hợp của tất cả các nhóm bằng toàn bộ tập U. Một tập các nhóm thỏa ba điều kiện này được gọi là **phân hoạch (partition)** của U.

### 2.2. Điều kiện của các tập rời nhau

Một phân hoạch \(\mathcal{P}\) của U có các tính chất:

- Mỗi nhóm không rỗng.
- Mọi phần tử của U nằm trong một nhóm nào đó.
- Mỗi phần tử chỉ nằm trong đúng một nhóm.
- Với hai nhóm khác nhau S và T: \(S\cap T=\varnothing\).

Ví dụ:

~~~text
Nhóm 1: {A, B, C}
Nhóm 2: {D, E}
Nhóm 3: {F}

Không có phần tử nào xuất hiện ở hai nhóm.
~~~

DSU không cần lưu trực tiếp các tập hợp dưới dạng danh sách thành viên để thực hiện hợp nhất. Nó lưu một biểu diễn gọn bằng các liên kết cha trong rừng cây.

### 2.3. Quan hệ tương đương

“Thuộc cùng một nhóm” là một quan hệ tương đương. Với quan hệ \(\sim\), ta có:

1. **Phản xạ:** \(a\sim a\).
2. **Đối xứng:** nếu \(a\sim b\) thì \(b\sim a\).
3. **Bắc cầu:** nếu \(a\sim b\) và \(b\sim c\) thì \(a\sim c\).

Mỗi nhóm là một lớp tương đương. Khi ta thêm một quan hệ kết nối giữa hai phần tử, DSU hợp nhất hai lớp tương đương chứa chúng. Quan hệ mới được hiểu theo bao đóng bắc cầu: nếu A nối B và B nối C, cả ba thuộc cùng một nhóm, kể cả khi chưa có thao tác trực tiếp nối A với C.

### 2.4. “Rời nhau” không có nghĩa là không có quan hệ giữa các thành viên

Một nhóm có thể chứa nhiều phần tử và các thành viên có thể liên hệ với nhau. Điều “rời nhau” chỉ nói **hai nhóm khác nhau không có phần tử chung**.

Ví dụ nhóm \(\{A,B,C\}\) và nhóm \(\{D,E\}\) là rời nhau. Quan hệ kết nối bên trong nhóm thứ nhất có thể được tạo bởi các cạnh A—B và B—C; không cần có cạnh trực tiếp A—C.

## 3. Ba thao tác cốt lõi: make-set, find, union

DSU cung cấp ba thao tác khái niệm.

### 3.1. `make_set(x)`: tạo nhóm đơn

Tạo một nhóm chỉ chứa x:

\[
\{x\}.
\]

Trong biểu diễn rừng cây, x trở thành một root:

\[
parent[x]=x.
\]

Nếu có n phần tử ban đầu, ta thường gọi `make_set` cho từng phần tử. Tổng chi phí khởi tạo là O(n).

### 3.2. `find(x)`: tìm đại diện nhóm

`find(x)` trả về **đại diện (representative)** của nhóm chứa x. Trong cách biểu diễn bằng cây cha, đại diện là root của cây chứa x:

\[
parent[root]=root.
\]

Ví dụ:

~~~text
        A
       / \
      B   C
         /
        D

parent[A] = A
parent[B] = A
parent[C] = A
parent[D] = C
~~~

`find(D)` đi theo cha:

\[
D\rightarrow C\rightarrow A
\]

và trả về A.

Đại diện là một mã nhận diện nội bộ của nhóm. Nó không nhất thiết là phần tử nhỏ nhất, phần tử được tạo sớm nhất hay một ID có ý nghĩa nghiệp vụ.

### 3.3. `union(a, b)`: hợp nhất hai nhóm

Để hợp nhất nhóm chứa a và nhóm chứa b:

1. Tìm \(r_a=find(a)\).
2. Tìm \(r_b=find(b)\).
3. Nếu \(r_a=r_b\), hai phần tử đã ở cùng nhóm; không có gì để hợp nhất.
4. Nếu khác nhau, nối một root vào root kia để tạo một nhóm mới.

Ví dụ:

~~~text
Trước union(B, D):

Nhóm 1:       Nhóm 2:
    A             E
   / \           /
  B   C         D

Sau union(B, D):

                A
              / | \
             B  C  E
                   |
                   D
~~~

Sơ đồ chỉ minh họa ý tưởng hợp nhất. Cấu trúc cha thực tế được quyết định bởi quy tắc chọn root; DSU không cần giữ hình dạng cây như hình vẽ.

### 3.4. `union` không nhất thiết thay đổi cấu trúc

Nếu `find(a) == find(b)`, hai phần tử đã thuộc cùng một nhóm. Gọi `union(a, b)` lần nữa không làm giảm số nhóm và không tạo chu trình mới trong rừng cây.

Một API hữu ích trả về:

- `True` nếu hai nhóm khác nhau và vừa được hợp nhất.
- `False` nếu chúng đã ở cùng nhóm.

Giá trị trả về này rất hữu ích trong Kruskal để biết cạnh vừa xét có nối hai thành phần khác nhau hay tạo chu trình.

## 4. Biểu diễn DSU bằng một rừng cây

### 4.1. Mảng parent

Với các phần tử được đánh số 0 đến n−1, DSU có thể dùng một mảng:

~~~python
parent = [0, 1, 2, 3, 4, 5]
~~~

Ban đầu mỗi phần tử là root của chính nó. Sau một số lần hợp nhất, ví dụ:

~~~python
parent = [0, 0, 0, 3, 3, 5]
~~~

các phần tử 0, 1, 2 thuộc cây gốc 0; 3, 4 thuộc cây gốc 3; 5 là một nhóm đơn.

Mỗi vị trí i lưu cha trực tiếp của i. Để tìm đại diện, lần theo `parent` cho tới khi gặp nút tự trỏ.

### 4.2. Rừng thay vì một cây duy nhất

Nếu tập U hiện được chia thành ba nhóm, cấu trúc có ba cây. Toàn bộ các cây tạo thành một **rừng (forest)**:

~~~text
       0             3             5
      / \            |
     1   2           4

Ba root: 0, 3, 5
Số thành phần: 3
~~~

Mỗi root đại diện cho một nhóm. Khi union hai nhóm, ta nối một root dưới root còn lại, nên số cây trong rừng giảm đi một.

### 4.3. Bất biến không có chu trình

Các liên kết parent phải tạo thành rừng có hướng về root:

- Mỗi nút có đúng một parent.
- Root tự trỏ tới chính nó.
- Từ mọi nút, lần theo parent cuối cùng cũng tới một root.
- Không có chu trình nhiều nút.

Nếu một lỗi cập nhật khiến A trỏ B và B trỏ A, `find` có thể lặp vô hạn. Do đó, khi hợp nhất, chỉ nối **root của cây này** vào **root của cây kia**, không nối tùy tiện hai nút bất kỳ.

### 4.4. Bất biến về đại diện

Mọi phần tử trong cùng một nhóm phải tìm được cùng root:

\[
a\text{ và }b\text{ cùng nhóm}
\iff find(a)=find(b).
\]

Đây là phép kiểm tra membership cốt lõi của DSU. Ta không cần so sánh toàn bộ thành viên của hai tập; chỉ cần tìm hai đại diện.

## 5. Hợp nhất ngây thơ và vấn đề cây cao

### 5.1. Luôn nối root thứ nhất dưới root thứ hai

Một cách đơn giản là:

~~~python
def union_naive(a, b):
    root_a = find(a)
    root_b = find(b)

    if root_a == root_b:
        return False

    parent[root_a] = root_b
    return True
~~~

Cách này đúng về mặt phân hoạch, nhưng không kiểm soát chiều cao. Nếu các lần union tạo chuỗi root nối tiếp nhau, cây có thể cao tuyến tính:

~~~text
0
 \
  1
   \
    2
     \
      3
       \
        4
~~~

`find(4)` có thể phải đi qua nhiều liên kết. Với n phần tử, một lần find có thể O(n) trong trường hợp xấu.

### 5.2. Vì sao hình dạng cây quan trọng?

`find(x)` đi qua số liên kết parent từ x tới root. Đường càng dài thì càng tốn thời gian. DSU không cần cây cân bằng theo chiều cao chính xác như AVL; nó chỉ cần giữ cây nông để tìm đại diện nhanh.

Hai tối ưu tiêu chuẩn giải quyết vấn đề này:

- **Union by size/rank:** khi hợp nhất, gắn cây nhỏ hơn dưới cây lớn hơn.
- **Path compression:** khi tìm root, rút ngắn các đường đi bằng cách cho các nút trỏ thẳng về root.

## 6. Union by size: gắn cây nhỏ dưới cây lớn

### 6.1. Ý tưởng

Ta duy trì `size[root]`, là số phần tử trong nhóm mà root đại diện.

Khi hợp nhất hai root:

- Nếu cây A nhỏ hơn cây B, nối root A dưới root B.
- Nếu cây B nhỏ hơn cây A, nối root B dưới root A.
- Nếu bằng nhau, có thể chọn một root làm cha và cộng kích thước.

Ví dụ:

~~~text
Cây A có 2 phần tử:       Cây B có 4 phần tử:

       A                         D
      /                         / \
     B                         E   F
                                  /
                                 G

Nối cây nhỏ A dưới cây lớn D.
~~~

### 6.2. Vì sao union by size giới hạn chiều cao O(log n)?

Xét một nút x chỉ tăng độ sâu khi root của cây chứa x bị nối xuống dưới một root khác. Theo union by size, cây mới nhận x phải có kích thước ít nhất gấp đôi cây cũ:

\[
size_{new}\ge 2\cdot size_{old}.
\]

Mỗi lần độ sâu của x tăng thêm một, kích thước nhóm chứa x ít nhất tăng gấp đôi. Với tổng cộng n phần tử, điều này chỉ có thể xảy ra tối đa \(\lfloor\log_2 n\rfloor\) lần.

Vì vậy chiều cao cây không vượt quá O(log n) nếu chỉ dùng union by size, kể cả chưa có path compression.

### 6.3. Chỉ size của root có ý nghĩa

Sau khi root B được nối dưới root A:

- `size[A]` được cập nhật thành tổng kích thước.
- `size[B]` không còn là kích thước nhóm hiện tại vì B không còn là root.

Ta chỉ đọc `size` tại các root. Không cần cập nhật size của mọi nút trong cây.

## 7. Union by rank: dùng hạng thay cho kích thước

Một tối ưu tương tự là union by rank.

- `rank[root]` là một cận trên liên quan tới chiều cao của cây.
- Khi hai root có rank khác nhau, gắn root rank thấp dưới root rank cao.
- Khi hai rank bằng nhau, chọn một root làm cha và tăng rank của root mới thêm một.

Rank không phải lúc nào cũng bằng chiều cao thực sau khi path compression. Path compression có thể làm cây thấp hơn nhưng rank không giảm; nó vẫn đóng vai trò thước đo để quyết định hợp nhất.

### 7.1. So sánh size và rank

| Tiêu chí | Union by size | Union by rank |
| --- | --- | --- |
| Thông tin lưu | Số phần tử ở mỗi root | Hạng ở mỗi root |
| Khi hai root khác nhau | Cây nhỏ xuống dưới cây lớn | Rank thấp xuống dưới rank cao |
| Khi bằng nhau | Cộng size | Tăng rank root mới |
| Ý nghĩa dễ hiểu | Kích thước nhóm thực | Cận trên cấu trúc chiều cao |
| Kết hợp path compression | Hiệu quả | Hiệu quả |

Hai chiến lược đều đạt bảo đảm độ phức tạp rất tốt khi kết hợp path compression. Trong bài thực hành, union by size thường dễ giải thích vì size còn hữu ích để trả lời số phần tử trong một nhóm.

Không cần đồng thời lưu cả size và rank nếu ứng dụng không dùng cả hai loại thông tin.

## 8. Path compression: nén đường đi khi find

### 8.1. Trước khi nén

Giả sử một phần tử nằm sâu trong cây:

~~~text
A
|
B
|
C
|
D
|
E

find(E) đi E -> D -> C -> B -> A
~~~

`find(E)` phải đi qua bốn liên kết parent.

### 8.2. Sau khi nén đường đi

Khi đã tìm được root A, ta có thể cập nhật các nút trên đường đi để trỏ thẳng về A:

~~~text
      A
   / / \ \
  B C   D E

find(E) lần sau chỉ cần một bước.
~~~

Đây là **path compression**. Nó không thay đổi phần tử thuộc nhóm nào; nó chỉ thay đổi cách biểu diễn parent để lần tìm sau nhanh hơn.

### 8.3. Cài đặt đệ quy

~~~python
def find(x):
    if parent[x] != x:
        parent[x] = find(parent[x])
    return parent[x]
~~~

Dòng gán `parent[x] = find(parent[x])` làm cho x trỏ trực tiếp tới root sau khi lời gọi đệ quy hoàn tất.

### 8.4. Cài đặt lặp hai lượt

Có thể tránh đệ quy bằng hai lượt:

1. Đi lên để tìm root.
2. Đi lại đường cũ, đổi parent của từng nút thành root.

~~~python
def find(x):
    root = x

    while parent[root] != root:
        root = parent[root]

    while parent[x] != x:
        next_node = parent[x]
        parent[x] = root
        x = next_node

    return root
~~~

Cách lặp hữu ích khi muốn tránh độ sâu call stack và làm rõ thời điểm cập nhật các liên kết.

### 8.5. Path halving và path splitting

Ngoài nén toàn bộ đường đi, còn có các biến thể:

- **Path halving:** mỗi bước cho nút hiện tại nhảy lên ông của nó.
- **Path splitting:** trong khi đi lên, cập nhật parent của mỗi nút đã thăm thành root hoặc parent tiếp theo theo biến thể cài đặt.

Các biến thể này cũng giảm chiều dài đường đi và thường được dùng trong triển khai hiệu năng cao. Bài thực hành sẽ dùng path compression hai lượt vì dễ kiểm chứng.

## 9. Cài đặt DSU hoàn chỉnh bằng Python

Ví dụ dưới đây dùng các phần tử số nguyên từ 0 đến n−1, union by size và path compression lặp.

### 9.1. Lớp DisjointSet

~~~python
class DisjointSet:
    def __init__(self, n):
        if n < 0:
            raise ValueError("n phải không âm")

        self.parent = list(range(n))
        self.size = [1] * n
        self.component_count = n

    def _check(self, x):
        if not isinstance(x, int) or not 0 <= x < len(self.parent):
            raise IndexError(f"phần tử ngoài miền: {x}")

    def find(self, x):
        self._check(x)

        # Lượt 1: tìm root.
        root = x
        while self.parent[root] != root:
            root = self.parent[root]

        # Lượt 2: nén mọi nút trên đường về root.
        while self.parent[x] != x:
            next_node = self.parent[x]
            self.parent[x] = root
            x = next_node

        return root

    def union(self, a, b):
        root_a = self.find(a)
        root_b = self.find(b)

        if root_a == root_b:
            return False

        # Gắn cây nhỏ hơn dưới cây lớn hơn.
        if self.size[root_a] < self.size[root_b]:
            root_a, root_b = root_b, root_a

        self.parent[root_b] = root_a
        self.size[root_a] += self.size[root_b]
        self.component_count -= 1

        return True

    def connected(self, a, b):
        return self.find(a) == self.find(b)

    def component_size(self, x):
        root = self.find(x)
        return self.size[root]

    def count(self):
        return self.component_count
~~~

### 9.2. Dùng thử

~~~python
dsu = DisjointSet(6)

assert dsu.count() == 6

assert dsu.union(0, 1) is True
assert dsu.union(1, 2) is True
assert dsu.union(3, 4) is True

assert dsu.connected(0, 2) is True
assert dsu.connected(0, 4) is False
assert dsu.component_size(1) == 3
assert dsu.component_size(4) == 2
assert dsu.count() == 3

# Hai phần tử đã cùng nhóm: không giảm số thành phần.
assert dsu.union(0, 2) is False
assert dsu.count() == 3

assert dsu.union(2, 4) is True
assert dsu.connected(0, 3) is True
assert dsu.component_size(3) == 5
assert dsu.count() == 2
~~~

Lưu ý: đại diện có thể là 0, 1 hoặc 2 tùy thứ tự hợp nhất và quy tắc size. Không nên viết kiểm thử yêu cầu `find(0) == 0` trừ khi thuật toán có quy định cố định root. Nên kiểm tra hai phần tử cùng nhóm có cùng đại diện, và số lượng/kích thước nhóm đúng.

### 9.3. Lấy danh sách các nhóm

DSU thường tối ưu cho find/union, không tối ưu cho việc liệt kê thành viên của một nhóm. Nếu cần tạo snapshot các nhóm hiện tại, có thể duyệt mọi phần tử và gom theo root:

~~~python
def all_groups(dsu):
    groups = {}

    for x in range(len(dsu.parent)):
        root = dsu.find(x)
        groups.setdefault(root, []).append(x)

    return list(groups.values())
~~~

Ví dụ:

~~~python
dsu = DisjointSet(5)
dsu.union(0, 1)
dsu.union(3, 4)

groups = all_groups(dsu)

# Các nhóm là {0,1}, {2}, {3,4}; thứ tự nhóm có thể khác.
assert {frozenset(group) for group in groups} == {
    frozenset({0, 1}),
    frozenset({2}),
    frozenset({3, 4}),
}
~~~

Việc liệt kê cần duyệt n phần tử và gọi find; chi phí tổng thể O(n α(n)) theo chuỗi thao tác tối ưu. Kết quả là một snapshot dạng list, không phải cấu trúc nhóm được DSU duy trì riêng.

## 10. Quản lý phần tử có nhãn tùy ý

Trong ví dụ trước, phần tử là số nguyên liên tiếp. Ứng dụng có thể dùng tên máy, mã tài khoản hoặc chuỗi ID.

Có thể ánh xạ nhãn sang chỉ số:

~~~python
labels = ["server-A", "server-B", "server-C"]
index = {label: i for i, label in enumerate(labels)}

dsu = DisjointSet(len(labels))

dsu.union(index["server-A"], index["server-B"])

same_group = dsu.connected(
    index["server-A"],
    index["server-B"],
)
~~~

Nếu tập phần tử được biết trước, cách ánh xạ này giữ DSU ở dạng mảng gọn. Nếu phần tử xuất hiện động, có thể dùng dictionary để cấp chỉ số mới khi gặp nhãn chưa có:

1. Kiểm tra nhãn trong `index`.
2. Nếu chưa có, cấp một chỉ số mới và tạo singleton.
3. Dùng chỉ số đó cho find/union.

Một triển khai DSU động cần mở rộng `parent` và `size` an toàn; không nên tự ý truy cập một nhãn chưa được đăng ký rồi coi nó là phần tử hợp lệ.

## 11. Ứng dụng 1: kiểm tra kết nối trong mạng

Giả sử có n máy tính và các kết nối vô hướng được thêm dần. Ta muốn trả lời:

> Hai máy u và v có đang nằm trong cùng một mạng liên thông không?

Mỗi máy là một phần tử. Mỗi kết nối mới giữa u và v tương ứng:

~~~python
dsu.union(u, v)
~~~

Truy vấn:

~~~python
dsu.connected(u, v)
~~~

Nếu hai máy có cùng root, chúng nằm trong cùng thành phần liên thông, có thể thông qua một chuỗi nhiều kết nối.

### 11.1. Ví dụ

Các cạnh được thêm theo thứ tự:

~~~text
(0, 1)
(1, 2)
(3, 4)
(2, 4)
~~~

Sau ba cạnh đầu:

~~~text
Nhóm A: {0, 1, 2}
Nhóm B: {3, 4}
Nhóm C: {5}
~~~

Sau cạnh (2, 4):

~~~text
Nhóm mới: {0, 1, 2, 3, 4}
Nhóm còn lại: {5}
~~~

Lúc này `connected(0, 3)` là True vì tồn tại đường đi 0—1—2—4—3 trong mạng vô hướng.

### 11.2. DSU không lưu đường đi

DSU trả lời hai đỉnh có cùng thành phần hay không, nhưng không lưu sẵn đường đi cụ thể từ u tới v. Nếu cần in ra chuỗi máy trung gian hoặc tìm đường ngắn nhất, phải dùng BFS, DFS hoặc thuật toán đường đi phù hợp trên đồ thị gốc.

## 12. Ứng dụng 2: phát hiện chu trình trong đồ thị vô hướng

Khi xử lý một cạnh (u, v) của đồ thị vô hướng:

- Nếu `find(u) == find(v)`, hai đầu cạnh đã thuộc cùng thành phần. Thêm cạnh này sẽ tạo chu trình trong đồ thị đang xét (giả sử cạnh không phải một trường hợp đặc biệt được loại bỏ theo định nghĩa bài toán).
- Nếu khác nhau, cạnh nối hai thành phần; gọi union để hợp nhất.

~~~python
def has_cycle_undirected(n, edges):
    dsu = DisjointSet(n)

    for u, v in edges:
        if not dsu.union(u, v):
            return True

    return False
~~~

Ví dụ:

~~~python
assert has_cycle_undirected(
    3,
    [(0, 1), (1, 2), (2, 0)],
) is True

assert has_cycle_undirected(
    4,
    [(0, 1), (1, 2), (2, 3)],
) is False
~~~

DSU phù hợp với đồ thị vô hướng khi cạnh được xét tăng dần. Nó không trực tiếp phát hiện chu trình có hướng; bài toán chu trình có hướng cần thuật toán khác như DFS với trạng thái màu hoặc thuật toán topo.

## 13. Ứng dụng 3: Kruskal tìm cây khung nhỏ nhất

Thuật toán Kruskal tìm **minimum spanning tree (MST)** của đồ thị vô hướng có trọng số:

1. Sắp xếp các cạnh theo trọng số tăng dần.
2. Khởi tạo mỗi đỉnh là một thành phần riêng.
3. Duyệt cạnh theo thứ tự.
4. Nếu hai đầu cạnh đang ở hai thành phần khác nhau, thêm cạnh vào MST và union hai thành phần.
5. Dừng khi đã chọn n−1 cạnh nếu đồ thị liên thông.

~~~python
def kruskal(n, edges):
    # edges gồm các bộ (weight, u, v).
    edges = sorted(edges)
    dsu = DisjointSet(n)

    mst = []
    total_weight = 0

    for weight, u, v in edges:
        if dsu.union(u, v):
            mst.append((u, v, weight))
            total_weight += weight

            if len(mst) == n - 1:
                break

    return mst, total_weight
~~~

Trong Kruskal, `union` trả True nếu cạnh nối hai thành phần khác nhau. Nếu trả False, cạnh tạo chu trình với các cạnh đã chọn và bị bỏ qua.

### 13.1. Ví dụ

~~~python
edges = [
    (1, 0, 1),
    (4, 0, 2),
    (2, 1, 2),
    (5, 1, 3),
    (3, 2, 3),
]

mst, total = kruskal(4, edges)

assert total == 6
assert len(mst) == 3
~~~

Các cạnh được chọn có trọng số 1, 2 và 3, tổng bằng 6. DSU giúp kiểm tra nhanh việc thêm cạnh có nối hai thành phần khác nhau hay không.

Độ phức tạp Kruskal chủ yếu là sắp xếp cạnh O(E log E); các thao tác DSU trên E cạnh tốn O(E α(V)) khấu hao. Với đồ thị lớn, bước sắp xếp thường chi phối.

## 14. DSU so với BFS/DFS và các cấu trúc khác

| Nhu cầu | DSU | BFS/DFS |
| --- | --- | --- |
| Thêm cạnh vô hướng | Union hai thành phần | Cập nhật đồ thị |
| Hỏi hai đỉnh có liên thông không sau nhiều lần thêm cạnh | Rất phù hợp | Có thể phải duyệt lại đồ thị |
| Tìm đường đi cụ thể | Không hỗ trợ trực tiếp | Có |
| Tìm đường đi ngắn nhất không trọng số | Không | BFS |
| Tách/xóa cạnh rồi duy trì liên thông | DSU cơ bản không hỗ trợ | Có thể chạy lại hoặc dùng cấu trúc động chuyên biệt |
| Xử lý đồ thị có hướng | Không mô hình hóa reachability | DFS/BFS phù hợp |

Nếu đồ thị tĩnh và chỉ cần một lần tìm tất cả thành phần liên thông, BFS/DFS là lựa chọn tự nhiên với O(V+E). Nếu cạnh được thêm liên tục và có nhiều truy vấn liên thông xen kẽ, DSU thường hiệu quả hơn vì mỗi thao tác có chi phí khấu hao gần hằng số.

DSU và BFS/DFS giải quyết những câu hỏi khác nhau. DSU rất mạnh cho **kết nối theo thành phần**, nhưng không thay thế thuật toán duyệt đồ thị khi cần đường đi, khoảng cách hoặc reachability có hướng.

## 15. Độ phức tạp thời gian và bộ nhớ

Gọi n là số phần tử và m là tổng số thao tác sau khởi tạo.

### 15.1. Không tối ưu

Nếu luôn nối root theo một hướng tùy ý, cây có thể cao O(n). Khi đó find có thể O(n) worst-case; một chuỗi nhiều thao tác có thể rất chậm.

### 15.2. Chỉ union by size/rank

Union by size/rank bảo đảm chiều cao cây O(log n). Do đó:

- `find`: O(log n) worst-case.
- `union`: O(log n) worst-case vì cần một số lần find.
- `connected`: O(log n) worst-case cho hai lần find, vẫn O(log n).

### 15.3. Kết hợp union by size/rank và path compression

Khi dùng cả hai kỹ thuật, một chuỗi m thao tác trên n phần tử có tổng thời gian:

\[
O(m\alpha(n))
\]

ngoài chi phí khởi tạo O(n). \(\alpha(n)\) là **hàm Ackermann ngược**, tăng cực kỳ chậm; với mọi kích thước dữ liệu thực tế thường gặp, giá trị này rất nhỏ.

Nên hiểu đây là **độ phức tạp khấu hao của chuỗi thao tác**, không phải cam kết mỗi lời gọi find riêng lẻ luôn đúng O(1). Một thao tác cụ thể vẫn có thể đi qua một số liên kết, nhưng tổng chi phí trên cả chuỗi được giới hạn rất chặt.

### 15.4. Bảng tổng hợp

| Thao tác | DSU ngây thơ | Union by size/rank | Kết hợp size/rank + path compression |
| --- | --- | --- | --- |
| Khởi tạo n phần tử | O(n) | O(n) | O(n) |
| Find | O(n) worst-case | O(log n) worst-case | O(α(n)) khấu hao |
| Union | O(n) worst-case | O(log n) worst-case | O(α(n)) khấu hao |
| Connected | O(n) worst-case | O(log n) worst-case | O(α(n)) khấu hao |
| Bộ nhớ | O(n) | O(n) | O(n) |

Bảng dùng cận tổng quát, không tính chi phí của ứng dụng bên ngoài như sắp xếp cạnh trong Kruskal hoặc lưu danh sách kề của đồ thị.

### 15.5. Bộ nhớ

DSU cơ bản dùng hai mảng `parent` và `size` hoặc `rank`, mỗi mảng O(n). Vì vậy bộ nhớ phụ là O(n). Không cần lưu danh sách thành viên đầy đủ trong từng nhóm để thực hiện find/union.

## 16. Những giới hạn quan trọng của DSU

DSU được tối ưu cho thao tác **hợp nhất**, không phải mọi thay đổi có thể xảy ra trên một phân hoạch.

### 16.1. Không hỗ trợ tách nhóm trực tiếp

Giả sử:

~~~text
Trước:
{A, B, C, D}

Muốn xóa quan hệ B—C để tách:
{A, B} và {C, D}
~~~

DSU cơ bản không biết liên kết parent nào tương ứng với cạnh B—C trong đồ thị gốc. Cây parent chỉ là cấu trúc đại diện nội bộ, không phải danh sách cạnh của đồ thị.

Path compression còn thay đổi nhiều parent pointer, nên không thể “đảo ngược một union gần nhất” bằng cách sửa một liên kết đơn giản.

Nếu cần xóa cạnh và duy trì liên thông động, phải dùng thuật toán dynamic connectivity chuyên biệt, offline processing với rollback DSU trong một số bài toán, hoặc cấu trúc đồ thị động phức tạp hơn.

### 16.2. Không lưu đường đi hay cấu trúc đồ thị gốc

Sau khi union các cặp phần tử, DSU chỉ giữ thông tin thành phần. Nó không lưu:

- Cạnh nào đã nối hai phần tử.
- Có bao nhiêu đường đi giữa hai đỉnh.
- Đường đi nào là ngắn nhất.
- Cấu trúc hình học hay thứ tự của các cạnh.

Nếu cần những thông tin đó, phải lưu thêm đồ thị hoặc metadata phù hợp.

### 16.3. Thành phần không đồng nghĩa với reachability có hướng

DSU mô hình hóa quan hệ tương đương, đặc biệt là kết nối vô hướng. Reachability trong đồ thị có hướng không phải quan hệ đối xứng: có thể đi từ A tới B nhưng không đi từ B tới A. Không thể dùng DSU cơ bản để trả lời reachability có hướng.

### 16.4. Chỉ thêm quan hệ, không tự xóa quan hệ

Một khi hai nhóm đã union, DSU xem chúng là một nhóm cho tới khi cấu trúc được khởi tạo lại hoặc dùng một thuật toán khác. Đây là giả định thiết kế cốt lõi, không phải thiếu sót có thể sửa bằng một thao tác undo đơn giản sau path compression.

## 17. Mở rộng: lưu thêm thông tin cho mỗi thành phần

DSU có thể duy trì metadata ở root. Khi hai root hợp nhất, ta gộp metadata tương ứng.

Ví dụ `size[root]` đã lưu số phần tử trong nhóm. Các metadata khác có thể là:

- Tổng trọng số của thành phần.
- Giá trị nhỏ nhất/lớn nhất.
- Số cạnh được thêm vào thành phần.
- Số lượng đỉnh theo một loại.
- Cờ cho biết thành phần có thuộc tính nào đó.

Quy tắc chung:

1. Chỉ đọc metadata tại root.
2. Khi union hai root, chọn root mới theo size/rank.
3. Gộp metadata của root bị nối vào root còn lại.
4. Không cập nhật metadata của mọi nút trong nhóm.

Một số bài toán nâng cao dùng **weighted DSU** để lưu chênh lệch/quan hệ giữa nút và parent, hoặc DSU có parity để kiểm tra tính hai phía (bipartite) trong một số mô hình thêm cạnh. Đây là biến thể có bất biến bổ sung; không nên áp dụng công thức DSU cơ bản mà bỏ qua metadata trên đường đi.

## 18. Những lỗi tư duy thường gặp

**Lỗi 1 — Nghĩ DSU lưu danh sách thành viên đầy đủ.** DSU cơ bản lưu parent forest và tìm đại diện; danh sách nhóm chỉ được dựng khi cần.

**Lỗi 2 — Gọi union trên hai nút rồi nối trực tiếp chúng.** Phải tìm root trước và nối root với root để giữ cấu trúc rừng.

**Lỗi 3 — Nghĩ representative là phần tử nhỏ nhất.** Root được chọn theo union policy; nó không mang ý nghĩa thứ tự nghiệp vụ.

**Lỗi 4 — Đếm số nhóm bằng số phần tử.** Mỗi lần union thành công giảm component count một; union hai phần tử đã cùng nhóm không giảm.

**Lỗi 5 — Bỏ path compression.** Cây có thể còn nhiều đường đi dài; find lặp lại tốn thời gian.

**Lỗi 6 — Chỉ dùng path compression mà không kiểm soát union.** Nên kết hợp union by size/rank để có bảo đảm hiệu năng mạnh và dễ phân tích.

**Lỗi 7 — Cập nhật size ở mọi nút.** Chỉ size của root là có ý nghĩa; sau union cập nhật root mới.

**Lỗi 8 — Coi rank là chiều cao thực.** Sau path compression, rank có thể lớn hơn chiều cao thực; nó là metadata phục vụ lựa chọn root.

**Lỗi 9 — Gọi union lặp làm giảm component count.** Nếu hai root bằng nhau, union trả False và không đổi số nhóm.

**Lỗi 10 — Dùng DSU để tìm đường đi.** DSU chỉ trả lời cùng thành phần; cần BFS/DFS để dựng đường đi.

**Lỗi 11 — Dùng DSU cho đồ thị có hướng.** Quan hệ liên thông vô hướng là tương đương; reachability có hướng không đối xứng.

**Lỗi 12 — Nghĩ có thể xóa một cạnh bằng cách sửa parent.** Parent forest không phải đồ thị gốc; DSU cơ bản không hỗ trợ split component.

**Lỗi 13 — Nhầm độ phức tạp khấu hao với worst-case từng thao tác.** \(O(\alpha(n))\) mô tả tổng chi phí khấu hao trên chuỗi thao tác tối ưu.

**Lỗi 14 — Quên đăng ký phần tử trước khi find/union.** Mỗi phần tử phải thuộc universe đã khởi tạo; nhãn động cần được cấp chỉ số và tạo singleton trước.

## 19. Bài tập vận dụng có đáp án

Dùng tập phần tử:

\[
U=\{0,1,2,3,4,5\}.
\]

### Bài 1 — Phân hoạch ban đầu

Ngay sau `DisjointSet(6)`, có bao nhiêu nhóm?

**Đáp án:** 6 nhóm đơn: {0}, {1}, {2}, {3}, {4}, {5}.

### Bài 2 — Hợp nhất nhóm

Thực hiện `union(0,1)`, `union(1,2)`, `union(3,4)`. Có bao nhiêu thành phần?

**Đáp án:** 3: {0,1,2}, {3,4}, {5}.

### Bài 3 — Kiểm tra kết nối

Sau các thao tác ở bài 2, `connected(0,2)` và `connected(0,4)` trả gì?

**Đáp án:** True và False.

### Bài 4 — Union lặp

Gọi `union(0,2)` khi 0 và 2 đã cùng nhóm. Điều gì xảy ra?

**Đáp án:** Trả False; phân hoạch và component count không thay đổi.

### Bài 5 — Ý nghĩa của root

Nếu `find(4)` trả 3, có thể kết luận phần tử nhỏ nhất trong nhóm là 3 không?

**Đáp án:** Không. 3 chỉ là representative được chọn bởi union policy; root có thể thay đổi sau những lần hợp nhất khác.

### Bài 6 — Vì sao nối root?

Tại sao `union(a,b)` phải gọi find trước khi thay parent?

**Đáp án:** Vì cần nối hai cây đại diện cho hai nhóm. Nối tùy ý hai nút không phải root có thể phá cấu trúc phân hoạch hoặc tạo liên kết không đúng.

### Bài 7 — Union by size

Một cây có 3 phần tử và cây khác có 8 phần tử. Theo union by size, root của cây nào nên làm cha?

**Đáp án:** Root của cây 8 phần tử; cây nhỏ hơn được nối dưới cây lớn hơn.

### Bài 8 — Path compression

Đường đi E → D → C → A. Sau `find(E)` với full path compression, parent của E, D, C sẽ là gì?

**Đáp án:** Cả ba trỏ trực tiếp tới A.

### Bài 9 — Cận chiều cao union by size

Vì sao một nút chỉ có thể tăng độ sâu O(log n) lần khi dùng union by size?

**Đáp án:** Mỗi lần nó tăng độ sâu, kích thước thành phần chứa nó ít nhất gấp đôi. Kích thước không vượt n nên số lần gấp đôi là O(log n).

### Bài 10 — Phát hiện chu trình

Đồ thị vô hướng có các cạnh (0,1), (1,2), (2,0). Cạnh nào khiến DSU phát hiện chu trình?

**Đáp án:** Khi xét (2,0), hai đầu đã cùng thành phần nhờ hai cạnh trước; union trả False và cạnh này tạo chu trình.

### Bài 11 — Kruskal

Trong Kruskal, vì sao chỉ thêm cạnh khi `union(u,v)` trả True?

**Đáp án:** Khi hai đầu ở hai thành phần khác nhau, cạnh nối chúng mà không tạo chu trình. Nếu union trả False, thêm cạnh sẽ tạo chu trình trong rừng cạnh đã chọn.

### Bài 12 — DSU hay BFS?

Một đồ thị tĩnh cần tìm đường đi ngắn nhất theo số cạnh giữa hai đỉnh. DSU có đủ không?

**Đáp án:** Không. DSU chỉ trả lời cùng thành phần; BFS tìm đường đi ngắn nhất trong đồ thị không trọng số.

### Bài 13 — Xóa cạnh

Sau khi union A và B, có thể gọi `split(A,B)` để tách hai nhóm trong DSU cơ bản không?

**Đáp án:** Không. DSU không lưu quan hệ cạnh gốc và không hỗ trợ xóa/split trực tiếp. Cần cấu trúc hoặc thuật toán dynamic connectivity khác.

### Bài 14 — Độ phức tạp

Kết hợp union by size và path compression, m thao tác trên n phần tử có tổng thời gian khấu hao nào (không tính chi phí khởi tạo)?

**Đáp án:** \(O(m\alpha(n))\). Khởi tạo n phần tử tốn O(n).

## 20. Quy trình áp dụng DSU

Khi gặp bài toán “các phần tử có thuộc cùng nhóm không?”, hãy kiểm tra:

1. **Universe:** Tập phần tử nào được quản lý? Cố định từ đầu hay xuất hiện động?
2. **Quan hệ:** Quan hệ có phản xạ, đối xứng và bắc cầu không? Nếu không, DSU cơ bản có thể không phù hợp.
3. **Cập nhật:** Hệ thống chỉ thêm quan hệ/hợp nhất nhóm hay cần xóa quan hệ và tách nhóm?
4. **Truy vấn:** Chỉ cần kiểm tra cùng thành phần, đếm nhóm, kích thước nhóm hay cần đường đi cụ thể?
5. **Tối ưu:** Dùng union by size/rank kết hợp path compression.
6. **Metadata:** Nếu cần size/tổng/min/max, lưu ở root và gộp khi union.
7. **Độ phức tạp:** Phân biệt O(α(n)) khấu hao với cận worst-case của một lời gọi riêng.
8. **Kiểm thử:** Bao gồm union lặp, phần tử đơn, nhóm lớn, nhãn ngoài miền và số thành phần.
9. **Chọn thuật toán thay thế:** Dùng BFS/DFS nếu cần đường đi; dùng dynamic connectivity nếu phải xóa cạnh.
10. **Giữ dữ liệu gốc:** Nếu cần truy vấn đường đi hoặc khôi phục đồ thị, lưu cạnh/danh sách kề riêng; DSU không thay thế đồ thị.

## 21. Tổng kết

**Disjoint Set Union** quản lý một phân hoạch của tập phần tử thành những nhóm đôi một rời nhau. Ba thao tác nền tảng là:

- `make_set(x)`: tạo nhóm đơn chứa x.
- `find(x)`: trả về đại diện của nhóm chứa x.
- `union(a,b)`: hợp nhất hai nhóm nếu chúng khác nhau.

DSU biểu diễn các nhóm bằng một **rừng cây parent**. Root của mỗi cây là đại diện; hai phần tử thuộc cùng nhóm khi và chỉ khi chúng có cùng root. Union by size/rank giữ cây nông, còn path compression rút ngắn các đường đi trong mỗi lần find.

Khi kết hợp hai kỹ thuật, một chuỗi m thao tác trên n phần tử có thời gian khấu hao \(O(m\alpha(n))\), bộ nhớ O(n). DSU đặc biệt phù hợp cho kết nối vô hướng tăng dần, kiểm tra chu trình và thuật toán Kruskal.

Giới hạn cần nhớ: DSU cơ bản **hợp nhất tốt nhưng không tách nhóm**. Nó cũng không lưu đường đi cụ thể và không giải quyết reachability có hướng. Chọn DSU khi bài toán thật sự là quản lý các thành phần tương đương được hợp nhất theo thời gian; chọn BFS/DFS hoặc cấu trúc động khác khi cần những truy vấn mà parent forest không thể trả lời.
