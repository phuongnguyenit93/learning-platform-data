# Hợp theo kích thước hoặc theo hạng

**Tập hợp rời nhau** (*Disjoint Set Union — DSU*, còn gọi là *Union-Find*) duy trì một phân hoạch các phần tử thành những nhóm không giao nhau. Hai thao tác cốt lõi là `find(x)` để tìm đại diện của nhóm chứa x và `union(x, y)` để hợp nhất hai nhóm.

DSU thường được biểu diễn bằng một rừng cây: mỗi phần tử trỏ tới cha của nó; gốc của mỗi cây là đại diện của một tập hợp. Nếu luôn nối gốc của cây này vào gốc cây kia một cách tùy ý, cây có thể trở thành một chuỗi dài và `find` phải đi qua nhiều nút. Hai heuristic phổ biến ngăn điều đó là **hợp theo kích thước** (*union by size*) và **hợp theo hạng** (*union by rank*). Cả hai đều chọn hướng nối dựa trên thông tin của hai gốc để giữ cây thấp.

Khi kết hợp một trong hai heuristic với **nén đường đi** (*path compression*), một chuỗi thao tác DSU có chi phí khấu hao gần hằng số, thường được mô tả bằng hàm Ackermann ngược \(\alpha(n)\). Bài này giải thích hai cách chọn gốc, chứng minh vì sao chúng giới hạn chiều cao, cài đặt Python và làm rõ một điểm dễ nhầm: **rank không còn là chiều cao thực tế của cây sau khi nén đường đi**.

Bài thuộc chương **Tập hợp rời nhau** của học phần cấu trúc dữ liệu. Ta tập trung vào bất biến của parent forest, quy tắc hợp hai gốc, cách cập nhật size/rank, tính đúng đắn và độ phức tạp.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Mô tả DSU bằng một rừng cây và giải thích vai trò của đại diện tập hợp.
- Phát biểu quy tắc union by size và union by rank.
- Chứng minh vì sao chiều cao tối đa là O(log n) khi chỉ dùng một trong hai heuristic.
- Giải thích rank là cận lịch sử liên quan đến số phần tử, không phải chiều cao hiện tại sau path compression.
- Kết hợp union heuristic với path compression để đạt O(α(n)) khấu hao.
- Cài đặt hai biến thể DSU bằng mảng `parent`, `size` hoặc `rank`.
- Nhận diện các lỗi như cập nhật metadata ở nút không còn là gốc, tăng rank sai hoặc nối trực tiếp hai phần tử thay vì hai gốc.
- Chọn union by size hoặc rank tùy yêu cầu triển khai và cách dùng DSU.

## 1. DSU lưu các tập hợp như thế nào?

Giả sử ta có các phần tử `0, 1, ..., n-1`. Ban đầu, mỗi phần tử nằm trong tập riêng:

\[
\{0\},\{1\},\ldots,\{n-1\}.
\]

Mỗi tập được biểu diễn bằng một cây. Mảng `parent[x]` lưu cha của x:

- Nếu `parent[x] == x`, x là gốc và cũng là đại diện của tập hợp.
- Nếu không, ta đi theo các con trỏ cha cho tới khi gặp gốc.
- Các phần tử có cùng gốc thuộc cùng một tập hợp.

Ví dụ:

~~~text
Các tập rời nhau:

      0              3             6
     / \             |
    1   2             4
                     /
                    5

Đại diện: 0, 3, 6
~~~

Một cách biểu diễn parent array tương ứng:

| Phần tử x | parent[x] | Ý nghĩa |
|---:|---:|---|
| 0 | 0 | Gốc của tập thứ nhất |
| 1 | 0 | Cha là 0 |
| 2 | 0 | Cha là 0 |
| 3 | 3 | Gốc của tập thứ hai |
| 4 | 3 | Cha là 3 |
| 5 | 4 | Cha là 4 |
| 6 | 6 | Gốc của tập thứ ba |

`find(5)` đi theo đường `5 -> 4 -> 3` và trả về 3. `find(2)` trả về 0. Vì hai kết quả khác nhau, 5 và 2 đang ở hai tập khác nhau.

### Hai thao tác cốt lõi

