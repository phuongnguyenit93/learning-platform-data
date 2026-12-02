# Chi phí khấu hao với hàm nghịch đảo Ackermann

**Disjoint Set Union (DSU)**, còn gọi là *Union-Find*, quản lý các phần tử được chia thành những tập hợp rời nhau. Hai thao tác cốt lõi là tìm đại diện của một tập (find) và hợp nhất hai tập (union). Khi kết hợp **union by rank** (hoặc union by size) với **path compression**, một chuỗi thao tác có chi phí khấu hao gần như hằng số: O(α(n)) mỗi thao tác, trong đó α là hàm nghịch đảo Ackermann.

Kết quả này đặc biệt đáng chú ý vì hàm Ackermann tăng nhanh đến mức hàm nghịch đảo của nó tăng cực kỳ chậm. Với mọi kích thước dữ liệu có thể gặp trong thực tế, α(n) chỉ là một số nguyên nhỏ. Tuy nhiên, O(α(n)) là một bảo đảm **khấu hao trên cả chuỗi thao tác**, không có nghĩa mỗi lần find luôn tốn O(1) trong trường hợp xấu.

Bài học giải thích vì sao hai tối ưu của DSU phối hợp hiệu quả, cách định nghĩa α(n), ý nghĩa của phân tích khấu hao, và cách cài đặt iterative path compression cùng union by rank.

Sau bài học, bạn có thể:

1. Mô tả cấu trúc rừng cây mà DSU dùng để biểu diễn các tập hợp.
2. Giải thích union by rank và path compression duy trì các bất biến nào.
3. Phân biệt chiều cao cây O(log n) với chi phí khấu hao O(α(n)).
4. Hiểu hàm Ackermann tăng nhanh và α(n) là hàm nghịch đảo tăng rất chậm.
5. Phát biểu cận tổng O((n+q) α(n)) cho n phần tử và q thao tác find/union.
6. Phân biệt amortized bound với worst-case của một thao tác riêng lẻ.
7. Cài đặt DSU và áp dụng nó cho bài toán thành phần liên thông hoặc Kruskal.

## 1. DSU quản lý các tập hợp rời nhau

Giả sử có n phần tử. Ban đầu, mỗi phần tử nằm trong một tập riêng:

\[
\{0\},\{1\},\ldots,\{n-1\}.
\]

DSU hỗ trợ hai thao tác:

- **Find(x):** trả về đại diện (representative) của tập chứa x.
- **Union(x, y):** hợp nhất hai tập chứa x và y; nếu chúng đã cùng tập thì không cần thay đổi.

Trong cài đặt dạng rừng cây, mỗi tập là một cây có gốc. Mỗi nút lưu con trỏ parent; gốc tự trỏ tới chính nó. Đại diện của tập chính là gốc.

Ví dụ:

~~~text
Ban đầu:

0    1    2    3    4

Sau union(0, 1), union(2, 3):

  0       2       4
  |       |
  1       3

Các tập: {0, 1}, {2, 3}, {4}
~~~

Nếu gọi find(1), ta đi theo parent từ 1 lên 0 và nhận đại diện 0. Nếu gọi union(1, 3), ta tìm hai gốc rồi nối một gốc vào gốc còn lại.

### Các bất biến cơ bản

1. Parent pointer tạo thành một **rừng cây có gốc**, không có chu trình.
2. Mỗi gốc tự trỏ tới chính nó: parent[root] == root.
3. Mỗi phần tử thuộc đúng một cây, tương ứng một tập hợp.
4. Hai phần tử cùng tập khi và chỉ khi find(x) == find(y).
5. Union chỉ nối hai gốc khác nhau; nó không nối tùy tiện hai nút bất kỳ.

Các bất biến này là nền tảng để phân tích chiều cao và chi phí của find.

## 2. Cách hoạt động của find và union cơ bản

### Find không nén đường đi

Phiên bản cơ bản đi từ x qua các parent cho đến khi gặp gốc:

~~~text
find(x):
    while parent[x] != x:
        x = parent[x]
    return x
~~~

Nếu đường từ x tới gốc có k cạnh, thao tác cần O(k) thời gian. Với cây cao h, find tốn O(h).

### Union không có chiến lược chọn gốc

~~~text
union(x, y):
    rx = find(x)
    ry = find(y)
    if rx != ry:
        parent[rx] = ry
~~~

Nếu luôn nối gốc thứ nhất vào gốc thứ hai mà không xét kích thước hoặc rank, các phép union có thể tạo thành một đường dài:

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

Khi đó, find(0) phải đi qua nhiều parent pointer và có thể tốn O(n). DSU cần hai kỹ thuật phối hợp để tránh tình trạng này:

- **Union by rank/size** hạn chế chiều cao khi nối hai cây.
- **Path compression** rút ngắn các đường đi khi tìm đại diện.

## 3. Union by rank

Mỗi gốc có một giá trị rank, ban đầu bằng 0. Rank là một đại lượng dùng để quyết định cây nào nên làm con của cây nào. Nó **không nhất thiết là chiều cao thực tế** sau khi đã nén đường đi.

Khi hợp nhất hai gốc:

- Nếu rank của gốc A nhỏ hơn rank của B, nối A vào B.
- Nếu rank của gốc B nhỏ hơn rank của A, nối B vào A.
- Nếu hai rank bằng nhau, chọn một gốc làm cha, gốc kia làm con và tăng rank của gốc cha lên 1.

Mã giả:

~~~text
union(x, y):
    rx = find(x)
    ry = find(y)

    nếu rx == ry:
        return false

    nếu rank[rx] < rank[ry]:
        parent[rx] = ry
    ngược lại nếu rank[rx] > rank[ry]:
        parent[ry] = rx
    ngược lại:
        parent[ry] = rx
        rank[rx] = rank[rx] + 1

    return true
~~~

### Vì sao rank giới hạn chiều cao?

Ta chứng minh một gốc có rank r đại diện cho ít nhất 2^r phần tử:

- Ban đầu mỗi cây có một phần tử, rank 0; 1=2^0.
- Rank của gốc chỉ tăng khi hợp nhất hai cây có cùng rank r.
- Mỗi cây như vậy có ít nhất 2^r phần tử. Khi nối chúng, cây mới có ít nhất 2^(r+1) phần tử và rank mới là r+1.

Do đó:

\[
2^{rank(root)}\le size(root)\le n.
\]

Suy ra:

\[
rank(root)\le \lfloor\log_2 n\rfloor.
\]

Với union by rank, chiều cao cây không vượt quá O(log n) ngay cả khi chưa dùng path compression. Vì vậy một lần find riêng lẻ có worst-case O(log n) dưới chiến lược union by rank.

### Rank không phải chiều cao chính xác

Path compression có thể kéo nhiều nút lên gần gốc mà không giảm rank. Vì vậy, rank là **cận trên mang tính cấu trúc** được duy trì qua union, không phải phép đo chiều cao hiện tại. Khi một nút trở thành con, rank của cha luôn lớn hơn rank của nó; path compression chỉ đổi parent sang một tổ tiên có rank cao hơn, nên quan hệ này vẫn đúng.

## 4. Union by size là một lựa chọn khác

Thay vì lưu rank, ta có thể lưu kích thước cây tại gốc:

- Nối cây nhỏ hơn vào cây lớn hơn.
- Cập nhật kích thước gốc nhận thêm phần tử.
- Kích thước tại các nút không phải gốc có thể cũ; chỉ đọc size ở gốc.

Mã giả:

~~~text
union(x, y):
    rx = find(x)
    ry = find(y)
    nếu rx == ry:
        return false

    nếu size[rx] < size[ry]:
        đổi rx và ry

    parent[ry] = rx
    size[rx] = size[rx] + size[ry]
    return true
~~~

