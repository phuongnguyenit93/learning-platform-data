# Phân biệt hạng với chiều cao thực sau khi nén đường đi

Trong cấu trúc **tập hợp rời nhau (Disjoint Set Union — DSU, hay Union-Find)**, mỗi phần tử thuộc đúng một tập hợp. Ta cần nhanh chóng tìm đại diện của tập chứa một phần tử và hợp nhất hai tập khi có quan hệ mới. Một cách triển khai hiệu quả dùng cây cha-con, kết hợp hai kỹ thuật **union by rank** và **path compression**.

Tên `rank` dễ gây nhầm lẫn: nó thường được giới thiệu như một ước lượng chiều cao của cây. Nhưng sau khi nén đường đi, các liên kết cha thay đổi và cây thấp đi, trong khi giá trị `rank` **không bị giảm hoặc tính lại**. Vì vậy rank không còn là chiều cao hiện tại. Nó là metadata được duy trì theo quy tắc hợp nhất và vẫn đóng vai trò **cận trên cho chiều cao thực của cây gốc**.

Bài thuộc chương **Tập hợp rời nhau** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; đồng thời học bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này tập trung phân biệt **hạng (rank) và chiều cao thực (actual height) sau path compression**, cách rank được cập nhật, các bất biến mà nó bảo đảm và hệ quả về độ phức tạp.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả DSU bằng mảng `parent` và giải thích vai trò của đại diện (representative/root).
2. Định nghĩa chiều cao thực của cây DSU theo số cạnh từ root tới nút sâu nhất.
3. Giải thích rank được khởi tạo và cập nhật thế nào trong union by rank.
4. Chứng minh rank của root là cận trên cho chiều cao thực của cây.
5. Giải thích vì sao path compression làm giảm chiều cao nhưng không giảm rank.
6. Phân biệt rank, height, depth và size của một tập hợp.
7. Chứng minh một root có rank `r` đại diện cho tập có ít nhất `2^r` phần tử.
8. Phân biệt cận worst-case `O(log n)` với cận khấu hao `O(α(n))` khi kết hợp union by rank và path compression.
9. Đọc và triển khai đúng `find` cùng `union` mà không cập nhật rank sai.
10. Nhận diện các lỗi phổ biến khi dùng rank như thể nó là chiều cao hiện tại.

## 2. DSU biểu diễn các tập hợp bằng cây cha-con

DSU hỗ trợ hai thao tác chính:

- `find(x)`: trả về đại diện của tập chứa `x`.
- `union(a, b)`: hợp nhất hai tập chứa `a` và `b`; nếu đã cùng tập thì không thay đổi cấu trúc.

Mỗi phần tử là một nút. Mảng `parent` lưu cha của từng nút:

```text
parent[x] = x    nếu x là root/đại diện
parent[x] = p    nếu p là cha trực tiếp của x

Ví dụ:

       0
      / \
     1   2
        /
       3

parent[0] = 0
parent[1] = 0
parent[2] = 0
parent[3] = 2
```

Các phần tử `0, 1, 2, 3` cùng thuộc một tập vì đi theo liên kết `parent` từ bất kỳ phần tử nào cũng tới root `0`.

Root tự làm cha của chính nó. Một số cài đặt dùng `-1` hoặc `None` để biểu diễn root; bài này dùng quy ước `parent[root] == root` để mã giả và ví dụ thống nhất.

## 3. Phân biệt depth, height, rank và size

Bốn đại lượng có ý nghĩa khác nhau:

| Đại lượng | Ý nghĩa | Có thay đổi sau path compression? |
|---|---|---|
| **Depth của nút `x`** | Số cạnh từ root tới `x` | Có thể giảm |
| **Height của cây** | Depth lớn nhất trong cây, tức đường root–leaf dài nhất theo số cạnh | Có thể giảm |
| **Rank của root** | Metadata được duy trì bởi union by rank, dùng làm cận trên cho height | Không giảm |
| **Size của tập** | Số phần tử thuộc component | Không đổi chỉ vì path compression |

Ví dụ:

```text
       root
        |
        a
        |
        b
        |
        x

depth(x) = 3
height(tree) ít nhất là 3
```

Sau khi `find(x)` nén đường đi:

```text
       root
      / | \
     a  b  x

depth(x) = 1
height(tree) có thể giảm xuống 1
```