- `find(x)`: trả về đại diện (gốc) của tập chứa x.
- `union(x, y)`: nếu x và y ở hai tập khác nhau, hợp nhất hai tập; nếu đã cùng tập thì không thay đổi phân hoạch.

Một thao tác kiểm tra kết nối thường viết:

~~~python
def connected(x, y):
    return find(x) == find(y)
~~~

DSU không lưu danh sách thành viên theo thứ tự và cũng không trả đường đi giữa hai phần tử. Nó chỉ hỗ trợ truy vấn hai phần tử có thuộc cùng thành phần hay không và hợp nhất thành phần.

## 2. Vì sao cách nối tùy ý có thể chậm?

Giả sử mỗi lần hợp nhất, ta luôn đặt gốc của tập thứ nhất làm cha của gốc tập thứ hai, không xét kích thước hay chiều cao:

~~~text
Sau nhiều lần hợp:

0
 \
  1
   \
    2
     \
      3
       \
        4
         \
          5
~~~

Nếu cấu trúc thành chuỗi dài n nút, `find` ở nút cuối phải đi qua O(n) liên kết cha. Khi có nhiều truy vấn, chi phí này có thể lớn.

Điểm quan trọng: DSU không cần giữ cây cân bằng theo nghĩa cây tìm kiếm. Nó chỉ cần giữ rừng parent sao cho các nút cùng tập có chung gốc. Nhưng cách chọn cha của gốc ảnh hưởng trực tiếp đến chiều cao và thời gian `find`.

**Union by size** và **union by rank** đều nối gốc “nhỏ hơn” dưới gốc “lớn hơn”. Nhờ vậy, một phần tử không thể bị đẩy xuống quá nhiều tầng.

## 3. Hợp theo kích thước (union by size)

Với mỗi gốc r, lưu:

\[
size[r]=\text{số phần tử trong tập có gốc r}.
\]

Khi hợp hai tập có gốc `rx` và `ry`:

1. Nếu `rx == ry`, hai phần tử đã cùng tập; trả về `False`.
2. So sánh `size[rx]` và `size[ry]`.
3. Nối gốc của tập nhỏ hơn làm con của gốc tập lớn hơn.
4. Cộng kích thước của tập nhỏ vào gốc mới.
5. Chỉ cập nhật `size` tại gốc mới.

Ví dụ, hợp tập có 3 phần tử với tập có 4 phần tử:

~~~text
Trước:

   rx                 ry
  /  \             /  |  \
 a    b           c   d   e
 size=3           size=4

Nối cây nhỏ hơn vào cây lớn hơn:

          ry
       /  |  \
      c   d   e
     / \
    rx  ...
   / \
  a   b

size[ry] = size[rx] + size[ry]
~~~

Hình minh họa chỉ nêu hướng nối; điều kiện thực tế là cây có ít phần tử hơn được nối vào gốc cây có nhiều phần tử hơn.

### Vì sao cập nhật size ở gốc?

Trong DSU, sau khi `rx` trở thành con của `ry`, `rx` không còn là đại diện của tập hợp. Giá trị `size[rx]` có thể giữ lại nhưng không còn là metadata đáng tin cậy để hỏi kích thước tập hiện tại. Kích thước hợp lệ được lưu ở `size[ry]`.

Nếu sau đó gọi `find(x)` và nhận `ry`, muốn biết kích thước tập chứa x, hãy đọc `size[ry]`, không đọc `size[x]` hay `size[rx]` tùy tiện.

## 4. Chứng minh chiều cao O(log n) của union by size

Xét một phần tử x. Mỗi khi cây chứa x bị nối vào cây khác, quy tắc union by size bảo đảm cây mới có kích thước ít nhất gấp đôi cây cũ:

\[
size_{\text{new}}\ge 2\cdot size_{\text{old}}.
\]

Ban đầu, một tập đơn có kích thước 1. Sau khi x bị đẩy xuống thêm một tầng, kích thước tập chứa x ít nhất là 2; sau lần tiếp theo ít nhất là 4; rồi 8, 16, ...

Sau k lần tăng độ sâu:

\[
2^k\le n.
\]

Suy ra:

\[
k\le \lfloor\log_2 n\rfloor.
\]

Vì một phần tử chỉ tăng độ sâu khi gốc cây chứa nó bị nối vào cây lớn hơn, chiều cao của cây DSU được giới hạn bởi O(log n).

