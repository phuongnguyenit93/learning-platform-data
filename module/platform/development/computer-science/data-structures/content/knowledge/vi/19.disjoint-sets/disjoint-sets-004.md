# Cài đặt cơ bản bằng mảng cha

## 1. Bài toán: theo dõi những phần tử thuộc cùng một nhóm

Giả sử một hệ thống có các phần tử được đánh số từ 0 đến n−1. Ban đầu, mỗi phần tử là một nhóm riêng. Theo thời gian, hệ thống nhận các yêu cầu **gộp hai nhóm** và **kiểm tra hai phần tử có cùng nhóm hay không**.

Ví dụ, có 7 phần tử:

~~~text
Ban đầu:
{0}  {1}  {2}  {3}  {4}  {5}  {6}

Gộp nhóm chứa 0 với nhóm chứa 1:
{0,1}  {2}  {3}  {4}  {5}  {6}

Gộp nhóm chứa 2 với nhóm chứa 3:
{0,1}  {2,3}  {4}  {5}  {6}
~~~

Ta cần trả lời các câu hỏi:

- 0 và 1 có thuộc cùng nhóm không?
- 0 và 3 có thuộc cùng nhóm không?
- Gộp nhóm chứa 1 với nhóm chứa 2 thì kết quả là gì?
- Hiện tại còn bao nhiêu nhóm?

**Disjoint Set Union (DSU)**, còn gọi là **Union-Find**, là cấu trúc dữ liệu duy trì một phân hoạch thành các tập hợp rời nhau. Nó hỗ trợ hai thao tác chính:

- **Find(x):** tìm đại diện của tập chứa x.
- **Union(a,b):** hợp nhất tập chứa a với tập chứa b.

Một cách cài đặt cơ bản dùng **mảng cha (parent array)**. Mỗi phần tử lưu chỉ số nút cha của nó trong một rừng cây. Cách biểu diễn này đơn giản, ít bộ nhớ và có thể tối ưu rất hiệu quả bằng union by size/rank cùng path compression.

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES**, người học xây dựng nền tảng qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; trọng tâm là bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài thuộc chương **Tập hợp rời nhau** này tập trung vào biểu diễn DSU bằng mảng cha và cách duy trì các nhóm khi hợp nhất.

Sau bài học, bạn có thể:

1. Giải thích DSU dùng để giải quyết bài toán nào.
2. Mô tả parent array và ý nghĩa của nút gốc.
3. Cài đặt Find và Union từ mảng cha.
4. Nêu các bất biến bảo đảm mỗi cây biểu diễn đúng một tập hợp.
5. Phân tích vì sao cách nối cây tùy ý có thể tạo đường đi dài.
6. Tối ưu bằng union by size và path compression.
7. Cài đặt connected, component size và số lượng thành phần.
8. Nhận diện khi nào DSU phù hợp, khi nào không thể dùng DSU để tách nhóm.

## 2. Disjoint sets là gì?

Một **tập hợp rời nhau** là một tập các tập con không giao nhau. Nếu U là tập phần tử, một phân hoạch của U gồm các tập con không rỗng sao cho:

1. Mỗi phần tử của U thuộc đúng một tập con.
2. Hai tập con khác nhau không có phần tử chung.
3. Hợp của tất cả tập con bằng U.

Ví dụ:

\[
U=\{0,1,2,3,4,5,6\}
\]

Một phân hoạch hợp lệ:

\[
\{\{0,1,3\},\{2\},\{4,5\},\{6\}\}.
\]

Các tập con này đôi một rời nhau và chứa toàn bộ phần tử của U.

### 2.1. Quan hệ tương đương

Hai phần tử được xem là thuộc cùng nhóm nếu chúng có quan hệ tương đương. Quan hệ này có ba tính chất:

- **Phản xạ:** x cùng nhóm với chính x.
- **Đối xứng:** nếu x cùng nhóm với y thì y cùng nhóm với x.
- **Bắc cầu:** nếu x cùng nhóm với y và y cùng nhóm với z thì x cùng nhóm với z.

DSU duy trì các lớp tương đương này khi có thao tác hợp nhất. Nó không quan tâm một nhóm được hình thành từ những thao tác nào; cấu trúc chỉ cần trả lời chúng có cùng đại diện hay không.

### 2.2. Ban đầu mỗi phần tử là một tập riêng

Với n phần tử đánh số 0 đến n−1, ta khởi tạo:

\[
parent[i]=i.
\]

Mỗi phần tử tự làm cha và cũng là gốc của cây riêng:

~~~text
0   1   2   3   4
|   |   |   |   |
0   1   2   3   4
~~~

Mảng ban đầu:

\[
parent=[0,1,2,3,4].
\]

Số thành phần liên thông ban đầu bằng n.

## 3. Ý tưởng mảng cha

DSU biểu diễn mỗi tập hợp bằng một **cây có gốc**. Mỗi nút trỏ tới cha của nó; gốc trỏ tới chính nó.

Quy ước:

\[
\boxed{parent[x]=x\iff x\text{ là gốc của cây}.}
\]

Mọi phần tử trong cùng một tập hợp đi theo các liên kết cha cuối cùng sẽ gặp cùng một gốc. Gốc đó là **đại diện (representative)** của tập.