`rank` không phải depth của một nút cụ thể và cũng không phải số phần tử. Nó là thông tin về lịch sử hợp nhất, được cập nhật rất ít lần.

## 4. Union by rank hoạt động thế nào?

Khi hợp nhất hai tập, trước hết phải tìm hai root:

```text
ra = find(a)
rb = find(b)
```

Nếu `ra == rb`, hai phần tử đã thuộc cùng một tập; không cần làm gì.

Nếu khác nhau, **union by rank** gắn root có rank nhỏ hơn làm con của root có rank lớn hơn:

- Nếu `rank[ra] < rank[rb]`, đặt `parent[ra] = rb`.
- Nếu `rank[ra] > rank[rb]`, đặt `parent[rb] = ra`.
- Nếu rank bằng nhau, chọn một root làm cha và tăng rank của root đó lên một.

```text
UNION(a, b):
    ra = FIND(a)
    rb = FIND(b)

    if ra == rb:
        return false

    if rank[ra] < rank[rb]:
        parent[ra] = rb
    else if rank[ra] > rank[rb]:
        parent[rb] = ra
    else:
        parent[rb] = ra
        rank[ra] = rank[ra] + 1

    return true
```

Điểm quan trọng: chỉ so sánh rank của **hai root hiện tại**. Rank của các nút không phải root không được dùng để quyết định root mới của một phép union.

## 5. Rank được khởi tạo ra sao?

Ban đầu, mỗi phần tử là một tập riêng có một nút:

```text
parent[i] = i
rank[i] = 0
```

Một cây một nút có chiều cao bằng `0` cạnh, nên rank ban đầu bằng `0` là tự nhiên.

Khi hai root có cùng rank `r` được hợp nhất:

1. Một root trở thành con trực tiếp của root còn lại.
2. Chiều cao tối đa có thể tăng thêm một.
3. Rank của root mới tăng từ `r` lên `r+1`.

Nếu hai root khác rank, root có rank nhỏ hơn được gắn dưới root có rank lớn hơn. Rank của root lớn hơn **không đổi**.

Vì thế rank chỉ tăng khi hai root có rank bằng nhau. Rank không tăng sau mọi phép union, và cũng không giảm trong bất kỳ thao tác chuẩn nào.

## 6. Rank là cận trên của chiều cao, không phải chiều cao thực

Với DSU dùng union by rank và path compression, bất biến quan trọng là:

\[
\boxed{\operatorname{height}(T_r)\le \operatorname{rank}(r)}
\]

với `r` là root của cây `T_r`. Chiều cao được đo bằng số cạnh trên đường dài nhất từ root tới một nút trong cây.

### Chứng minh bằng quy nạp theo các phép union

**Cơ sở:** Một tập ban đầu có một nút. Height bằng `0`, rank bằng `0`, nên bất đẳng thức đúng.

**Bước quy nạp:** Giả sử hai cây có root rank `r_1`, `r_2`, và height mỗi cây không vượt quá rank của root tương ứng.

- Nếu `r_1 < r_2`, cây thứ nhất được gắn dưới root thứ hai. Chiều cao mới không vượt quá `max(r_2, r_1+1)`. Vì rank là số nguyên và `r_1 < r_2`, ta có `r_1+1 ≤ r_2`; height mới không vượt quá `r_2`. Rank root mới vẫn là `r_2`.
- Nếu `r_1 > r_2`, lập luận đối xứng.
- Nếu `r_1 = r_2 = r`, một root được gắn dưới root kia. Height mới không vượt quá `r+1`, đồng thời rank root mới được tăng thành `r+1`.

Do đó bất biến vẫn đúng sau union. Path compression chỉ thay parent của một nút bằng một tổ tiên gần root hơn; nó không thể làm đường đi dài ra. Vì vậy bất đẳng thức tiếp tục đúng sau find.

**Kết luận:** rank root luôn là một cận trên cho height hiện tại, nhưng có thể lớn hơn height thực.

## 7. Path compression thay đổi điều gì?

`find(x)` đi theo các liên kết parent tới root. Với **full path compression**, sau khi tìm được root, mọi nút trên đường đi được nối trực tiếp tới root:

```text
FIND(x):
    if parent[x] != x:
        parent[x] = FIND(parent[x])
    return parent[x]
```