Đây là cận chiều cao **ngay cả khi chưa dùng path compression**. Path compression sẽ làm các đường `find` về sau ngắn hơn nữa.

### Quy tắc khi hai size bằng nhau

Nếu `size[rx] == size[ry]`, có thể chọn một gốc làm cha theo một quy tắc nhất quán, ví dụ giữ `rx` làm gốc. Sau đó:

\[
size[rx]\leftarrow size[rx]+size[ry].
\]

Không cần đổi thứ tự theo ID hoặc giá trị phần tử; điều cần giữ là khi size khác nhau, gốc cây nhỏ hơn phải được nối vào gốc cây lớn hơn.

## 5. Hợp theo hạng (union by rank)

Union by rank không lưu số phần tử của tập. Thay vào đó, mỗi gốc có một trường `rank` biểu diễn một **cận cấu trúc** dùng để quyết định cây nào nên làm cha.

Khởi tạo:

\[
rank[x]=0
\]

vì mỗi phần tử ban đầu là cây một nút.

Khi hợp hai tập có gốc `rx` và `ry`:

1. Nếu `rx == ry`, không làm gì.
2. Nếu `rank[rx] < rank[ry]`, nối `rx` dưới `ry`.
3. Nếu `rank[rx] > rank[ry]`, nối `ry` dưới `rx`.
4. Nếu hai rank bằng nhau, chọn một gốc làm cha và tăng rank của gốc đó thêm 1.

Pseudocode:

~~~python
def union_by_rank(x, y):
    rx = find(x)
    ry = find(y)

    if rx == ry:
        return False

    if rank[rx] < rank[ry]:
        parent[rx] = ry
    elif rank[rx] > rank[ry]:
        parent[ry] = rx
    else:
        parent[ry] = rx
        rank[rx] += 1

    return True
~~~

### Vì sao chỉ tăng rank khi hai rank bằng nhau?

Nếu một cây rank 2 được nối dưới cây rank 4, chiều cao/cận của cây mới không cần tăng: cây rank 4 đã đủ cao để làm cha.

Nếu hai cây cùng rank r được nối, đường dài nhất trong cây mới có thể tăng thêm một mức. Vì vậy rank của gốc mới tăng từ r lên r+1.

Ví dụ:

~~~text
Hợp hai cây rank 1:

      a                 b
     /                 /
    x                 y

Chọn a làm gốc:

          a
        /   \
       x     b
             |
             y

rank[a] tăng từ 1 lên 2
~~~

Sơ đồ chỉ minh họa việc tăng cận khi hai cây cùng rank; cấu trúc cụ thể còn phụ thuộc các lần hợp trước đó.

## 6. Rank không phải chiều cao thực tế sau path compression

Đây là điểm dễ nhầm nhất của union by rank.

Nếu chỉ dùng union by rank mà chưa nén đường đi, rank của gốc bằng chiều cao cây theo quy ước lá có height 0. Khi dùng path compression, nhiều nút được nối trực tiếp về gốc, khiến chiều cao thực tế giảm. **Rank không được giảm theo**; nó trở thành một cận trên mang tính lịch sử, không còn bằng chiều cao hiện tại.

Ví dụ:

~~~text
Trước find và nén:

      r
      |
      a
      |
      b
      |
      c

rank[r] có thể là 2 hoặc lớn hơn theo lịch sử xây dựng.

Sau find(c) với path compression:

      r
    / | \
   a  b  c

Chiều cao thực tế giảm, rank[r] vẫn giữ nguyên.
~~~

Vì vậy:

- Rank là metadata phục vụ quyết định union.
- Rank không phải số phần tử trong tập.
- Rank không nhất thiết bằng chiều cao hiện tại.
- Không cập nhật rank sau mỗi lần path compression.
- Chỉ tăng rank khi hợp hai gốc có rank bằng nhau.

### Vì sao rank vẫn hữu ích?

Dù cây đã bị nén, rank vẫn giữ thông tin lịch sử về quy mô/cấu trúc đã cần để tạo ra gốc đó. Quy tắc nối theo rank vẫn bảo đảm các cây được hợp theo hướng an toàn. Không cần tính lại chiều cao thật sau mỗi lần nén.