~~~text
Một tập hợp:

          0
        /   \
       1     2
      /
     3

parent:
parent[0] = 0
parent[1] = 0
parent[2] = 0
parent[3] = 1
~~~

Ở đây 0 là đại diện. Phần tử 3 không trỏ trực tiếp tới 0; nó trỏ tới 1, rồi 1 trỏ tới 0. Vì vậy, Find(3) phải đi theo đường 3 → 1 → 0.

### 3.1. Vì sao dùng rừng cây?

Mỗi tập hợp được biểu diễn bằng một cây. Nhiều tập hợp tạo thành một **rừng**:

~~~text
          0               4
        /   \             |
       1     2            5
      /                    \
     3                      6

Hai gốc 0 và 4 đại diện cho hai tập khác nhau.
~~~

Rừng không lưu danh sách đầy đủ thành viên ở gốc. Mỗi nút chỉ cần một ô parent; để tìm đại diện, ta đi theo chuỗi cha.

### 3.2. Đại diện không phải phần tử đặc biệt của nghiệp vụ

Gốc được chọn bởi thuật toán, thường phụ thuộc thứ tự union và quy tắc nối cây. Nó không nhất thiết là phần tử nhỏ nhất, lớn nhất, phần tử được tạo đầu tiên hay một ID có ý nghĩa nghiệp vụ.

Nếu ứng dụng cần hiển thị một nhãn nhóm ổn định, hãy lưu nhãn đó riêng ở gốc hoặc trong một bảng ánh xạ. Không nên giả định đại diện nội bộ của DSU luôn giữ nguyên sau các lần hợp nhất.

## 4. Các bất biến của parent array

Một DSU hợp lệ phải giữ các điều kiện:

1. Mỗi chỉ số x có đúng một giá trị parent[x] hợp lệ trong miền 0..n−1.
2. Gốc thỏa parent[root] = root.
3. Đi theo liên kết cha từ bất kỳ nút nào cuối cùng cũng tới một gốc.
4. Không có chu trình nhiều nút.
5. Hai phần tử cùng tập khi và chỉ khi chúng có cùng gốc.
6. Mỗi cây trong rừng tương ứng với đúng một tập hợp của phân hoạch.

~~~text
Hợp lệ:
    0 <- 1 <- 3
    ^
    2

Không hợp lệ:
    0 -> 1 -> 2 -> 0
    (chu trình, không có gốc)
~~~

Mảng cha không cần lưu con trỏ tới các con. Vì vậy, ta có thể tìm gốc dễ dàng, nhưng việc liệt kê tất cả thành viên của một nhóm không trực tiếp như khi dùng danh sách thành viên.

## 5. Thao tác Find: tìm đại diện

Find(x) bắt đầu ở x và liên tục đi tới cha cho đến khi gặp nút tự làm cha:

\[
while\ parent[x]\ne x:\quad x=parent[x].
\]

Nút cuối cùng là gốc, cũng là đại diện của tập chứa phần tử ban đầu.

### 5.1. Ví dụ

Với:

~~~text
parent[0] = 0
parent[1] = 0
parent[2] = 0
parent[3] = 1
~~~

Tìm đại diện của 3:

1. 3 khác parent[3] = 1, đi tới 1.
2. 1 khác parent[1] = 0, đi tới 0.
3. 0 bằng parent[0] = 0, dừng.

Kết quả:

\[
Find(3)=0.
\]

### 5.2. Find không làm thay đổi phân hoạch

Find chỉ xác định gốc. Nó không gộp hai tập, không tách tập và không thay đổi phần tử thuộc nhóm nào.

Trong phiên bản tối ưu có path compression, Find có thể thay đổi các liên kết cha để làm đường đi ngắn hơn, nhưng **đại diện và phân hoạch vẫn giữ nguyên**.

## 6. Thao tác Union: hợp nhất hai tập

Union(a,b) không nên nối trực tiếp a với b một cách mù quáng. Trước tiên cần tìm đại diện:

\[
ra=Find(a),\qquad rb=Find(b).
\]

- Nếu ra = rb, hai phần tử đã thuộc cùng tập; không cần thay đổi.
- Nếu ra khác rb, nối một gốc vào gốc còn lại để hợp nhất hai cây.

Với quy tắc đơn giản là gắn rb dưới ra:

\[
parent[rb]=ra.
\]

### 6.1. Ví dụ

Ban đầu:

~~~text
0     1     2     3
~~~

Sau Union(0,1):

~~~text
    0       2     3
    |
    1
~~~

Sau Union(2,3):

~~~text
    0       2
    |       |
    1       3
~~~

Sau Union(1,3), Find(1)=0 và Find(3)=2. Nối gốc 2 vào gốc 0:

~~~text
        0
       / \
      1   2
           \
            3
~~~

Giờ Find(0), Find(1), Find(2), Find(3) đều trả về 0.

### 6.2. Union là hợp nhất theo gốc

Không nhất thiết phải gắn chính nút a với nút b. Nếu a và b nằm sâu trong hai cây, chỉ gốc của hai cây mới được nối. Điều này bảo đảm toàn bộ thành viên của hai tập cùng nhận một đại diện.

## 7. Cài đặt cơ bản không tối ưu

Phiên bản đầu tiên giúp nhìn rõ ý tưởng:

~~~python
class BasicDSU:
    def __init__(self, n):
        if n < 0:
            raise ValueError("n phải không âm")
        self.parent = list(range(n))

    def find(self, x):
        if type(x) is not int or not 0 <= x < len(self.parent):
            raise IndexError("phần tử nằm ngoài miền DSU")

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

Ví dụ:

~~~python
dsu = BasicDSU(5)
assert dsu.union(0, 1)
assert dsu.union(2, 3)
assert dsu.union(1, 3)
assert dsu.connected(0, 2)
assert not dsu.connected(0, 4)
assert not dsu.union(0, 3)  # Đã cùng tập.
~~~

Hàm union trả True nếu số tập giảm đi một, False nếu hai phần tử đã thuộc cùng tập.

## 8. Vì sao nối gốc tùy ý có thể chậm?

Phiên bản cơ bản luôn gắn root_b dưới root_a. Nếu thứ tự union bất lợi, cây có thể thành một chuỗi:

~~~text
Union(1,0):
1
|
0

Union(2,1):
2
|
1
|
0

Union(3,2):
3
|
2
|
1
|
0
~~~

Sau n−1 lần hợp nhất phù hợp, độ sâu lớn nhất có thể là n−1. Khi đó Find ở nút sâu phải đi qua O(n) liên kết.

Nếu thực hiện m thao tác trên n phần tử, thời gian xấu nhất của phiên bản nối tùy ý có thể lên tới O(mn) trong một chuỗi thao tác dài. Vì vậy, cần kiểm soát chiều cao cây.

### 8.1. Find và Union có chi phí nào?

- Find(x): O(h), với h là độ sâu của x.
- Union(a,b): hai lần Find cộng O(1) thao tác nối gốc, tức O(h).
- Bộ nhớ: O(n) cho parent.

Độ phức tạp không phải O(log n) nếu chưa có quy tắc kiểm soát chiều cao.

## 9. Union by size: gắn cây nhỏ dưới cây lớn

Để tránh tạo cây cao, ta lưu thêm mảng size. Với mỗi gốc r:

\[
size[r]=\text{số phần tử trong tập có gốc r}.
\]

Khi hợp nhất hai cây:

- Nếu size[ra] < size[rb], gắn ra dưới rb.
- Ngược lại, gắn rb dưới ra.
- Cập nhật size của gốc mới bằng tổng hai kích thước.

~~~text
Trước:

  A                 B
 / \               /
x   y             z

size(A)=3, size(B)=2

Sau union(A,B):

      A
    / | \
   x  y  B
         /
        z
~~~

Cây nhỏ hơn trở thành cây con của cây lớn hơn. Việc này giới hạn tốc độ tăng chiều cao.

### 9.1. Vì sao chiều cao chỉ O(log n)?

Xét một phần tử x. Độ sâu của x chỉ tăng khi **gốc cây chứa x** bị gắn xuống dưới một gốc khác. Do ta luôn gắn cây nhỏ hơn vào cây lớn hơn, mỗi lần độ sâu của x tăng:

- Kích thước tập chứa x trước khi nối là s.
- Cây được nối vào có kích thước ít nhất s.
- Kích thước tập mới ít nhất 2s.

Vì tổng số phần tử không vượt n, độ sâu của một nút tăng nhiều nhất:

\[
\boxed{\lfloor\log_2 n\rfloor.}
\]

Do đó, với union by size nhưng chưa path compression:

- Find: O(log n) trong trường hợp xấu nhất.
- Union: O(log n) do hai lần Find.
- Bộ nhớ: O(n) cho parent và size.

### 9.2. Size của nút không phải gốc

Sau khi gắn một gốc rb dưới ra, size[rb] không còn được dùng để đại diện kích thước một tập riêng. Ta chỉ đọc size tại **gốc hiện tại**. Vì vậy không cần cập nhật size của mọi nút bên trong cây.

## 10. Union by rank: một cách kiểm soát chiều cao khác

Thay vì lưu kích thước, ta có thể lưu **rank**:

- Ban đầu rank[x] = 0.
- Khi hai gốc có rank khác nhau, gắn gốc rank thấp dưới gốc rank cao.
- Khi hai gốc có rank bằng nhau, chọn một gốc làm cha và tăng rank của gốc đó thêm 1.

~~~text
rank(A)=2             rank(B)=1
    A                     B
   / \                   /
  x   y                 z

Union(A,B):
    A
  / | \
 x  y  B
       /
      z

rank(A) vẫn bằng 2
~~~

Nếu hai rank bằng nhau:

~~~text
rank(A)=1          rank(B)=1
    A                  B
    |                  |
    x                  y

Gắn B dưới A:
       A
      / \
     x   B
         |
         y

rank(A)=2
~~~

Rank là một **cận trên mang tính cấu trúc** cho chiều cao trong quá trình union by rank. Sau khi path compression làm đường đi ngắn lại, rank không nhất thiết bằng chiều cao thực tế nữa. Không giảm rank sau compression.

Union by size và union by rank là hai chiến lược thay thế nhau phổ biến. Một cài đặt thường chọn một trong hai, không cần lưu cả size lẫn rank nếu không có mục đích riêng.

## 11. Path compression: rút ngắn đường đi khi Find