Lập luận chiều cao tương tự: mỗi lần một nút bị đẩy xuống thêm một mức, cây chứa nó phải được nối vào cây có kích thước ít nhất bằng nó. Kích thước tập chứa nút đó vì vậy ít nhất tăng gấp đôi. Một nút không thể tăng độ sâu quá floor(log₂ n) lần.

Union by rank và union by size là **hai chính sách thay thế nhau** để chọn gốc. Cả hai đều kết hợp tốt với path compression và cho cận khấu hao nghịch đảo Ackermann. Không cần đồng thời dùng rank và size để đạt bảo đảm chuẩn.

## 5. Path compression

Path compression (nén đường đi) được thực hiện trong find. Sau khi tìm thấy gốc, ta đổi parent của các nút trên đường đi để chúng trỏ thẳng tới gốc.

Trước khi gọi find(4):

~~~text
    0  (root)
    |
    1
    |
    2
    |
    3
    |
    4
~~~

Sau find(4) với full path compression:

~~~text
       0  (root)
    /  |  |  \
   1   2  3   4
~~~

Lần find tiếp theo trên 1, 2, 3 hoặc 4 chỉ cần một bước tới gốc.

### Cài đặt đệ quy

~~~python
def find(x):
    if parent[x] != x:
        parent[x] = find(parent[x])
    return parent[x]
~~~

Khi lời gọi đệ quy quay lui, mỗi nút trên đường đi được cập nhật để trỏ trực tiếp tới gốc.

### Cài đặt lặp hai lượt

~~~text
find(x):
    root = x
    while parent[root] != root:
        root = parent[root]

    while parent[x] != x:
        next_node = parent[x]
        parent[x] = root
        x = next_node

    return root
~~~

Lượt đầu tìm gốc. Lượt hai nén toàn bộ đường đi. Cách lặp tránh dùng stack đệ quy và thường thuận tiện trong môi trường giới hạn call stack.

### Nén đường đi có làm thay đổi tập hợp không?

Không. Path compression chỉ thay đổi cách các nút trỏ tới gốc; nó không nối hai cây khác nhau và không tách phần tử khỏi tập. Đại diện của mọi nút trên đường đi vẫn là cùng một gốc trước và sau find.

## 6. Kết hợp hai tối ưu

Union by rank giữ cây không quá cao khi hợp nhất; path compression làm những đường đi đã dùng trở nên ngắn hơn. Hai kỹ thuật giải quyết hai vấn đề khác nhau:

| Kỹ thuật | Thời điểm hoạt động | Tác dụng chính |
| --- | --- | --- |
| Union by rank | Khi union nối hai gốc | Tránh tạo cây cao không cần thiết |
| Union by size | Khi union nối hai gốc | Đưa cây nhỏ vào cây lớn |
| Path compression | Khi find đi qua parent pointer | Làm phẳng đường đi vừa truy cập |

Ví dụ một chuỗi thao tác:

~~~text
1. union(0, 1)
2. union(2, 3)
3. union(0, 2)
4. union(4, 5)
5. union(0, 4)
6. find(3)
7. find(5)
~~~

Các phép union chọn gốc dựa trên rank. Khi find(3) hoặc find(5) đi qua các nút trung gian, path compression rút ngắn các liên kết. Những truy vấn sau trong cùng tập có thể đi qua ít nút hơn.

### Bất biến rank tăng dọc parent pointer

Với union by rank:

- Nếu x không phải gốc, rank[x] < rank[parent[x]].
- Khi nén đường đi, parent mới của x là một tổ tiên có rank lớn hơn rank[x].
- Rank của một nút không giảm và chỉ tăng ở gốc khi hợp nhất hai cây có cùng rank.

Bất biến này là một phần quan trọng trong chứng minh khấu hao. Các parent pointer đi qua những mức rank tăng dần; path compression khiến một nút khó bị đi qua nhiều lần ở cùng một mức.

## 7. Hàm Ackermann tăng nhanh