## 7. Chứng minh rank bị chặn bởi log n

Một gốc có rank r chỉ có thể đạt rank đó nếu hai cây có rank r−1 được hợp lại. Mỗi cây rank r−1 có ít nhất \(2^{r-1}\) phần tử theo quy nạp. Do đó cây mới có ít nhất:

\[
2^{r-1}+2^{r-1}=2^r
\]

phần tử.

Suy ra với tập có tối đa n phần tử:

\[
2^r\le n
\quad\Longrightarrow\quad
r\le \lfloor\log_2 n\rfloor.
\]

Do union luôn nối gốc rank thấp hơn dưới gốc rank cao hơn, đường đi qua các mức rank tăng nghiêm ngặt khi đi từ nút lên gốc (trước khi xét việc nén). Chiều cao cây vì vậy bị chặn bởi O(log n).

Path compression chỉ làm cây thấp hơn, không phá cận trên này.

## 8. Path compression kết hợp với union heuristic

Union by size hoặc rank giữ chiều cao O(log n) ngay cả khi không nén đường đi. Nhưng một chuỗi truy vấn có thể lặp lại cùng các đường cha. **Path compression** cải thiện các đường đó:

~~~python
def find(x):
    if parent[x] != x:
        parent[x] = find(parent[x])
    return parent[x]
~~~

Khi `find(x)` đi từ x lên gốc, nó đồng thời gán cha của các nút đã đi qua thành gốc. Những lần `find` sau sẽ đi qua ít liên kết hơn.

Ví dụ:

~~~text
Trước find(5):

      0
      |
      1
      |
      2
      |
      3
      |
      4
      |
      5

Sau find(5) có path compression:

      0
   / /|\ \
  1 2 3 4 5
~~~

Trong thực tế, có thể dùng path halving hoặc path splitting để nén đường đi theo cách lặp. Các biến thể này cũng thường kết hợp tốt với union by size/rank.

### Chi phí khấu hao

Khi kết hợp path compression với union by size hoặc union by rank, một chuỗi m thao tác trên n phần tử có thời gian khấu hao:

\[
O((n+m)\alpha(n)),
\]

trong đó \(\alpha(n)\) là hàm Ackermann ngược, tăng cực kỳ chậm. Với mọi kích thước đầu vào thực tế, giá trị này rất nhỏ.

Cần phân biệt:

- **Không path compression, có size/rank:** mỗi `find` O(log n) worst-case.
- **Có path compression và size/rank:** chuỗi thao tác có O(α(n)) amortized cho mỗi thao tác DSU.
- **Một thao tác đơn lẻ:** vẫn có thể đi qua O(log n) nút theo cận chiều cao; O(α(n)) là cận khấu hao trên chuỗi thao tác, không phải lời hứa worst-case cho từng lệnh.

## 9. Cài đặt DSU với union by size và path compression

Cài đặt sau dùng mảng 0-based:

- `parent[i] == i` nghĩa i là gốc.
- `size[root]` là số phần tử của tập có gốc root.
- `find` nén toàn bộ đường đi theo hai lượt.
- `union` luôn nối cây nhỏ vào cây lớn.

~~~python
class DSUBySize:
    def __init__(self, n: int):
        if n < 0:
            raise ValueError("n must be non-negative")

        self.parent = list(range(n))
        self.size = [1] * n
        self.components = n

    def find(self, x: int) -> int:
        if not 0 <= x < len(self.parent):
            raise IndexError("element out of range")

        root = x
        while self.parent[root] != root:
            root = self.parent[root]

        # Nén mọi nút trên đường x -> root.
        while self.parent[x] != x:
            next_node = self.parent[x]
            self.parent[x] = root
            x = next_node

        return root

    def union(self, x: int, y: int) -> bool:
        rx = self.find(x)
        ry = self.find(y)

        if rx == ry:
            return False

        if self.size[rx] < self.size[ry]:
            rx, ry = ry, rx

        # ry là gốc cây nhỏ hơn.
        self.parent[ry] = rx
        self.size[rx] += self.size[ry]
        self.components -= 1
        return True

    def connected(self, x: int, y: int) -> bool:
        return self.find(x) == self.find(y)

    def component_size(self, x: int) -> int:
        return self.size[self.find(x)]