Union by size/rank giới hạn chiều cao. **Path compression** tối ưu thêm bằng cách cho các nút trên đường Find trỏ thẳng tới gốc.

Trước Find(4):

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

Sau Find(4) với path compression:

~~~text
       0
    /  |  |  \
   1   2  3   4
~~~

Các nút 1, 2, 3, 4 trên đường đi được nối trực tiếp về gốc 0. Lần Find sau trên những nút đó chỉ cần một bước.

### 11.1. Công thức đệ quy

Nếu parent[x] không phải chính x:

\[
parent[x]\leftarrow Find(parent[x]).
\]

Sau lời gọi, parent[x] trỏ trực tiếp tới gốc. Cách viết đệ quy ngắn gọn:

~~~python
def find(x):
    if parent[x] != x:
        parent[x] = find(parent[x])
    return parent[x]
~~~

### 11.2. Hai lượt lặp, không cần đệ quy

Để tránh độ sâu lời gọi đệ quy, có thể:

1. Đi lên tìm gốc.
2. Đi lại từ x tới gốc, đổi parent của từng nút thành gốc.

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

Cách này dễ dùng trong cài đặt tổng quát và không phụ thuộc giới hạn recursion của ngôn ngữ.

### 11.3. Path compression không đổi nhóm

Trước compression, đường từ x tới gốc đi qua một số nút trung gian. Sau compression, đường ngắn hơn nhưng vẫn kết thúc ở **cùng một gốc**. Vì vậy:

- Find trả cùng representative.
- connected(a,b) giữ nguyên kết quả.
- Không có tập nào bị hợp nhất hoặc tách ra chỉ vì compression.
- Parent array thay đổi hình dạng, nhưng phân hoạch không đổi.

## 12. Kết hợp union by size và path compression

Đây là cách cài đặt DSU thường dùng:

- **Union by size:** không cho cây tăng chiều cao quá nhanh.
- **Path compression:** làm phẳng các đường đi đã được truy cập.

Khi dùng đồng thời, chuỗi m thao tác Find/Union trên n phần tử có độ phức tạp gần tuyến tính:

\[
O(m\,\alpha(n)),
\]

ngoài O(n) khởi tạo. Hàm \(\alpha(n)\) là **hàm Ackermann nghịch đảo**, tăng cực kỳ chậm; với kích thước dữ liệu thực tế, nó thường không vượt quá một giá trị rất nhỏ.

Không nên ghi mỗi thao tác luôn là O(1) trong mọi mô hình. Cách diễn đạt chính xác là **O(α(n)) amortized** khi dùng union by size/rank và path compression.

## 13. Cài đặt DSU hoàn chỉnh bằng Python

Lớp dưới đây dùng:

- parent: cha của mỗi nút.
- size: kích thước tập tại các gốc.
- components: số tập hiện tại.
- Find lặp hai lượt để path compression.
- Union by size.

~~~python
class DisjointSet:
    def __init__(self, n):
        if n < 0:
            raise ValueError("n phải không âm")

        self.parent = list(range(n))
        self.size = [1] * n
        self.components = n

    def _check(self, x):
        if type(x) is not int or not 0 <= x < len(self.parent):
            raise IndexError("phần tử nằm ngoài miền DSU")

    def find(self, x):
        self._check(x)

        # Lượt 1: tìm gốc.
        root = x
        while self.parent[root] != root:
            root = self.parent[root]

        # Lượt 2: nén toàn bộ đường đi về gốc.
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

        # Gốc của tập nhỏ hơn sẽ trở thành con của gốc tập lớn hơn.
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

    def component_count(self):
        return self.components
~~~

### 13.1. Sử dụng

~~~python
dsu = DisjointSet(7)

assert dsu.component_count() == 7
assert dsu.union(0, 1)
assert dsu.union(2, 3)
assert dsu.union(1, 2)
assert dsu.union(4, 5)
assert dsu.union(5, 6)

assert dsu.component_count() == 2
assert dsu.connected(0, 3)
assert dsu.connected(4, 6)
assert not dsu.connected(0, 6)

assert dsu.component_size(1) == 4
assert dsu.component_size(5) == 3
assert not dsu.union(0, 3)  # Hai phần tử đã cùng tập.
assert dsu.component_count() == 2
~~~

### 13.2. Vì sao size chỉ cập nhật ở gốc mới?

Khi gắn root_b dưới root_a:

\[
size[root_a]\leftarrow size[root_a]+size[root_b].
\]

Các nút khác không đổi tập hợp. size[root_b] có thể vẫn còn giá trị cũ trong mảng, nhưng root_b không còn là gốc, nên không được đọc như kích thước của một thành phần hiện hành. component_size luôn gọi Find trước để lấy đúng gốc.

## 14. Theo dõi số thành phần và liệt kê nhóm

Ban đầu có n thành phần. Mỗi lần Union thành công, hai thành phần trở thành một, nên số thành phần giảm đúng 1:

\[
components\leftarrow components-1.
\]

Nếu Union(a,b) trả False vì hai phần tử đã cùng tập, số thành phần không đổi.

### 14.1. Liệt kê các nhóm hiện tại

Parent array không lưu trực tiếp danh sách thành viên ở gốc. Nếu cần xuất các nhóm, có thể duyệt mọi phần tử, tìm gốc rồi gom vào dictionary:

~~~python
def groups(dsu):
    result = {}
    for x in range(len(dsu.parent)):
        root = dsu.find(x)
        result.setdefault(root, []).append(x)
    return result


dsu = DisjointSet(7)
dsu.union(0, 1)
dsu.union(2, 3)
dsu.union(1, 2)
dsu.union(4, 5)
dsu.union(5, 6)

actual = groups(dsu)
assert sorted(sorted(members) for members in actual.values()) == [
    [0, 1, 2, 3],
    [4, 5, 6],
]
~~~

Việc liệt kê tốn O(n α(n)) amortized khi dùng DSU tối ưu, cộng bộ nhớ O(n) cho kết quả. Nếu ứng dụng thường xuyên cần duyệt thành viên của một nhóm, có thể cần cấu trúc phụ; parent array tự nó tối ưu cho Find/Union chứ không tối ưu cho enumerate.

### 14.2. Đếm số thành phần liên thông trong đồ thị

Với đồ thị vô hướng có n đỉnh, mỗi đỉnh ban đầu là một thành phần riêng. Với mỗi cạnh (u,v), gọi Union(u,v). Sau khi xử lý hết cạnh:

- Hai đỉnh cùng thành phần khi Find(u) = Find(v).
- Số thành phần liên thông là component_count.

DSU không cần lưu toàn bộ danh sách cạnh sau khi đã xử lý nếu mục tiêu chỉ là thành phần liên thông. Nếu cần tìm đường đi, duyệt hàng xóm hoặc khoảng cách, vẫn cần adjacency list/matrix hoặc một cấu trúc đồ thị khác.

## 15. Kiểm tra bất biến của DSU

Khi debug, có thể xác minh:

- Mọi parent nằm trong miền chỉ số.
- Đi theo parent từ mỗi nút cuối cùng tới gốc.
- Số gốc bằng component_count.
- Tổng size tại các gốc bằng n.
- Mỗi phần tử chỉ được tính vào đúng một gốc.

Một hàm kiểm tra đơn giản cho cài đặt union-by-size:

~~~python
def validate_dsu(dsu):
    n = len(dsu.parent)
    root_sizes = {}

    for x in range(n):
        seen = set()
        node = x
        while dsu.parent[node] != node:
            if node in seen:
                raise AssertionError("parent array có chu trình")
            seen.add(node)
            parent = dsu.parent[node]
            if not 0 <= parent < n:
                raise AssertionError("parent nằm ngoài miền")
            node = parent

        root_sizes[node] = root_sizes.get(node, 0) + 1

    roots = {
        i for i, parent in enumerate(dsu.parent)
        if i == parent
    }
    if roots != set(root_sizes):
        raise AssertionError("tập gốc không khớp")
    if len(roots) != dsu.components:
        raise AssertionError("component_count sai")
    if sum(root_sizes.values()) != n:
        raise AssertionError("số phần tử không khớp")

    for root, actual_size in root_sizes.items():
        if dsu.size[root] != actual_size:
            raise AssertionError("size tại gốc sai")
    return True


assert validate_dsu(dsu)
~~~

Hàm này cố ý không gọi Find để tránh path compression che khuất hình dạng parent ban đầu khi debug. Nó dùng set theo từng đường đi nên phù hợp với test nhỏ; không cần chạy trong luồng xử lý production.

## 16. Ví dụ đầy đủ: mô phỏng từng lần Union

Xét 7 phần tử, dùng union by size. Khi hai tập bằng kích thước, cài đặt chọn gốc của đối số thứ nhất làm gốc mới.

### 16.1. Trạng thái ban đầu

~~~text
parent = [0, 1, 2, 3, 4, 5, 6]
size   = [1, 1, 1, 1, 1, 1, 1]
components = 7
~~~

### 16.2. Union(0,1)

Hai tập đều có size 1. Gắn gốc 1 dưới gốc 0:

~~~text
parent = [0, 0, 2, 3, 4, 5, 6]
size   = [2, 1, 1, 1, 1, 1, 1]
components = 6
~~~

### 16.3. Union(2,3)

Gắn 3 dưới 2:

~~~text
parent = [0, 0, 2, 2, 4, 5, 6]
size   = [2, 1, 2, 1, 1, 1, 1]
components = 5
~~~

### 16.4. Union(1,2)

Find(1)=0; Find(2)=2. Hai tập có size bằng nhau, nên gắn 2 dưới 0:

~~~text
          0
        /   \
       1     2
             |
             3

parent = [0, 0, 0, 2, 4, 5, 6]
size   = [4, 1, 2, 1, 1, 1, 1]
components = 4
~~~

Lưu ý parent[3] vẫn là 2. Chưa có Find(3) sau thao tác này, nên path compression chưa đổi nó.

### 16.5. Union(4,5) và Union(5,6)

~~~text
parent = [0, 0, 0, 2, 4, 4, 4]
size   = [4, 1, 2, 1, 3, 1, 1]
components = 2
~~~

Hai thành phần hiện tại là:

\[
\{0,1,2,3\},\qquad\{4,5,6\}.
\]

### 16.6. Find(3)

Trước Find:

\[
3\rightarrow2\rightarrow0.
\]

Sau Find với path compression:

~~~text
parent = [0, 0, 0, 0, 4, 4, 4]
~~~