Để phát biểu cận chặt cho chuỗi thao tác DSU với cả union by rank và path compression, phân tích lý thuyết dùng **hàm Ackermann**. Có nhiều cách định nghĩa hàm Ackermann hai tham số; ta dùng một biến thể đệ quy sau:

\[
A(0,j)=j+1
\]

\[
A(i,0)=A(i-1,1),\quad i\ge1
\]

\[
A(i,j)=A(i-1,A(i,j-1)),\quad i,j\ge1.
\]

Các mức i cao hơn lặp lại phép tăng trưởng của mức thấp hơn. Chỉ cần tăng i một chút, giá trị A có thể tăng cực nhanh.

Một vài giá trị đầu:

| i | A(i, i) |
| ---: | ---: |
| 1 | 3 |
| 2 | 7 |
| 3 | 61 |
| 4 | Một số cực lớn |

Các giá trị sau vượt xa những con số thường gặp trong tính toán. Đây là lý do hàm nghịch đảo của Ackermann tăng rất chậm.

## 8. Hàm nghịch đảo Ackermann α(n)

Với biến thể A đã định nghĩa ở phần trước, ta định nghĩa:

\[
\alpha(n)=\min\{i\ge1\mid A(i,i)\ge n\}.
\]

Nói cách khác, α(n) là chỉ số nhỏ nhất trên đường chéo của bảng Ackermann mà giá trị đạt ít nhất n. Vì A tăng cực nhanh theo i, chỉ cần i nhỏ để A(i,i) đạt tới những n rất lớn.

Theo quy ước này:

- Nếu n≤3, α(n)=1.
- Nếu 3<n≤7, α(n)=2.
- Nếu 7<n≤61, α(n)=3.
- Khi n lớn hơn 61, α tăng tiếp rất chậm.

Ví dụ, theo đúng quy ước này, α(1.000)=4: A(3,3)=61 chưa đủ, còn A(4,4) đã lớn hơn 1.000 rất nhiều.

### Vì sao sách có thể cho định nghĩa α khác?

Trong tài liệu thuật toán, có nhiều biến thể Ackermann và nhiều quy ước inverse Ackermann, chẳng hạn dùng một hàng/cột thay vì đường chéo, hoặc dịch chỉ số một vài mức. Các định nghĩa đó có thể cho giá trị khác nhau ở n nhỏ, nhưng đều biểu diễn cùng một tốc độ tăng cực chậm và dẫn tới cận DSU O(α(n)) theo nghĩa tiệm cận.

Khi làm bài tập hoặc đọc chứng minh, hãy kiểm tra định nghĩa α mà tài liệu đang dùng trước khi so sánh giá trị cụ thể. Kết quả quan trọng của DSU không phụ thuộc vào lựa chọn dịch chỉ số này.

### α(n) nhỏ đến mức nào?

Với mọi kích thước dữ liệu có ý nghĩa thực tế, α(n) vẫn là một số nguyên rất nhỏ. Theo các quy ước phổ biến, người ta thường nói α(n) không vượt quá 4 hoặc 5 trong mọi ứng dụng có thể triển khai. Con số chính xác phụ thuộc định nghĩa; điều quan trọng là α(n) tăng chậm hơn rất nhiều so với logarit.

Không nên diễn giải O(α(n)) là “bằng 1 chính xác” hoặc bỏ qua hoàn toàn chi phí. Đây là một cận tiệm cận giúp so sánh thuật toán; chi phí bộ nhớ, cache, nhánh điều kiện và cách biểu diễn vẫn có thể ảnh hưởng hiệu năng thực tế.

## 9. Cận khấu hao O(α(n))

Kết quả chuẩn của Tarjan cho cấu trúc DSU dùng union by rank (hoặc size) cùng path compression cho biết: với n phần tử và q thao tác find/union, tổng thời gian của chuỗi thao tác bị chặn bởi:

\[
O((n+q)\alpha(n)).
\]