Ví dụ trước khi gọi `find(7)`:

```text
       0
       |
       2
       |
       4
       |
       7
```

Sau `find(7)`:

```text
       0
     / | \
    2  4  7
```

Các nút trên đường đi được nối thẳng về root `0`. Điều này làm các lần `find` sau trên những nút đó nhanh hơn.

Path compression thay đổi **parent pointer và depth thực tế**. Nó không thay đổi thành viên của tập, root đại diện, rank hay size.

## 8. Vì sao không giảm rank sau path compression?

Rank được dùng để quyết định cách gắn hai root trong các phép union tương lai. Nó được thiết kế như một **cận trên lịch sử**, không phải một phép đo phải luôn bằng hình dạng cây hiện tại.

Giả sử root có rank `3`, cây từng có height `3`. Sau một số lần find, mọi nút có thể được nối trực tiếp về root và height thực giảm còn `1`.

Ta vẫn giữ:

```text
rank[root] = 3
actual_height(root_tree) = 1
```

Không giảm rank vì:

1. Bất biến `height ≤ rank` vẫn đúng.
2. Rank root vẫn giúp chứng minh giới hạn kích thước component và chiều cao.
3. Nếu giảm rank dựa trên height hiện tại, mỗi lần nén có thể cần tính lại chiều cao của cả cây, làm mất hiệu quả của DSU.
4. Các phép union chỉ cần so sánh rank của root; không cần biết chiều cao chính xác.

Nói cách khác, **path compression cải thiện hình dạng cây mà không cần viết lại lịch sử rank**.

## 9. Ví dụ cụ thể: rank 3 nhưng height thực bằng 1

Xét tám phần tử `0..7`, ban đầu mỗi phần tử là một tập riêng, rank đều bằng `0`. Thực hiện các phép union theo thứ tự:

```text
UNION(0, 1)
UNION(2, 3)
UNION(0, 2)
UNION(4, 5)
UNION(6, 7)
UNION(4, 6)
UNION(0, 4)
```

Mỗi lần ghép hai root cùng rank làm rank root tăng một. Cấu trúc cuối cùng trước khi nén đầy đủ:

```text
                 0 (rank 3)
               /   |    \
              1    2     4
                   |    / \
                   3   5   6
                           |
                           7

Đường dài nhất: 0 → 4 → 6 → 7
Actual height = 3
Rank của root 0 = 3
```

Tiếp theo, gọi `find` trên từng phần tử. Full path compression đưa tất cả phần tử về root:

```text
                 0 (rank 3)
             / / / | \ \ \
            1 2 3  4 5 6 7

Actual height = 1
Rank của root 0 vẫn = 3
```

Ví dụ này thể hiện trực tiếp:

| Đại lượng | Trước nén đầy đủ | Sau nén đầy đủ |
|---|---:|---:|
| Số phần tử | 8 | 8 |
| Rank của root | 3 | 3 |
| Height thực | 3 | 1 |
| Số component | 1 | 1 |

Rank không phải số đo hình dạng cây tại thời điểm hiện tại.

## 10. Rank không phải size của component

Rank và size đều được lưu như metadata ở một số cài đặt, nhưng ý nghĩa khác nhau:

- `size[root]` là số phần tử chính xác trong component.
- `rank[root]` là một cận liên quan tới chiều cao, tăng theo quy tắc union by rank.

Một root rank `3` có ít nhất `2^3 = 8` phần tử. Nhưng component có thể lớn hơn rất nhiều, chẳng hạn 100 hoặc 1.000 phần tử, trong khi rank vẫn là `3` nếu các lần hợp nhất không làm hai root cùng rank gặp nhau để tăng rank.

Nếu dùng **union by size**, ta gắn cây có size nhỏ hơn dưới cây có size lớn hơn và cập nhật size của root mới. Đó là một heuristic khác. Không được lấy công thức cập nhật size rồi áp dụng cho rank, hoặc ngược lại.

## 11. Vì sao component có rank r phải có ít nhất 2^r phần tử?

Một bất biến quan trọng của union by rank:

\[
\boxed{\operatorname{size}(T_r)\ge 2^r}
\]

với `r` là rank của root.

### Chứng minh bằng quy nạp

**Cơ sở:** Ban đầu mỗi component có một phần tử và rank `0`. Ta có:

\[
1=2^0.
\]

**Bước quy nạp:** Rank của một root chỉ tăng từ `r` lên `r+1` khi hợp nhất hai root có cùng rank `r`.

Theo giả thiết quy nạp, mỗi component trước khi hợp nhất có ít nhất `2^r` phần tử. Hai component rời nhau nên component mới có ít nhất:

\[
2^r+2^r=2^{r+1}
\]

phần tử. Nếu union hai root khác rank, rank root mới không tăng và size chỉ tăng hoặc giữ nguyên, nên bất đẳng thức vẫn đúng.

Path compression không thêm hoặc xóa phần tử, nên cũng không làm thay đổi size component hay phá bất biến này.

Từ `2^r ≤ n`, suy ra:

\[
\boxed{r\le \lfloor\log_2 n\rfloor.}
\]

Kết hợp với `height ≤ rank`, ta có:

\[
\boxed{\operatorname{height}(T)\le \lfloor\log_2 n\rfloor.}
\]

Đây là lý do union by rank một mình đã đủ bảo đảm chiều cao `O(log n)`.

## 12. Rank của nút không phải root có ý nghĩa gì?

Sau khi một root được gắn dưới root khác, trường rank của nút vừa mất vai trò root thường vẫn giữ nguyên giá trị cũ. Nó không được giảm hoặc cập nhật theo chiều sâu mới.

Ví dụ:

```text
Trước:
    A(rank 2)       B(rank 2)

Union:
    B trở thành con của A
    rank[A] = 3
    rank[B] = 2 (giữ nguyên)

       A(3)
       |
       B(2)
```

Sau đó `find(B)` trả về `A`. Nếu path compression nối `B` thẳng tới `A`, rank của `B` vẫn là `2`.

Khi thực hiện `union(x, y)`, thuật toán gọi find để lấy root trước, rồi chỉ đọc `rank[root]`. Rank của node không phải root là dữ liệu cũ, không phải chiều cao của subtree hiện tại và không được dùng làm rank đại diện cho cả component.

Một bất biến phụ của union by rank là rank tăng nghiêm ngặt khi đi từ node con lên parent:

\[
\operatorname{rank}(x)<\operatorname{rank}(\operatorname{parent}(x))
\]

với mọi node không phải root. Path compression nối node trực tiếp tới một tổ tiên có rank còn lớn hơn, nên bất biến này vẫn được giữ.

## 13. Full path compression, path splitting và path halving

Có nhiều cách nén đường đi:

| Biến thể | Cách cập nhật | Đặc điểm |
|---|---|---|
| Full path compression | Mọi node trên đường đi trỏ trực tiếp tới root | Nén mạnh sau mỗi find |
| Path splitting | Mỗi node trên đường đi trỏ tới ông/bà của nó khi duyệt | Cập nhật dần trên đường đi |
| Path halving | Thường cập nhật mỗi node thứ hai trỏ tới ông/bà | Ít phép ghi parent hơn trong một số cài đặt |

Ví dụ full path compression:

```text
Trước:  r → a → b → c → x
Sau:    r → a
        r → b
        r → c
        r → x
```

Path splitting và path halving không nhất thiết làm mọi node thành con trực tiếp của root sau một lần find. Tuy nhiên, khi kết hợp với union by rank, chúng cũng đạt các cận khấu hao gần như tương đương trong phân tích chuẩn.

Điểm chung cần giữ: các kỹ thuật này chỉ sửa parent pointer để đi gần root hơn; chúng không giảm rank.

## 14. Cài đặt DSU bằng Python

Ví dụ sau dùng union by rank và full path compression:

```python
class DisjointSetUnion:
    def __init__(self, n):
        self.parent = list(range(n))
        self.rank = [0] * n
        self.components = n

    def find(self, x):
        if self.parent[x] != x:
            self.parent[x] = self.find(self.parent[x])
        return self.parent[x]

    def union(self, a, b):
        ra = self.find(a)
        rb = self.find(b)

        if ra == rb:
            return False

        if self.rank[ra] < self.rank[rb]:
            self.parent[ra] = rb
        elif self.rank[ra] > self.rank[rb]:
            self.parent[rb] = ra
        else:
            self.parent[rb] = ra
            self.rank[ra] += 1

        self.components -= 1
        return True

    def connected(self, a, b):
        return self.find(a) == self.find(b)

    def component_count(self):
        return self.components
```