Phân hoạch vẫn là hai tập như cũ; chỉ đường đi từ 3 tới gốc ngắn hơn.

## 17. Độ phức tạp

Gọi n là số phần tử và m là tổng số thao tác Find/Union sau khởi tạo.

| Cách cài đặt | Find | Union | Ghi chú |
| --- | --- | --- | --- |
| Nối gốc tùy ý, không compression | O(n) xấu nhất | O(n) xấu nhất | Cây có thể thành chuỗi |
| Union by size/rank | O(log n) xấu nhất | O(log n) xấu nhất | Chiều cao bị chặn logarithmic |
| Path compression + union by size/rank | O(α(n)) amortized | O(α(n)) amortized | Rất nhanh trong thực tế |

Khởi tạo parent và size:

\[
O(n)\text{ thời gian},\qquad O(n)\text{ bộ nhớ}.
\]

Với m thao tác sau đó, tổng chi phí amortized của DSU tối ưu:

\[
\boxed{O(n+m\alpha(n)).}
\]

Hàm \(\alpha(n)\) là Ackermann nghịch đảo. Nó tăng chậm đến mức với mọi kích thước dữ liệu thường gặp, số lần lặp thực tế rất nhỏ. Tuy nhiên, đây vẫn là một hàm tiệm cận, không nên thay bằng O(1) tuyệt đối trong phân tích hình thức.

### 17.1. So sánh parent array với danh sách thành viên

Một cách đơn giản khác là lưu danh sách thành viên cho từng nhóm. Khi hợp nhất, ta phải chuyển các thành viên của nhóm này sang nhóm kia hoặc cập nhật nhãn của nhiều phần tử. Chi phí có thể O(n) cho một lần hợp nhất.

Parent array với union by size và path compression không phải chuyển từng thành viên. Ta chỉ nối hai gốc và rút ngắn đường Find khi truy cập.

## 18. DSU dùng trong những bài toán nào?

### 18.1. Thành phần liên thông trong đồ thị vô hướng

Khi nhận cạnh mới (u,v), Union(u,v) cho biết hai đầu cạnh đã cùng thành phần hay chưa. Sau khi xử lý tất cả cạnh, DSU phân nhóm các đỉnh theo liên thông.

### 18.2. Kruskal tìm cây khung nhỏ nhất

Kruskal xét cạnh theo trọng số tăng dần:

1. Lấy cạnh (u,v) nhẹ nhất chưa xét.
2. Nếu Find(u) khác Find(v), thêm cạnh vào cây khung và Union(u,v).
3. Nếu hai gốc giống nhau, bỏ cạnh vì nó tạo chu trình trong rừng đang xây.
4. Dừng khi đã chọn n−1 cạnh hoặc hết cạnh.

DSU giúp kiểm tra hai đỉnh đã nối với nhau chưa rất nhanh. Nó không tự sắp cạnh; ta vẫn cần sort cạnh trước.

### 18.3. Nhóm tài khoản hoặc thiết bị

Nếu hệ thống xác định hai tài khoản thuộc cùng một người hoặc hai thiết bị thuộc cùng một cụm, Union có thể hợp nhất các nhóm khi có bằng chứng mới. Find kiểm tra hai ID có cùng nhóm hiện tại không.

### 18.4. Kết nối mạng tăng dần

Khi các kết nối chỉ được thêm vào, DSU có thể duy trì số cụm mạng và trả lời hai máy có liên thông hay không. Mỗi kết nối mới chỉ cần Union hai đầu.

## 19. DSU không phải cấu trúc đồ thị tổng quát

DSU trả lời câu hỏi **hai phần tử có thuộc cùng thành phần đã hợp nhất không?** Nó không lưu đường đi cụ thể hoặc các cạnh.

| Câu hỏi | DSU có trả lời trực tiếp không? |
| --- | --- |
| Hai đỉnh có cùng thành phần liên thông? | Có |
| Có bao nhiêu thành phần? | Có, nếu theo dõi components |
| Thành phần của một đỉnh có bao nhiêu phần tử? | Có, nếu lưu size |
| Đường đi ngắn nhất giữa hai đỉnh? | Không |
| Liệt kê hàng xóm của một đỉnh? | Không |
| Tìm chu trình có hướng? | Không |
| Xóa một cạnh và tách thành phần? | Không hỗ trợ trực tiếp |

Nếu cần BFS/DFS, shortest path, topological sort hoặc liệt kê cạnh, hãy dùng cấu trúc đồ thị phù hợp. DSU có thể phối hợp với adjacency list, nhưng không thay thế nó.

## 20. Giới hạn quan trọng: DSU chỉ hỗ trợ hợp nhất

Các thao tác chuẩn của DSU làm các tập **lớn dần**:

- Ban đầu có n tập đơn.
- Union chỉ giảm số tập hoặc không đổi.
- Find không đổi phân hoạch.

DSU chuẩn không hỗ trợ thao tác ngược như:

- Xóa một phần tử khỏi tập.
- Tách một tập thành hai tập.
- Xóa một cạnh bất kỳ khỏi đồ thị và xác định lại thành phần liên thông trong thời gian gần như DSU.

Ví dụ:

~~~text
Trước:
{0, 1, 2, 3}