Vì mỗi thao tác make-set tốn O(1), một số tài liệu gộp cả n lần khởi tạo vào số thao tác m và viết gọn O(m α(n)). Cách viết O((n+q) α(n)) làm rõ n lần tạo tập ban đầu và q thao tác tiếp theo.

Do đó, chi phí **khấu hao** trung bình trên mỗi thao tác sau khởi tạo là O(α(n)). Đây là một bảo đảm cho tổng chi phí của chuỗi thao tác, không phải kỳ vọng trên dữ liệu ngẫu nhiên.

### Bảng độ phức tạp

| Thao tác/cấu hình | Bảo đảm |
| --- | --- |
| make-set(x) | O(1) |
| find(x) với union by rank, chưa nén đường đi | O(log n) worst-case |
| find(x) với union by rank + path compression | O(α(n)) amortized |
| union(x, y) với hai tối ưu | O(α(n)) amortized (gồm hai lần find) |
| n make-set và q find/union | O((n+q) α(n)) tổng thời gian |
| Bộ nhớ | O(n) |

### Amortized không phải average-case

- **Worst-case:** chi phí lớn nhất của một thao tác riêng lẻ trong trạng thái được xét.
- **Average-case:** kỳ vọng theo một phân phối đầu vào/ngẫu nhiên được chỉ định.
- **Amortized:** giới hạn tổng chi phí trên mọi chuỗi thao tác hợp lệ; không cần giả định dữ liệu ngẫu nhiên.

Một lần find có thể đi qua O(log n) parent pointer nếu cây hiện tại cao. Sau đó path compression làm đường đi ngắn hơn, nên các lần gọi tiếp theo được hưởng lợi. Phân tích khấu hao tính cả chi phí cao ban đầu và lợi ích của những lần nén đường đi.

## 10. Trực giác chứng minh cận nghịch đảo Ackermann

Chứng minh đầy đủ của Tarjan dùng phân tích nhiều tầng và các hàm tăng nhanh kiểu Ackermann. Ta có thể hiểu trực giác mà không phải triển khai toàn bộ bất đẳng thức.

### Bước 1: Rank bị chặn bởi log n

Union by rank bảo đảm rank lớn nhất không vượt log₂ n. Đồng thời, rank của parent luôn lớn hơn rank của nút con.

### Bước 2: Path compression chỉ trỏ lên rank cao hơn

Khi find nén đường đi, một nút được nối trực tiếp tới gốc của đường đi. Gốc là tổ tiên nên có rank lớn hơn. Một nút vì vậy chuyển tới một parent ở mức rank cao hơn.

### Bước 3: Chia rank thành các nhóm tăng trưởng

Thay vì đếm từng rank riêng lẻ, chứng minh gom các rank thành các nhóm. Ranh giới nhóm được xây bằng những giá trị Ackermann. Khi một parent pointer đi qua các nhóm, path compression làm nó nhảy lên một nhóm cao hơn.

### Bước 4: Một nút không thể bị tính phí nhiều lần trong cùng nhóm

Một lần find có thể đi qua nhiều nút, nhưng khi nén, các nút đó được nối lên trên. Trong cùng một nhóm rank, một nút chỉ có thể bị tính phí một số lần giới hạn trước khi parent của nó chuyển sang nhóm cao hơn. Số nhóm cần xét là α(n).

Kết quả là tổng số lần đi qua parent pointer trong cả chuỗi bị chặn bởi một lượng tỷ lệ với số thao tác nhân α(n), cộng phần khởi tạo:

\[
O((n+q)\alpha(n)).
\]

Đây là **trực giác của chứng minh**, không thay thế chứng minh đầy đủ. Điểm mấu chốt là path compression làm giảm độ dài các đường đi, còn union by rank cung cấp thứ tự rank đơn điệu để phân tích số lần một nút còn có thể bị đi qua.

## 11. Ví dụ DSU trong bài toán thành phần liên thông

Cho đồ thị vô hướng có các đỉnh 0 đến 5 và các cạnh:

\[
(0,1), (1,2), (3,4).
\]

Ban đầu mỗi đỉnh là một tập. Với mỗi cạnh (u,v), gọi union(u,v):

~~~text
Sau union(0, 1):
{0,1}  {2}  {3}  {4}  {5}

Sau union(1, 2):
{0,1,2}  {3}  {4}  {5}

Sau union(3, 4):
{0,1,2}  {3,4}  {5}
~~~

Kết quả:

- find(0) == find(2) là true.
- find(0) == find(4) là false.
- Có 3 thành phần liên thông.

Nếu tiếp tục xử lý cạnh (2,3), hai thành phần {0,1,2} và {3,4} được hợp nhất.

### Ứng dụng Kruskal

Thuật toán Kruskal sắp xếp cạnh theo trọng số tăng dần. Với mỗi cạnh (u,v):

1. Nếu find(u) != find(v), cạnh này nối hai thành phần khác nhau; chọn cạnh và gọi union.
2. Nếu hai đại diện giống nhau, thêm cạnh sẽ tạo chu trình; bỏ qua cạnh.

DSU giúp kiểm tra hai đỉnh đã thuộc cùng thành phần hay chưa với chi phí khấu hao O(α(n)). Tổng thời gian Kruskal thường bị chi phối bởi bước sắp xếp cạnh O(m log m), còn các thao tác DSU gần tuyến tính theo số đỉnh/cạnh.

DSU cổ điển hỗ trợ hợp nhất tập và truy vấn liên thông khi **chỉ có thêm cạnh**. Nó không trực tiếp hỗ trợ xóa một cạnh tùy ý khỏi đồ thị; dynamic connectivity có xóa cạnh cần cấu trúc và thuật toán khác.

## 12. Cài đặt Python: union by rank và path compression

Đoạn mã sau dùng path compression lặp hai lượt và union by rank. Nó cũng theo dõi kích thước thành phần tại gốc để minh họa truy vấn component_size.

~~~python
class DisjointSet:
    def __init__(self, n):
        if n < 0:
            raise ValueError("n không được âm")

        self.parent = list(range(n))
        self.rank = [0] * n
        self.size = [1] * n
        self.components = n

    def find(self, x):
        if not 0 <= x < len(self.parent):
            raise IndexError("phần tử nằm ngoài DSU")

        # Lượt 1: tìm gốc.
        root = x
        while self.parent[root] != root:
            root = self.parent[root]

        # Lượt 2: nén mọi nút trên đường đi về gốc.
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

        # Nối cây rank thấp vào cây rank cao.
        if self.rank[root_a] < self.rank[root_b]:
            root_a, root_b = root_b, root_a

        self.parent[root_b] = root_a
        self.size[root_a] += self.size[root_b]

        if self.rank[root_a] == self.rank[root_b]:
            self.rank[root_a] += 1

        self.components -= 1
        return True

    def connected(self, a, b):
        return self.find(a) == self.find(b)

    def component_size(self, x):
        return self.size[self.find(x)]


dsu = DisjointSet(6)
for u, v in [(0, 1), (1, 2), (3, 4)]:
    dsu.union(u, v)

print(dsu.connected(0, 2))
# True
print(dsu.connected(0, 4))
# False
print(dsu.component_size(1))
# 3
print(dsu.components)
# 3

dsu.union(2, 3)
print(dsu.connected(0, 4))
# True
print(dsu.components)
# 2
~~~

### Đọc các mảng trạng thái

- parent[x]: parent pointer của x; gốc tự trỏ tới chính nó.
- rank[root]: rank dùng để chọn gốc khi union; rank của nút không phải gốc không còn dùng để quyết định hợp nhất.
- size[root]: số phần tử của thành phần tại gốc; chỉ đọc sau find.
- components: số tập hợp hiện tại; giảm một khi union thật sự nối hai gốc khác nhau.