### Những điểm cần chú ý trong code

- `find` chỉ sửa `parent`; không sửa `rank`.
- `union` phải gọi `find` trước để lấy đại diện hiện tại.
- Chỉ khi hai root có rank bằng nhau mới tăng rank của root được chọn làm cha.
- Nếu hai phần tử đã cùng root, `union` trả `False` và không giảm số component.
- `components` giảm đúng một khi hai component khác nhau được hợp nhất.

Với đầu vào chỉ số nguyên `0..n-1`, code trên không kiểm tra biên chỉ số. Một API sản phẩm cần xác thực đầu vào hoặc quy định rõ miền chỉ số.

## 15. Ví dụ kiểm tra rank không giảm khi find

```python
dsu = DisjointSetUnion(8)

for a, b in [
    (0, 1),
    (2, 3),
    (0, 2),
    (4, 5),
    (6, 7),
    (4, 6),
    (0, 4),
]:
    dsu.union(a, b)

root = dsu.find(0)
rank_before = dsu.rank[root]

# Nén đường đi của tất cả phần tử.
for x in range(8):
    dsu.find(x)

rank_after = dsu.rank[dsu.find(0)]

assert rank_before == 3
assert rank_after == 3
assert all(dsu.find(x) == root for x in range(8))
```

Sau vòng lặp, mọi phần tử cùng trỏ trực tiếp tới root. Rank root vẫn là `3`, vì `find` không cập nhật rank.

Nếu muốn đo height thực để minh họa hoặc debug, có thể duyệt parent chain từ từng phần tử và lấy độ sâu lớn nhất. Nhưng việc đo này tốn ít nhất `O(n)` cho cả component nếu phải kiểm tra mọi nút; không nên làm trong mỗi thao tác `find` của triển khai hiệu năng cao.

## 16. Độ phức tạp nếu chỉ dùng union by rank

Không có path compression, union by rank vẫn bảo đảm:

\[
\operatorname{height}(T)\le \lfloor\log_2 n\rfloor.
\]

Vì `find` đi theo chiều cao cây:

- `find`: `O(log n)` worst-case.
- `union`: hai lần find cộng một số phép gán, nên `O(log n)` worst-case.
- Khởi tạo `n` singleton: `O(n)`.

Rank ngăn cây trở thành một chuỗi dài `n` nút khi hợp nhất. Nhưng nếu không nén đường đi, nhiều lần find trên các nút sâu vẫn phải đi qua nhiều parent pointer.

## 17. Độ phức tạp khi kết hợp union by rank và path compression

Khi dùng đồng thời union by rank và path compression (hoặc biến thể splitting/halving chuẩn), chuỗi thao tác có cận khấu hao:

\[
\boxed{O(\alpha(n))\text{ cho mỗi thao tác DSU}}
\]

ở cách viết phổ biến, với `α(n)` là **hàm Ackermann nghịch đảo**. Chính xác hơn, với `m` thao tác trên `n` phần tử, tổng thời gian thường được chặn bởi:

\[
O((n+m)\alpha(n)).
\]

Hàm `α(n)` tăng cực chậm; với mọi kích thước dữ liệu có thể gặp trong thực tế, nó chỉ là một số rất nhỏ.

Tuy nhiên, cần phân biệt ba phát biểu:

1. **Worst-case của một lần find riêng lẻ:** vẫn có thể là `O(log n)` vì cây trước khi nén có chiều cao không vượt quá rank, và rank không vượt `log₂ n`.
2. **Amortized của chuỗi thao tác:** nhờ path compression và union by rank, chi phí trung bình khấu hao là `O(α(n))`.
3. **Rank:** không phải cận thời gian trực tiếp của mọi thao tác; nó giúp giới hạn chiều cao và là một phần của chứng minh.

Không nên viết rằng mỗi lần `find` chắc chắn chạy `O(1)` worst-case. Cận inverse-Ackermann là cận khấu hao cho chuỗi thao tác.

## 18. Vì sao không thể lấy rank làm height để báo cáo?

Giả sử một hệ thống log:

```text
component = {0, 1, 2, 3, 4, 5, 6, 7}
rank[root] = 3
actual_height = 1
```