Muốn tách thành:
{0, 1} và {2, 3}
~~~

Chỉ có parent array hiện tại không đủ thông tin để biết thao tác Union nào đã tạo nên quan hệ đó và phải hoàn tác liên kết nào.

### 20.1. Nếu cần rollback

Một biến thể **Rollback DSU** có thể ghi lại thay đổi parent/size/components trên stack để hoàn tác theo thứ tự ngược. Thường nó không dùng path compression vì compression sửa nhiều parent trong một Find, khiến việc ghi log và rollback phức tạp hơn; thay vào đó dùng union by size/rank để giữ chiều cao O(log n).

Rollback DSU hữu ích cho một số bài toán connectivity offline theo thời gian, nhưng đó là biến thể riêng, không phải thao tác delete trực tiếp của DSU cơ bản.

## 21. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách tránh |
| --- | --- | --- |
| Nối trực tiếp a với b mà không Find gốc | Có thể tạo cấu trúc sai hoặc nối nhầm nút giữa cây | Luôn tìm root_a/root_b trước |
| Nghĩ parent[x] luôn là đại diện | Nút trung gian không phải root | Chỉ root thỏa parent[root] = root |
| Không kiểm tra hai gốc đã giống nhau | Gộp thừa và giảm sai component_count | Nếu root_a == root_b, trả False |
| Nối cây nhỏ dưới cây lớn nhưng so nhầm size của nút thường | Cây có thể mất bảo đảm chiều cao | Chỉ đọc size tại gốc |
| Không cập nhật size ở gốc mới | component_size trả sai | Cộng size hai gốc khi Union thành công |
| Cập nhật size tại mọi nút | Tốn thời gian không cần thiết | Chỉ size của gốc hiện hành có ý nghĩa |
| Path compression nhưng quên lưu next parent | Mất đường đi trước khi nén hết | Lưu parent cũ trước khi gán root |
| Gọi Find nhưng kỳ vọng parent array không đổi | Compression có thể sửa parent | Phân biệt thay đổi biểu diễn với thay đổi phân hoạch |
| Xem representative là ID ổn định | ID nhóm có thể đổi theo union | Lưu nhãn nghiệp vụ riêng |
| Dùng DSU cho đường đi ngắn nhất | DSU không lưu đường đi | Dùng BFS, Dijkstra hoặc thuật toán đồ thị phù hợp |
| Cần xóa cạnh nhưng dùng DSU thường | Không thể tách thành phần trực tiếp | Xem xét offline/rollback hoặc cấu trúc dynamic connectivity |

## 22. Bài tập tự luyện và gợi ý

### Bài 1 — Khởi tạo parent

Khởi tạo DSU cho 6 phần tử đánh số 0 đến 5. Mảng parent và số thành phần ban đầu là gì?

**Gợi ý:** parent = [0,1,2,3,4,5], components = 6.

### Bài 2 — Tìm đại diện

Cho parent = [0,0,1,2,4]. Find(3) trả về gì?

**Gợi ý:** 3 → 2 → 1 → 0, nên đại diện là 0.

### Bài 3 — Union hai tập

Ban đầu 4 phần tử riêng. Gọi Union(0,1), Union(2,3), Union(1,2). Còn bao nhiêu thành phần?

**Gợi ý:** 4 → 3 → 2 → 1; còn một thành phần.

### Bài 4 — Union lặp lại

Nếu Find(a) = Find(b), Union(a,b) nên trả kết quả gì và components thay đổi thế nào?

**Gợi ý:** Trả False; components không đổi.

### Bài 5 — Parent không phải root

Cho 5 → 3 → 1 → 1. Parent[5] là 3. Đại diện của 5 là gì?

**Gợi ý:** 1; phải đi tới nút tự làm cha.

### Bài 6 — Chu trình parent

Vì sao parent[0]=1, parent[1]=2, parent[2]=0 là trạng thái không hợp lệ?

**Gợi ý:** Tạo chu trình 0→1→2→0, không có nút gốc tự trỏ.

### Bài 7 — Union by size

Hai cây có kích thước 3 và 7. Gốc cây nào nên làm cha?

**Gợi ý:** Gốc cây size 7; gắn cây nhỏ hơn dưới cây lớn hơn.

### Bài 8 — Chứng minh log chiều cao

Vì sao mỗi khi độ sâu của một phần tử tăng trong union by size, kích thước tập chứa nó ít nhất tăng gấp đôi?

**Gợi ý:** Cây chứa phần tử đó là cây nhỏ hơn hoặc bằng cây được nối vào; tổng mới ít nhất bằng hai lần size cũ.

### Bài 9 — Path compression

Cho đường 6→4→2→0. Sau Find(6) với full path compression, parent[6], parent[4], parent[2] là gì?

**Gợi ý:** Cả ba đều trỏ trực tiếp tới 0.

### Bài 10 — Component size

Sau một số union, Find(5)=2 và size[2]=4. Component_size(5) trả gì?

**Gợi ý:** 4; size chỉ được đọc tại gốc Find(5).

### Bài 11 — Đếm thành phần

DSU có 12 phần tử. Có 8 lần Union thành công và 3 lần Union thất bại. Còn bao nhiêu thành phần?

**Gợi ý:** 12−8=4; Union thất bại không giảm số thành phần.