size được duy trì song song để trả lời truy vấn kích thước; nó không thay thế vai trò của rank trong quyết định gốc của đoạn mã này.

## 13. Các biến thể nén đường đi

Full path compression là kỹ thuật thường được trình bày đầu tiên, nhưng không phải biến thể duy nhất:

| Kỹ thuật | Cách cập nhật | Đặc điểm |
| --- | --- | --- |
| Full path compression | Sau khi tìm gốc, mọi nút trên đường trỏ thẳng tới gốc | Làm phẳng toàn bộ đường vừa đi |
| Path splitting | Mỗi bước đặt parent của nút hiện tại thành grandparent rồi tiếp tục | Nén dần ngay trong lúc đi lên |
| Path halving | Mỗi bước bỏ qua một mức, đặt parent hiện tại thành grandparent | Thường giảm độ dài đường đi khoảng một nửa |

Các biến thể này, khi kết hợp với union by rank/size theo cách chuẩn, cũng đạt cận khấu hao nghịch đảo Ackermann. Chi tiết triển khai và chứng minh có thể khác nhau; không nên trộn các vòng lặp của chúng nếu chưa xác định rõ bất biến cập nhật.

### Path halving minh họa

~~~text
Trước:

0
|
1
|
2
|
3
|
4

Sau khi find(4) thực hiện path halving:
4 trỏ lên 2, 2 trỏ lên 0
~~~

Một số parent pointer được rút ngắn ngay trong lúc tìm gốc, dù không nhất thiết tất cả nút đều trỏ thẳng tới root trong cùng một lần gọi.

## 14. Lỗi thường gặp

| Lỗi | Hậu quả | Cách tránh |
| --- | --- | --- |
| Nối hai nút bất kỳ thay vì hai gốc | Có thể làm hỏng rừng cây hoặc mất cấu trúc tập | Luôn gọi find trước union |
| Bỏ qua trường hợp hai gốc giống nhau | Tăng rank/giảm components sai | Nếu hai root bằng nhau, union trả false |
| Luôn nối A vào B | Có thể tạo cây cao O(n) | Dùng union by rank hoặc size |
| Coi rank là chiều cao hiện tại | Cập nhật rank sai sau path compression | Rank là cận cấu trúc, không phải height chính xác |
| Tăng rank khi mọi union | Rank vượt quy tắc và phân tích sai | Chỉ tăng khi hai gốc có rank bằng nhau |
| Path compression nhưng không tìm gốc trước | Nút có thể trỏ sai đại diện | Tìm root rồi mới nén, hoặc dùng biến thể splitting/halving đúng chuẩn |
| Cập nhật size ở nút con sau union | Kích thước thành phần sai | Chỉ cộng size vào gốc nhận |
| Quên cập nhật components | Số thành phần không khớp | Giảm đúng một khi union nối hai root khác nhau |
| Cho rằng mọi find đều O(1) worst-case | Phát biểu sai cận | Nêu rõ O(α(n)) là amortized |
| Dùng DSU để xóa cạnh tùy ý | Không thể tách một tập đã hợp nhất bằng thao tác union-find cơ bản | Dùng thuật toán dynamic connectivity phù hợp |

### Checklist bất biến

1. Mỗi gốc tự trỏ tới chính nó.
2. Parent pointer không tạo chu trình.
3. Với union by rank, rank tăng nghiêm ngặt dọc mỗi cạnh parent.
4. find(x) luôn trả về một gốc.
5. union chỉ giảm số components khi hai gốc khác nhau.
6. Tổng size của các gốc bằng n.
7. connected(a,b) tương đương với hai phần tử có cùng gốc.
8. Path compression không đổi thành phần mà mỗi phần tử thuộc về.

## 15. Bài tập tự kiểm tra

### Bài 1 — Trạng thái ban đầu

DSU có 5 phần tử và chưa gọi union. Có bao nhiêu thành phần? parent có dạng gì?

**Đáp án:** Có 5 thành phần. Với đánh số 0..4, parent = [0, 1, 2, 3, 4].