dsu = DSUBySize(7)

assert dsu.union(0, 1)
assert dsu.union(2, 3)
assert dsu.union(0, 2)
assert dsu.connected(1, 3)
assert not dsu.connected(1, 5)
assert dsu.component_size(3) == 4
assert dsu.components == 4
~~~

### Vì sao `find` dùng hai lượt?

Lượt đầu tìm gốc. Lượt thứ hai đi lại đường cũ và gán từng nút về thẳng gốc. Cách viết này dễ theo dõi và không cần đệ quy, nên không phụ thuộc giới hạn call stack.

Một cách khác là path halving:

~~~python
def find_with_path_halving(parent, x):
    while parent[x] != x:
        parent[x] = parent[parent[x]]
        x = parent[x]
    return x
~~~

Path halving rút ngắn đường đi ngay trong lúc leo lên. Dù cách nén khác nhau, bất biến quan trọng vẫn là cuối cùng mỗi phần tử trỏ tới đúng gốc của tập.

## 10. Cài đặt DSU với union by rank và path compression

Biến thể rank có cùng `parent` và `components`, nhưng thay `size` bằng `rank`:

~~~python
class DSUByRank:
    def __init__(self, n: int):
        if n < 0:
            raise ValueError("n must be non-negative")

        self.parent = list(range(n))
        self.rank = [0] * n
        self.components = n

    def find(self, x: int) -> int:
        if not 0 <= x < len(self.parent):
            raise IndexError("element out of range")

        if self.parent[x] != x:
            self.parent[x] = self.find(self.parent[x])

        return self.parent[x]

    def union(self, x: int, y: int) -> bool:
        rx = self.find(x)
        ry = self.find(y)

        if rx == ry:
            return False

        if self.rank[rx] < self.rank[ry]:
            rx, ry = ry, rx

        self.parent[ry] = rx

        if self.rank[rx] == self.rank[ry]:
            self.rank[rx] += 1

        self.components -= 1
        return True

    def connected(self, x: int, y: int) -> bool:
        return self.find(x) == self.find(y)


dsu = DSUByRank(7)

assert dsu.union(0, 1)
assert dsu.union(2, 3)
assert dsu.union(0, 2)
assert dsu.connected(1, 3)
assert not dsu.connected(1, 5)
assert dsu.components == 4
~~~

Ở đây `rank` chỉ được đọc và cập nhật tại gốc. Sau khi `ry` bị nối vào `rx`, `rank[ry]` không còn tham gia quyết định union cho thành phần hiện tại. Không được tăng rank ở cả hai gốc hoặc tăng rank khi một rank lớn hơn rank còn lại.

### Chọn đệ quy hay lặp cho find?

- Hai lượt lặp trong `DSUBySize` tránh call stack và cho thấy rõ quá trình nén.
- Đệ quy trong `DSUByRank` ngắn gọn; với union by rank, chiều cao trước nén O(log n), nên độ sâu đệ quy cũng bị chặn logarithmic.
- Có thể dùng cùng một kiểu `find` cho cả hai heuristic; union by size/rank và path compression là hai lựa chọn độc lập.

## 11. So sánh union by size và union by rank

Cả hai heuristic đều nối gốc “nhỏ hơn” dưới gốc “lớn hơn”, nhưng thông tin dùng để quyết định khác nhau.

| Khía cạnh | Union by size | Union by rank |
|---|---|---|
| Metadata | Số phần tử của tập tại gốc | Rank tại gốc |
| Khởi tạo | `size[x] = 1` | `rank[x] = 0` |
| Khi rank/size khác nhau | Gốc tập nhỏ nối dưới gốc tập lớn | Gốc rank thấp nối dưới gốc rank cao |
| Khi bằng nhau | Chọn một gốc làm cha; cộng size | Chọn một gốc làm cha; tăng rank gốc đó 1 |
| Metadata sau union | Cộng size ở gốc mới | Chỉ tăng rank khi hai rank bằng nhau |
| Ý nghĩa metadata | Kích thước thành phần thực | Cận cấu trúc/lịch sử, không phải height hiện tại sau nén |
| Chiều cao nếu không nén | O(log n) | O(log n) |
| Kết hợp path compression | O(α(n)) amortized | O(α(n)) amortized |