### Bài 12 — Độ phức tạp cơ bản

Nếu không có union by size/rank hoặc path compression, độ sâu Find có thể là bao nhiêu?

**Gợi ý:** O(n), nếu parent forest thành một chuỗi.

### Bài 13 — Union by rank

Hai gốc có rank 2 và rank 4. Gốc nào làm cha? Rank của gốc mới có tăng không?

**Gợi ý:** Rank 4 làm cha; rank không tăng vì hai rank không bằng nhau.

### Bài 14 — Rank sau compression

Path compression làm chiều cao thực tế giảm. Có nên giảm rank tương ứng không?

**Gợi ý:** Không; rank là metadata phục vụ quy tắc union by rank, không còn là chiều cao thực tế sau compression.

### Bài 15 — Đồ thị vô hướng

Có 5 đỉnh và các cạnh (0,1), (1,2), (3,4). Sau khi Union từng cạnh, có bao nhiêu thành phần?

**Gợi ý:** Hai thành phần: {0,1,2} và {3,4}.

### Bài 16 — Kruskal

Trong Kruskal, vì sao bỏ cạnh (u,v) nếu Find(u)=Find(v)?

**Gợi ý:** Hai đầu đã nối trong rừng hiện tại; thêm cạnh sẽ tạo chu trình.

### Bài 17 — DSU và shortest path

Nếu hai đỉnh cùng DSU component, có thể hỏi DSU độ dài đường đi ngắn nhất không?

**Gợi ý:** Không; DSU chỉ trả lời cùng thành phần, không lưu cạnh hay đường đi.

### Bài 18 — Liệt kê thành viên

Vì sao việc liệt kê mọi phần tử trong một nhóm không phải thao tác O(α(n)) chuẩn của DSU?

**Gợi ý:** Parent array chỉ trỏ lên cha; muốn liệt kê phải quét các phần tử và tìm gốc, ít nhất O(n) để xét toàn bộ.

### Bài 19 — Tách tập

Một thành phần {0,1,2,3} cần tách thành {0,1} và {2,3}. Vì sao Union-Find cơ bản không hỗ trợ?

**Gợi ý:** DSU chỉ lưu rừng hiện tại và chỉ hỗ trợ hợp nhất; không ghi lại lịch sử đủ để tách một union tùy ý.

### Bài 20 — Cài đặt và kiểm thử

Viết lớp DSU có parent, size, components, Find với path compression và Union by size. Kiểm tra các bất biến sau mỗi lần union.

**Gợi ý:** Dùng validate_dsu, xác nhận số gốc bằng components và tổng size tại các gốc bằng n.

## 23. Checklist và tổng kết

Khi cài đặt DSU bằng mảng cha, hãy kiểm:

1. **Miền phần tử:** chỉ số đầu vào có nằm trong 0..n−1?
2. **Khởi tạo:** parent[i] = i và size[i] = 1?
3. **Gốc:** chỉ nút root mới có parent[root] = root?
4. **Find:** có đi tới gốc thay vì chỉ đọc parent[x] một lần?
5. **Union:** có tìm cả hai gốc trước khi nối?
6. **Trùng tập:** nếu hai gốc bằng nhau, có tránh gộp và giảm components?
7. **Union by size/rank:** có gắn cây nhỏ dưới cây lớn?
8. **Path compression:** có giữ đường đi cũ trước khi ghi parent mới?
9. **Size:** chỉ cập nhật tại gốc mới?
10. **Component count:** chỉ giảm khi Union thành công?
11. **Representative:** có tránh coi gốc nội bộ là ID nghiệp vụ ổn định?
12. **Giới hạn:** có nhớ DSU chuẩn không hỗ trợ split/delete?
13. **Đồ thị:** có dùng adjacency list nếu cần đường đi hoặc hàng xóm?
14. **Kiểm thử:** có thử union lặp, chuỗi sâu, n=0, n=1 và chỉ số ngoài miền?

### Những điểm cần nhớ

- DSU duy trì một phân hoạch thành các tập hợp rời nhau.
- Mỗi tập là một cây trong rừng; gốc tự làm cha và là representative.
- Find đi theo parent đến gốc; Union nối hai gốc khác nhau.
- Nối gốc tùy ý có thể tạo cây cao O(n).
- Union by size/rank giới hạn chiều cao ở O(log n).
- Path compression rút ngắn các đường Find mà không đổi phân hoạch.
- Kết hợp union by size/rank và path compression cho O(α(n)) amortized mỗi thao tác.
- Parent array không lưu đường đi đồ thị và DSU chuẩn không hỗ trợ tách tập.

**Kết luận:** Cài đặt DSU bằng mảng cha biểu diễn mỗi tập hợp như một cây có gốc trong một rừng. Find tìm đại diện bằng cách lần theo parent; Union hợp nhất hai cây bằng cách nối gốc. Phiên bản cơ bản rất dễ hiểu nhưng có thể tạo đường đi dài. Union by size/rank và path compression giữ cây nông, giúp chuỗi thao tác đạt chi phí amortized gần hằng số. DSU đặc biệt hữu ích cho connectivity tăng dần và Kruskal, miễn là bài toán chỉ cần hợp nhất và kiểm tra cùng nhóm, không cần tách tập hoặc truy vấn đường đi.