### Bài 2 — Union by rank

Hai gốc A và B đều có rank 2. Sau khi union và chọn A làm gốc nhận, rank của A là bao nhiêu?

**Đáp án:** Rank A tăng lên 3; B trở thành con của A.

### Bài 3 — Rank khác nhau

Gốc A có rank 1, gốc B có rank 3. Union phải nối cây nào vào cây nào? Rank có đổi không?

**Đáp án:** Nối A vào B. Rank B giữ nguyên 3 vì hai rank không bằng nhau.

### Bài 4 — Cận rank

Một cây gốc có rank 4. Nó phải đại diện cho ít nhất bao nhiêu phần tử?

**Đáp án:** Ít nhất 2^4=16 phần tử.

### Bài 5 — Cận chiều cao

DSU có n=64 phần tử và dùng union by rank, chưa path compression. Chiều cao tối đa bị chặn bởi bao nhiêu cạnh?

**Đáp án:** floor(log₂ 64)=6 cạnh.

### Bài 6 — Path compression

Đường đi từ 7 tới root là 7 → 5 → 2 → 0. Sau full path compression, parent của các nút nào trên đường đi được cập nhật?

**Đáp án:** Các nút 7, 5 và 2 đều trỏ trực tiếp tới 0. Gốc 0 vẫn tự trỏ tới chính nó.

### Bài 7 — Union hai phần tử cùng tập

Nếu find(a) == find(b), union(a,b) nên trả về gì và components thay đổi thế nào?

**Đáp án:** Trả về false (không có hợp nhất mới); số components không đổi.

### Bài 8 — Tính α theo định nghĩa bài

Theo quy ước A(1,1)=3, A(2,2)=7, A(3,3)=61, giá trị α(20) là bao nhiêu?

**Đáp án:** α(20)=3 vì A(2,2)=7 chưa đạt 20, còn A(3,3)=61 đã đạt.

### Bài 9 — Amortized và worst-case

Một lần find có thể tốn O(log n) nhưng DSU vẫn có chi phí khấu hao O(α(n)) mỗi thao tác không?

**Đáp án:** Có. O(log n) mô tả cận worst-case của một lần riêng lẻ dưới union by rank; O(α(n)) là cận khấu hao trên chuỗi thao tác nhờ path compression.

### Bài 10 — Cận tổng

Có n phần tử và q thao tác find/union. Cận tổng chuẩn được trình bày trong bài là gì?

**Đáp án:** O((n+q)α(n)), gồm n lần make-set và q thao tác find/union.

### Bài 11 — Ứng dụng Kruskal

Trong Kruskal, nếu hai đầu mút của một cạnh có cùng đại diện DSU, có nên thêm cạnh đó vào cây khung đang xây không?

**Đáp án:** Không. Hai đỉnh đã cùng thành phần; thêm cạnh sẽ tạo chu trình.

### Bài 12 — Giới hạn DSU cơ bản

DSU chuẩn có thể hỗ trợ xóa một cạnh tùy ý và tách một thành phần thành hai thành phần bằng một lần gọi find/union không?

**Đáp án:** Không. DSU hỗ trợ hợp nhất và truy vấn đại diện; xóa cạnh tùy ý cần cấu trúc dynamic connectivity khác.

---

**Ghi nhớ:** Union by rank/size giữ chiều cao cây ở mức O(log n); path compression làm ngắn các đường đi mỗi khi tìm đại diện. Kết hợp hai kỹ thuật, chuỗi n lần khởi tạo và q thao tác find/union có tổng chi phí **O((n+q)α(n))**. α(n) là hàm nghịch đảo Ackermann, tăng cực chậm; đây là cận **khấu hao**, không phải worst-case O(1) cho từng thao tác. Luôn nối gốc với gốc, chỉ tăng rank khi hai rank bằng nhau, và bảo đảm path compression không thay đổi thành phần mà phần tử thuộc về.