### Nên chọn cách nào?

- **Union by size** trực quan nếu ứng dụng cần biết số phần tử trong mỗi thành phần. Kích thước tại gốc cũng hữu ích cho các truy vấn thống kê.
- **Union by rank** dùng metadata nhỏ và quy tắc cập nhật gọn. Nó đủ để giới hạn chiều cao mà không cần lưu số phần tử.
- Trong nhiều ứng dụng, hai cách có hiệu năng tiệm cận như nhau khi cùng dùng path compression. Chọn theo thông tin mà ứng dụng cần và độ rõ ràng của implementation.

Không cần lưu đồng thời cả `size` và `rank` nếu không có nhu cầu riêng. Lưu hai trường làm tăng metadata và tạo thêm bất biến phải duy trì.

## 12. Bất biến cần giữ sau mỗi union

Sau mọi thao tác, DSU phải thỏa:

1. **Parent hợp lệ:** mỗi `parent[x]` là một index trong miền phần tử.
2. **Gốc tự trỏ:** nếu x là gốc thì `parent[x] == x`.
3. **Không có chu trình cha:** đi theo parent cuối cùng phải tới một gốc.
4. **Một gốc cho mỗi thành phần:** mọi phần tử trong cùng thành phần có cùng root.
5. **Không hợp nhầm phần tử:** `union(x,y)` chỉ thay đổi cấu trúc nếu hai root khác nhau.
6. **Metadata đúng ở gốc:** `size[root]` là số thành viên thực; `rank[root]` tuân quy tắc rank.
7. **Số thành phần:** giảm đúng 1 khi union thành công; không đổi nếu hai phần tử đã cùng tập.

Path compression chỉ thay đổi các con trỏ cha trên đường tới root. Nó không thay đổi thành viên tập hợp và không thay đổi số thành phần.

### Kiểm tra metadata size

Nếu muốn xác minh `size` trong debug, có thể đếm số phần tử theo root rồi so với `size[root]`. Đây là thao tác O(n) nếu đã có nhãn root cho từng phần tử; không cần chạy trong mỗi union ở production.

Rank khó kiểm tra bằng cách so với chiều cao hiện tại sau path compression vì rank không phải height hiện tại. Có thể kiểm tra các điều kiện cấu trúc theo lịch sử hoặc xây validator riêng, nhưng không được kết luận rank sai chỉ vì cây đã được nén thấp hơn.

## 13. Độ phức tạp

Gọi n là số phần tử và m là số thao tác `find`/`union`.

| Cấu hình | Find | Union | Ghi chú |
|---|---:|---:|---|
| Nối gốc tùy ý, không nén | O(n) worst-case | O(n) do find | Cây có thể thành chuỗi |
| Union by size, không nén | O(log n) worst-case | O(log n) worst-case | Chiều cao logarithmic |
| Union by rank, không nén | O(log n) worst-case | O(log n) worst-case | Rank bị chặn bởi log n |
| Size + path compression | O(α(n)) amortized | O(α(n)) amortized | Trên chuỗi thao tác |
| Rank + path compression | O(α(n)) amortized | O(α(n)) amortized | Trên chuỗi thao tác |

Tổng thời gian cho n thao tác khởi tạo và m thao tác DSU với một heuristic và path compression là:

\[
O((n+m)\alpha(n)).
\]

Bộ nhớ parent cùng size hoặc rank là O(n).

### Vì sao không nói mọi find đều O(1)?

Hàm Ackermann ngược tăng rất chậm nên với dữ liệu thực tế, chi phí khấu hao gần như hằng số. Tuy nhiên, đó là phân tích **amortized** trên chuỗi thao tác, không phải khẳng định mỗi lời gọi riêng lẻ luôn chạy đúng một số bước cố định.

Nếu cần một cận đơn giản cho từng thao tác mà không dùng path compression, union by size/rank bảo đảm O(log n) worst-case.

## 14. Ứng dụng: kiểm tra thành phần liên thông và Kruskal

DSU hữu ích khi cần hợp nhất các nhóm và kiểm tra hai phần tử đã thuộc cùng nhóm hay chưa.

### Thành phần liên thông

Với đồ thị vô hướng, ban đầu mỗi đỉnh là một thành phần. Khi đọc cạnh `(u, v)`:

- Nếu `find(u) != find(v)`, hợp hai thành phần.
- Nếu bằng nhau, hai đỉnh đã nối với nhau qua các cạnh đã xử lý.

Sau khi xử lý tất cả cạnh, hai đỉnh liên thông khi và chỉ khi chúng có cùng đại diện.

### Thuật toán Kruskal

Kruskal sắp xếp cạnh theo trọng số tăng dần. Với mỗi cạnh `(u, v)`:

1. Nếu `find(u) == find(v)`, thêm cạnh sẽ tạo chu trình, bỏ qua.
2. Nếu khác nhau, chọn cạnh và gọi `union(u, v)`.

DSU giúp thao tác kiểm tra/hợp thành phần rất nhanh. Tổng chi phí thuật toán thường bị chi phối bởi sắp xếp cạnh O(E log E), còn các thao tác DSU tốn gần O(E α(V)).

### Giới hạn của DSU

DSU hỗ trợ **hợp nhất** thành phần, nhưng không hỗ trợ tách một tập thành hai tập trong mô hình chuẩn. Nếu đồ thị xóa cạnh động và cần cập nhật thành phần liên thông sau xóa, DSU thông thường không đủ; cần cấu trúc động phức tạp hơn hoặc xử lý theo offline strategy phù hợp.

## 15. Các lỗi thường gặp

1. **Nối `x` trực tiếp dưới `y` thay vì nối root:** có thể phá cấu trúc và làm sai phân hoạch.
2. **Không gọi find trước union:** phải hợp nhất hai đại diện, không phải hai nút tùy ý.
3. **Cộng size vào gốc cũ sau khi đổi hướng:** cần xác định gốc mới trước rồi cộng đúng metadata.
4. **Đọc `size[x]` khi x không phải root:** size đáng tin cậy chỉ ở gốc hiện tại.
5. **Cập nhật rank ở cả hai gốc:** chỉ gốc mới có rank thay đổi, và chỉ khi hai rank bằng nhau.
6. **Tăng rank khi rank khác nhau:** sai; cây rank thấp nối vào cây rank cao không làm rank gốc tăng.
7. **Coi rank là chiều cao thật sau path compression:** compression làm height giảm nhưng rank không giảm.
8. **Giảm rank sau compression:** không làm vậy; rank là metadata lịch sử dùng cho union.
9. **Quên kiểm tra `rx == ry`:** nếu cùng tập, không giảm components và không cộng size/tăng rank.
10. **Quên giảm số thành phần:** chỉ giảm khi union thực sự nối hai root khác nhau.
11. **Cho rằng union by size/rank một mình cho O(1):** cận worst-case là O(log n); gần hằng số khấu hao cần path compression.
12. **Gọi O(α(n)) là worst-case cho từng find:** đây là cận amortized cho chuỗi thao tác.
13. **Dùng path compression nhưng bỏ union heuristic:** không được tự động áp dụng kết luận chuẩn O(α(n)) của cặp heuristic.
14. **Không kiểm tra index đầu vào:** có thể truy cập nhầm hoặc vượt phạm vi mảng.
15. **Cho rằng DSU hỗ trợ split:** union-find chuẩn chỉ hợp nhất, không tách thành phần.
16. **Lưu size/rank ở mọi nút rồi dùng tùy ý:** metadata ở nút không còn là root có thể đã lỗi thời.

## 16. Bài tập tự kiểm tra

**Câu 1.** Một DSU có hai thành phần: A gồm 3 phần tử, B gồm 7 phần tử. Với union by size, gốc nào trở thành cha? Size mới là bao nhiêu?

**Câu 2.** Vì sao union by size bảo đảm một phần tử chỉ có thể tăng độ sâu tối đa O(log n) lần?

**Câu 3.** Hai gốc có rank lần lượt 2 và 4. Sau union by rank, gốc nào làm cha và rank mới là bao nhiêu?

**Câu 4.** Hai gốc cùng rank 3 được hợp nhất. Gốc mới có rank bao nhiêu? Vì sao chỉ trường hợp bằng nhau mới tăng rank?

**Câu 5.** Một nút có rank 5 sau nhiều lần path compression, nhưng chiều cao thực tế của cây chỉ còn 2. Đây có phải lỗi không? Giải thích.