Nếu báo `height = rank[root]`, hệ thống sẽ báo `3` trong khi chiều cao hiện tại chỉ là `1`. Điều này không làm thuật toán union by rank sai, nhưng làm sai số đo nếu mục tiêu là:

- Ước lượng số parent pointer mà một find tiếp theo phải đi qua.
- Vẽ hình dạng cây hiện tại.
- Đo tác động thực tế của path compression.
- Tối ưu hoặc debug một cấu trúc đang chạy.

Nếu thật sự cần height hiện tại, phải đo từ các liên kết parent hiện tại. Nếu chỉ cần quyết định root nào làm cha trong union, dùng rank như metadata là đúng.

## 19. Rank và height trong các tình huống cụ thể

| Tình huống | Rank root | Height thực | Lý do |
|---|---:|---:|---|
| Singleton mới | 0 | 0 | Một node, không có cạnh |
| Ghép hai singleton | 1 | 1 | Hai root cùng rank |
| Ghép hai cây rank 1 | 2 | Có thể 2 | Root thấp hơn được gắn dưới root mới |
| Find nén một đường sâu | Không đổi | Không tăng, thường giảm | Parent được nối gần root hơn |
| Find nén toàn bộ component | Không đổi | Có thể còn 1 | Mọi node không phải root trỏ thẳng root |
| Union với root rank thấp hơn | Rank root cao không đổi | Không vượt rank root | Cây thấp được gắn dưới cây cao |

Lưu ý: sau path compression, height không nhất thiết giảm ngay trong mọi lần find. Nếu find đi qua một node đã trực tiếp là con root, hình dạng có thể không đổi. Nhưng path compression không làm height tăng.

## 20. Những lỗi thường gặp

| Lỗi | Vì sao sai? | Cách đúng |
|---|---|---|
| Giảm `rank[root]` sau mỗi find | Rank không phải height hiện tại | Giữ rank; chỉ path compression parent |
| Tăng rank sau mọi union | Chỉ union hai root cùng rank mới tăng rank | So sánh rank hai root trước khi gắn |
| So sánh rank của `a`, `b` trước find | `a`, `b` có thể không phải root | Gọi find rồi so sánh `rank[ra]`, `rank[rb]` |
| Dùng rank như size | Rank không phải số phần tử | Nếu cần size chính xác, lưu `size[root]` |
| Cho rằng rank luôn bằng height | Path compression làm height giảm nhưng rank giữ nguyên | Xem rank là cận trên/historical metadata |
| Cập nhật rank của mọi node trên đường nén | Không cần và phá ý nghĩa rank | Find chỉ cập nhật parent |
| Dùng rank của node không phải root | Rank đó là giá trị cũ, không đại diện component | Chỉ dùng rank của representative |
| Quên trường hợp hai root bằng nhau | Có thể tăng rank sai hoặc tạo chu trình | Trả về ngay nếu `ra == rb` |
| Nhầm height tính số node với số cạnh | Có thể lệch một đơn vị trong công thức | Nêu quy ước; bài này tính số cạnh |
| Nói một find luôn `O(α(n))` worst-case | Nhầm amortized với worst-case | Phân biệt chi phí đơn lẻ và chuỗi thao tác |
| Dùng `rank` làm depth của node | Rank không lưu vị trí của từng node | Theo dõi parent chain nếu cần depth |

## 21. Bài tập vận dụng

**Bài 1 — Định nghĩa.** Rank và height khác nhau ở điểm nào sau path compression?

**Gợi ý:** Height đo cấu trúc parent hiện tại và có thể giảm; rank là metadata không giảm, dùng làm cận trên cho height.

**Bài 2 — Union.** Hai root có rank lần lượt là `2` và `4`. Root nào được gắn dưới root nào? Rank mới thay đổi ra sao?

**Gợi ý:** Root rank `2` thành con của root rank `4`; rank root `4` giữ nguyên.

**Bài 3 — Bằng rank.** Hai root cùng rank `3` được hợp nhất. Rank root mới là bao nhiêu?

**Gợi ý:** `4`, vì chỉ khi hai root bằng rank mới tăng một.

**Bài 4 — Path compression.** Một root rank `3` có height `3`. Sau khi nén mọi đường đi, height giảm còn `1`. Rank phải thay đổi không?