**Câu 6.** Chứng minh một gốc rank r đại diện cho thành phần có ít nhất \(2^r\) phần tử.

**Câu 7.** Nếu `union(x, y)` gọi find và nhận cùng một root, `components`, size và rank có thay đổi không?

**Câu 8.** Vì sao sau khi nối root `ry` dưới `rx`, không nên tiếp tục đọc `size[ry]` như kích thước thành phần hiện tại?

**Câu 9.** So sánh độ phức tạp find khi chỉ dùng union by size với khi kết hợp union by size và path compression.

**Câu 10.** Tại sao không thể kết luận mỗi lệnh `find` đều O(1) chỉ vì phân tích DSU cho O(α(n))?

**Câu 11.** Trong Kruskal, khi nào một cạnh `(u, v)` bị bỏ qua theo kết quả DSU?

**Câu 12.** DSU chuẩn có thể xử lý trực tiếp thao tác xóa cạnh làm một thành phần liên thông tách thành hai không? Vì sao?

### Gợi ý đáp án

1. Gốc của B (7 phần tử) làm cha của gốc A (3 phần tử); size mới là **10**.
2. Mỗi lần cây chứa phần tử bị nối xuống dưới, size thành phần chứa nó ít nhất gấp đôi. Sau k lần, size ít nhất \(2^k\), không vượt n; do đó k ≤ log₂n.
3. Gốc rank 4 làm cha; rank giữ nguyên **4**.
4. Rank mới là **4**. Hai cây cùng rank có thể làm chiều cao/cận tăng một mức khi gộp; nếu rank khác nhau thì cây rank cao hơn đã đủ làm cha.
5. Không. Rank là cận/lịch sử phục vụ union; path compression làm chiều cao thực tế giảm nhưng không giảm rank.
6. Cơ sở rank 0 có ít nhất 1=\(2^0\) phần tử. Để tăng lên r, phải hợp hai cây rank r−1; mỗi cây có ít nhất \(2^{r-1}\) phần tử, nên cây mới có ít nhất \(2^r\).
7. Không. Hai phần tử đã cùng tập; không nối root mới, không đổi size/rank và không giảm components.
8. `ry` không còn là root; metadata size có ý nghĩa cho thành phần chỉ được duy trì tại root mới `rx`.
9. Union by size không nén: O(log n) worst-case mỗi find. Kết hợp path compression: O(α(n)) amortized trên chuỗi thao tác.
10. α(n) là cận khấu hao cho chuỗi thao tác; một lần find riêng vẫn có thể đi qua O(log n) nút theo cận chiều cao.
11. Khi `find(u) == find(v)`, hai đỉnh đã cùng thành phần; thêm cạnh sẽ tạo chu trình nên bỏ qua.
12. Không. DSU chuẩn hỗ trợ hợp nhất nhưng không hỗ trợ tách thành phần khi xóa cạnh; cần thuật toán/cấu trúc dynamic connectivity khác.

## Ghi nhớ

Union by size nối gốc của thành phần **ít phần tử hơn** dưới gốc thành phần lớn hơn, rồi cộng size ở gốc mới. Mỗi lần độ sâu một phần tử tăng, kích thước tập chứa nó ít nhất gấp đôi; vì vậy chiều cao là O(log n).

Union by rank nối gốc rank thấp dưới gốc rank cao. Khi hai rank bằng nhau, chọn một gốc làm cha và chỉ tăng rank của gốc đó một đơn vị. Rank bị chặn bởi log₂n vì một gốc rank r cần ít nhất \(2^r\) phần tử. **Sau path compression, rank không còn là chiều cao thực tế và không được giảm theo chiều cao.**

Kết hợp một trong hai heuristic với path compression cho chi phí khấu hao O(α(n)) mỗi thao tác trên chuỗi thao tác DSU; nếu không nén, mỗi find vẫn O(log n) worst-case. Size hữu ích khi cần biết số phần tử của thành phần; rank đủ để quyết định hướng nối mà không cần lưu kích thước. Cả hai đều cần hợp nhất hai gốc, cập nhật metadata đúng tại gốc mới và không thay đổi gì khi hai phần tử đã cùng tập.