**Gợi ý:** Không. Rank vẫn bằng `3`; bất biến `height ≤ rank` vẫn đúng.

**Bài 5 — Size bound.** Một root có rank `5`. Component của nó có ít nhất bao nhiêu phần tử?

**Gợi ý:** `2^5 = 32`.

**Bài 6 — Rank bound.** Một component có `64` phần tử. Rank root không thể vượt quá bao nhiêu?

**Gợi ý:** `floor(log₂ 64)=6`.

**Bài 7 — Rank không phải size.** Một component có 1.000 phần tử nhưng root rank `3` có mâu thuẫn không?

**Gợi ý:** Không. Rank chỉ cho cận dưới `2^3=8` phần tử, không bằng size.

**Bài 8 — Node không phải root.** Một node rank `2` được gắn dưới root rank `3`, sau đó path compression nối thẳng nó về root. Rank của node đó có đổi không?

**Gợi ý:** Không. Rank cũ giữ nguyên và chỉ rank của root được dùng trong union.

**Bài 9 — Worst-case.** Nếu chỉ dùng union by rank, `find` có thể tốn tối đa bao nhiêu theo `n`?

**Gợi ý:** `O(log n)` vì height không vượt `floor(log₂ n)`.

**Bài 10 — Amortized.** Khi dùng union by rank và path compression, cận khấu hao thường viết là gì?

**Gợi ý:** `O(α(n))` cho mỗi thao tác trên chuỗi; tổng thường viết `O((n+m)α(n))`.

**Bài 11 — Cài đặt.** Trong hàm `find` đệ quy, dòng nào thực hiện full path compression?

**Gợi ý:** `parent[x] = find(parent[x])`.

**Bài 12 — Chọn metadata.** Một ứng dụng cần biết chính xác số phần tử trong component. Nên dùng rank hay size?

**Gợi ý:** Dùng `size[root]`; rank không phải số lượng phần tử.

## 22. Checklist khi đọc hoặc triển khai DSU

Trước khi kết luận rank có nghĩa gì, hãy kiểm tra:

1. **Quy ước root:** `parent[root] == root` hay dùng sentinel khác?
2. **Rank khởi tạo:** singleton có rank `0` theo quy ước chiều cao tính bằng cạnh?
3. **Union:** đã gọi find để lấy root trước khi so sánh rank?
4. **Bằng rank:** chỉ tăng rank khi hai root có rank bằng nhau?
5. **Khác rank:** root rank thấp hơn được gắn dưới root rank cao hơn?
6. **Path compression:** find chỉ thay parent pointer, không giảm rank?
7. **Rank root:** có đang được hiểu là cận trên của height thay vì height thực?
8. **Non-root rank:** có tránh dùng rank cũ của node không phải root để quyết định union?
9. **Size:** nếu cần cardinality chính xác, có lưu size riêng?
10. **Height:** nếu cần height hiện tại, có đo từ parent pointer thay vì đọc rank?
11. **Complexity:** có phân biệt worst-case `O(log n)` với amortized `O(α(n))`?
12. **Component count:** union chỉ giảm số component khi hai root khác nhau?

## 23. Tổng kết

Trong DSU dùng union by rank, **rank là metadata được xây dựng từ lịch sử hợp nhất**, không phải chiều cao thực của cây tại mọi thời điểm. Rank chỉ tăng khi hợp nhất hai root có cùng rank; nếu rank khác nhau, root thấp hơn được gắn dưới root cao hơn và rank của root mới không đổi.

Path compression thay parent pointer để đưa các nút trên đường tìm về gần root hơn. Nó có thể làm height thực giảm mạnh, nhưng **không giảm rank**. Bất biến quan trọng vẫn là:

\[
\operatorname{height}(T_r)\le\operatorname{rank}(r)
\quad\text{và}\quad
\operatorname{size}(T_r)\ge 2^{\operatorname{rank}(r)}.
\]

Do đó rank không vượt `log₂ n`, union by rank một mình bảo đảm height `O(log n)`, còn khi kết hợp path compression, chuỗi thao tác đạt cận khấu hao inverse-Ackermann `O(α(n))`. Khi đọc code hoặc phân tích hiệu năng, hãy dùng **rank để chọn root trong union**, dùng **parent pointer để xác định cấu trúc hiện tại**, và dùng **size riêng** nếu cần biết số phần tử chính xác.
