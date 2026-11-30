# Giới hạn đối với việc tách nhóm hoặc xóa liên kết

Disjoint Set Union (DSU), còn gọi là **Union-Find**, rất hiệu quả khi bài toán chỉ cần ghép hai nhóm và hỏi hai phần tử có thuộc cùng nhóm hay không. Nhưng cấu trúc này có một giới hạn căn bản: nó được thiết kế cho các nhóm chỉ **nhập lại với nhau**, không được thiết kế để tách một nhóm đã hợp nhất hoặc xóa một liên kết tùy ý.

Giới hạn đó quan trọng trong bài toán đồ thị. Khi thêm cạnh, DSU có thể hợp nhất hai thành phần liên thông. Khi xóa cạnh, thành phần có thể vẫn liên thông nhờ một đường đi khác, hoặc có thể tách thành hai thành phần nếu cạnh bị xóa là cầu. DSU thông thường chỉ lưu phân hoạch thành các nhóm, nên không còn đủ thông tin để phân biệt hai trường hợp này.

Bài học thuộc chương **Tập hợp rời nhau** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; nhấn mạnh bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này tập trung vào **giới hạn đối với việc tách nhóm hoặc xóa liên kết**, gồm bản chất của thao tác hợp nhất, thông tin DSU lưu giữ, khác biệt giữa xóa cạnh và tách thành phần, rollback DSU và các lựa chọn cho connectivity động.

Sau bài học, bạn có thể:

- Mô tả DSU lưu một phân hoạch và hỗ trợ hợp nhất theo hướng đơn điệu.
- Giải thích vì sao không thể đảo ngược một lệnh `union` chỉ từ trạng thái DSU hiện tại.
- Phân biệt xóa một cạnh đồ thị với tách một nhóm thành hai nhóm.
- Dùng ví dụ đường đi và chu trình để thấy xóa cạnh có thể hoặc không thể làm tăng số thành phần.
- Giải thích vì sao path compression làm việc hoàn tác khó hơn.
- Cài đặt DSU có rollback bằng union-by-size và không path compression.
- Mô tả cách xử lý connectivity động offline bằng segment tree trên trục thời gian.
- Nhận biết khi nào cần Euler Tour Tree, Link-Cut Tree hoặc cấu trúc dynamic connectivity tổng quát.

## 1. DSU lưu điều gì?

DSU quản lý một tập phần tử được chia thành các **tập con rời nhau**. Mỗi phần tử thuộc đúng một tập. Các tập này thường được gọi là thành phần hoặc nhóm.

Hai thao tác cốt lõi:

- `find(x)`: trả về đại diện của nhóm chứa `x`.
- `union(a, b)`: hợp nhất nhóm chứa `a` và nhóm chứa `b`; nếu chúng đã cùng nhóm thì trạng thái không đổi.

Một cách cài đặt phổ biến dùng mảng `parent`:

- Nếu `parent[x] == x`, `x` là gốc đại diện của nhóm.
- Nếu không, `parent[x]` là nút cha của `x` trong rừng DSU.
- Các nút có cùng gốc thuộc cùng một nhóm.

Với union-by-size và path compression, chuỗi thao tác `find`/`union` có thời gian khấu hao gần hằng số, thường ký hiệu `O(α(n))`, trong đó `α` là hàm Ackermann ngược tăng cực chậm.

### 1.1. Ví dụ phân hoạch

Giả sử tập phần tử là `{A, B, C, D, E, F}`. Sau một số lần union, phân hoạch có thể là:

```text
Nhóm 1: {A, B, C}
Nhóm 2: {D, E}
Nhóm 3: {F}

find(A) = find(B) = find(C)
find(D) = find(E)
find(A) != find(D)
```

DSU trả lời được hai phần tử có cùng nhóm hay không. Nó không cần biết A được nối với B trực tiếp, hay A nối với C rồi C nối với B. Những chi tiết đó không thuộc thông tin mà DSU tiêu chuẩn cam kết lưu.

### 1.2. Hai bất biến

Một DSU hợp lệ phải giữ:

1. **Rừng cha không có chu trình:** lần theo `parent` cuối cùng phải đến một gốc.
2. **Một gốc tương ứng với một nhóm:** hai phần tử cùng nhóm khi và chỉ khi chúng có cùng gốc.

`union(a,b)` tìm hai gốc. Nếu khác nhau, nó nối một gốc vào gốc kia theo quy tắc chọn gốc, qua đó làm số nhóm giảm đúng một. Nếu hai gốc đã giống nhau, không có nhóm nào bị thay đổi.

## 2. Hợp nhất là thao tác đơn điệu

DSU tiêu chuẩn được thiết kế cho chuỗi thao tác trong đó nhóm chỉ có thể **giữ nguyên hoặc lớn hơn**:

- `find` không thay đổi phân hoạch.
- `union` có thể gộp hai nhóm thành một.
- Không có thao tác chuẩn để chia một nhóm thành hai nhóm.

Gọi `P_t` là phân hoạch sau thao tác thứ `t`. Một lần union chỉ làm các khối của phân hoạch nhập lại với nhau; nó không tách bất kỳ khối nào. Vì vậy số nhóm không tăng:

```text
Trước union:  3 nhóm
Sau union:    2 nhóm hoặc vẫn 3 nếu đã cùng nhóm

Số nhóm chỉ có thể giảm hoặc giữ nguyên.
```

Đây là tính chất **đơn điệu** của DSU. Khi bài toán chỉ thêm quan hệ kết nối, tính chất này rất phù hợp. Khi bài toán cần xóa quan hệ hoặc tách nhóm, mô hình thao tác không còn khớp với DSU tiêu chuẩn.

### 2.1. Vì sao không thể chỉ viết `split(a,b)`?

Giả sử `union(A,B)` đã gộp hai nhóm `{A}` và `{B}` thành `{A,B}`. Nếu sau đó gọi `split(A,B)`, ta cần biết:

- A và B được gộp trực tiếp bởi thao tác nào?
- Có thành viên nào khác đã được gộp vào nhóm sau đó không?
- Nhóm hiện tại hình thành từ nhiều union nào?
- Tách theo quan hệ nào: tách A khỏi B, hay chia toàn bộ nhóm thành hai phần cụ thể?

Trạng thái DSU hiện tại chỉ cho biết A và B cùng gốc. Nó không lưu lịch sử đầy đủ và không định nghĩa duy nhất cách chia nhóm.

Ví dụ hai lịch sử:

```text
Lịch sử 1:
union(A, B)
union(B, C)

Lịch sử 2:
union(A, C)
union(C, B)

Cả hai đều tạo cùng phân hoạch {A, B, C}.
Nhưng lịch sử thao tác khác nhau.
```

Nếu chỉ nhìn trạng thái DSU cuối, ta không thể khôi phục duy nhất một lịch sử để đảo ngược một union cụ thể.

## 3. Vì sao không thể đảo ngược một lần union?

Xét một lần hợp nhất hai nhóm có đại diện `ra` và `rb`. DSU có thể thực hiện:

`parent[rb] = ra`

và cập nhật kích thước nhóm của `ra`.

Nếu ngay sau đó không có thao tác khác, ta có thể lưu lại `rb` và kích thước cũ để hoàn tác. Nhưng DSU tiêu chuẩn không lưu bản ghi đó. Hơn nữa, sau nhiều lần union và path compression, một thay đổi cha có thể ảnh hưởng đến nhiều phần tử.

### 3.1. Path compression làm thay đổi nhiều liên kết

Ví dụ trước khi `find(X)`:

```text
X -> P -> Q -> R
              ^
              root
```

Sau path compression:

```text
X -----> R
P -----> R
Q -----> R
```

Kết quả phân hoạch không đổi, nhưng nhiều con trỏ cha đã được sửa. Nếu muốn quay ngược trạng thái, phải ghi lại mọi thay đổi cha do path compression tạo ra, không chỉ thay đổi của union.

Đó là lý do cài đặt rollback DSU thường **không dùng path compression**. Union-by-size vẫn giữ chiều cao cây `O(log n)`, đủ để `find` có thời gian logarithm worst-case và giúp số thay đổi cần hoàn tác nhỏ, rõ ràng.

### 3.2. Ví dụ thông tin đã mất

Giả sử DSU cho biết `{A,B,C}` là một nhóm. Hai đồ thị sau có cùng thành phần liên thông:

```text
Đồ thị 1 — đường đi:
A ---- B ---- C

Đồ thị 2 — tam giác:
    A
   / \
  B---C

Phân hoạch DSU của cả hai đều là {A,B,C}.
```

Xóa cạnh `A-B`:

- Ở đồ thị đường đi, cạnh `A-B` là cầu; nhóm tách thành `{A}` và `{B,C}`.
- Ở đồ thị tam giác, vẫn còn đường `A-C-B`; cả ba đỉnh vẫn liên thông.

DSU lưu cùng một phân hoạch cho hai đồ thị, nhưng kết quả sau xóa cạnh khác nhau. Vì vậy phân hoạch hiện tại không đủ để trả lời connectivity sau một lần xóa cạnh bất kỳ.

## 4. Xóa cạnh đồ thị không đồng nghĩa tách nhóm

Đây là khác biệt quan trọng nhất khi dùng DSU cho bài toán đồ thị.

- **Cạnh** là một quan hệ trực tiếp giữa hai đỉnh trong đồ thị.
- **Thành phần liên thông** là tập các đỉnh có đường đi nối từng cặp.
- Xóa một cạnh chỉ làm thành phần tách nếu cạnh đó là cầu trong thành phần tại thời điểm xóa.

### 4.1. Xóa cạnh không làm tách thành phần

Trong chu trình:

```text
      A
     / \
    B---C
```

Xóa cạnh `A-B` nhưng vẫn còn đường `A-C-B`. Số thành phần liên thông không đổi.

### 4.2. Xóa cạnh làm tách thành phần

Trong cây:

```text
A ---- B ---- C ---- D
```

Xóa cạnh `B-C` làm cây tách thành hai thành phần `{A,B}` và `{C,D}`.

### 4.3. DSU không lưu danh sách cạnh gốc

DSU không phải là một bản sao của đồ thị. Các liên kết `parent[x]` là liên kết nội bộ để đại diện nhóm; chúng không nhất thiết trùng với các cạnh của đồ thị đầu vào.

Khi union hai thành phần, DSU chọn một gốc làm cha của gốc kia. Lựa chọn đó có thể chỉ phục vụ tối ưu chiều cao và không phản ánh cạnh nào đã kết nối hai thành phần trong đồ thị.

Vì vậy:

- Không được xóa `parent[x]` rồi coi như đã xóa cạnh đồ thị.
- Không được coi các cạnh trong rừng DSU là cây khung của đồ thị ban đầu.
- Không thể xác định một cạnh đồ thị có phải cầu chỉ bằng cách nhìn `parent`.

Muốn hỗ trợ xóa cạnh, phải giữ thêm thông tin cấu trúc đồ thị hoặc dùng thuật toán dynamic connectivity.

## 5. Trường hợp DSU vẫn phù hợp

DSU rất phù hợp khi quan hệ chỉ được thêm vào và không bao giờ bị xóa:

- Kết nối hai thành phần mạng theo thời gian.
- Kiểm tra hai đỉnh có thuộc cùng thành phần sau khi thêm cạnh.
- Phát hiện cạnh tạo chu trình khi xây dựng đồ thị tăng dần.
- Kruskal: hợp nhất các thành phần khi chọn cạnh của cây khung nhỏ nhất.
- Gom nhóm tương đương trong bài toán phân lớp.

Trong các bài toán này, ta có thể xử lý mọi union theo thứ tự và phân hoạch chỉ co lại.

### 5.1. Khi có nhiều truy vấn nhưng không có xóa

Nếu có `n` phần tử và `q` thao tác, với union-by-size + path compression:

- Khởi tạo: `O(n)`.
- Một `find` hoặc `union`: `O(α(n))` khấu hao.
- Chuỗi thao tác: gần tuyến tính `O((n+q) α(n))`.
- Bộ nhớ: `O(n)`.

Nếu có thêm thao tác xóa hoặc tách, cận này không còn mô tả được toàn bộ bài toán vì DSU tiêu chuẩn không thể thực hiện thao tác đó.

## 6. Giải pháp 1: lưu lịch sử và rollback DSU

Nếu bài toán cần quay lại một trạng thái trước đó theo thứ tự **vào rồi ra (LIFO)**, có thể dùng DSU có rollback.

Rollback DSU không hỗ trợ xóa một union tùy ý ở giữa lịch sử. Nó hỗ trợ hoàn tác một **hậu tố thao tác**, thường quay lại một snapshot đã lưu.

### 6.1. Nguyên tắc

1. Dùng union-by-size để giới hạn chiều cao cây.
2. Không dùng path compression, để `find` không sửa nhiều liên kết.
3. Trước mỗi union thành công, ghi vào history những giá trị sẽ bị thay đổi.
4. `snapshot()` trả về độ dài history hiện tại.
5. `rollback(s)` khôi phục lần lượt các thay đổi cho đến khi history có độ dài `s`.

Với union-by-size, mỗi lần một gốc trở thành con của gốc khác, kích thước cây chứa nó ít nhất tăng gấp đôi. Do đó chiều cao tối đa là `O(log n)`.

### 6.2. Cài đặt Python

```python
class RollbackDSU:
    def __init__(self, n: int):
        self.parent = list(range(n))
        self.size = [1] * n
        self.components = n
        # Mỗi bản ghi: (gốc con, gốc cha, kích thước cũ của gốc cha).
        self.history: list[tuple[int, int, int]] = []

    def find(self, x: int) -> int:
        # Cố ý không path compression để rollback đơn giản.
        while self.parent[x] != x:
            x = self.parent[x]
        return x

    def snapshot(self) -> int:
        return len(self.history)

    def union(self, a: int, b: int) -> bool:
        ra = self.find(a)
        rb = self.find(b)

        if ra == rb:
            return False

        # Gắn cây nhỏ hơn dưới cây lớn hơn.
        if self.size[ra] < self.size[rb]:
            ra, rb = rb, ra

        self.history.append((rb, ra, self.size[ra]))
        self.parent[rb] = ra
        self.size[ra] += self.size[rb]
        self.components -= 1
        return True

    def rollback(self, snap: int) -> None:
        if not 0 <= snap <= len(self.history):
            raise ValueError("Snapshot không hợp lệ")

        while len(self.history) > snap:
            child_root, parent_root, old_parent_size = (
                self.history.pop()
            )
            self.parent[child_root] = child_root
            self.size[parent_root] = old_parent_size
            self.components += 1

    def connected(self, a: int, b: int) -> bool:
        return self.find(a) == self.find(b)

    def component_size(self, x: int) -> int:
        return self.size[self.find(x)]
```

### 6.3. Ví dụ snapshot và rollback

```python
dsu = RollbackDSU(5)  # 0, 1, 2, 3, 4

dsu.union(0, 1)
base = dsu.snapshot()

dsu.union(1, 2)
dsu.union(3, 4)
assert dsu.connected(0, 2)
assert dsu.components == 2

dsu.rollback(base)
assert dsu.connected(0, 1)
assert not dsu.connected(0, 2)
assert not dsu.connected(3, 4)
assert dsu.components == 4
```

`base` đại diện cho trạng thái sau `union(0,1)`. Rollback xóa hiệu lực hai union được thực hiện sau snapshot, nhưng giữ nguyên union trước snapshot.

### 6.4. Độ phức tạp và giới hạn

Vì không path compression và có union-by-size:

- `find`: `O(log n)` worst-case.
- `union`: `O(log n)` worst-case, không tính chi phí lưu history là hằng số.
- `snapshot`: `O(1)`.
- Mỗi lần rollback: `O(k)` với `k` là số union thành công bị hoàn tác.
- Bộ nhớ history: `O(u)` với `u` là số union thành công chưa bị rollback.

Rollback chỉ quay về snapshot theo thứ tự ngược. Nó không thể xóa một cạnh cũ bất kỳ rồi giữ nguyên tất cả thao tác xảy ra sau cạnh đó mà không tính toán lại các trạng thái liên quan.

Snapshot dạng số nguyên là độ dài history, nên chỉ dùng để quay về một tiền tố vẫn thuộc nhánh lịch sử hiện tại. Sau khi rollback rồi tạo một nhánh thao tác mới, không dùng lại snapshot cũ của nhánh đã bị loại bỏ như thể nó là mã định danh trạng thái duy nhất.

### 6.5. Vì sao không dùng path compression ở đây?

Path compression có thể thay đổi nhiều `parent` trong một lần `find`. Để rollback chính xác, phải ghi lại mọi liên kết bị sửa và khôi phục theo đúng thứ tự. Điều đó làm history lớn hơn và phân tích phức tạp hơn.

Union-by-size không path compression cho chiều cao `O(log n)`, đủ để nhiều thuật toán offline chạy hiệu quả. Đây là đánh đổi có chủ ý: `find` chậm hơn DSU chuẩn một chút, đổi lại hoàn tác dễ và rẻ.

## 7. Giải pháp 2: connectivity động offline bằng segment tree trên thời gian

Một bài toán **dynamic connectivity offline** cho trước toàn bộ chuỗi thao tác:

- Thêm cạnh.
- Xóa cạnh.
- Hỏi hai đỉnh có còn liên thông không?

Vì toàn bộ lịch sử đã biết, ta có thể xác định khoảng thời gian mỗi cạnh tồn tại rồi kết hợp segment tree trên trục thời gian với rollback DSU.

### 7.1. Chuyển cạnh thành khoảng thời gian hoạt động

Giả sử một cạnh `e` được thêm tại thời điểm `l` và xóa tại thời điểm `r`. Ta xem nó đang hoạt động trên khoảng nửa mở:

`[l, r)`.

Nghĩa là cạnh có hiệu lực ở các thời điểm `l, l+1, ..., r-1`, không còn hiệu lực tại `r`.

Nếu cạnh chưa bị xóa đến hết chuỗi thao tác `Q`, khoảng của nó là `[l,Q)`.

Với cạnh song song giữa cùng hai đỉnh, cần phân biệt bằng edge ID hoặc lưu nhiều lần thêm/xóa tương ứng. Không nên dùng riêng cặp `(u,v)` làm khóa nếu đồ thị cho phép nhiều cạnh song song và mỗi cạnh có vòng đời riêng.

### 7.2. Đưa khoảng vào segment tree

Mỗi khoảng `[l,r)` được phân rã thành `O(log Q)` nút của segment tree. Cạnh được lưu tại các nút đó.

Khi DFS segment tree:

1. Lưu snapshot DSU ở đầu nút.
2. Union tất cả cạnh được gắn tại nút.
3. Nếu là lá, trả lời truy vấn ở thời điểm đó.
4. Nếu là nút trong, đi DFS hai con.
5. Rollback về snapshot khi rời nút.

Nhờ rollback, mỗi nhánh DFS chỉ nhìn thấy các cạnh hoạt động trên khoảng thời gian tương ứng.

### 7.3. Sơ đồ xử lý

```text
Khoảng hoạt động của cạnh [l, r)
              |
              v
Phân rã thành O(log Q) nút segment tree
              |
              v
DFS segment tree
  - snapshot DSU
  - union cạnh của nút
  - xuống hai nhánh hoặc trả lời ở lá
  - rollback snapshot
              |
              v
Trả lời connectivity tại từng thời điểm
```

### 7.4. Pseudocode

```text
ADD_INTERVAL(tree, node, left, right, ql, qr, edge):
    if [left, right) không giao [ql, qr):
        return

    if [left, right) nằm hoàn toàn trong [ql, qr):
        tree[node].append(edge)
        return

    mid = (left + right) // 2
    ADD_INTERVAL(tree, node*2, left, mid, ql, qr, edge)
    ADD_INTERVAL(tree, node*2+1, mid, right, ql, qr, edge)

DFS(node, left, right):
    snap = dsu.snapshot()

    for (u, v) in tree[node]:
        dsu.union(u, v)

    if right - left == 1:
        trả lời truy vấn ở thời điểm left
    else:
        mid = (left + right) // 2
        DFS(node*2, left, mid)
        DFS(node*2+1, mid, right)

    dsu.rollback(snap)
```

### 7.5. Độ phức tạp

Gọi:

- `Q`: số thời điểm/truy vấn trong chuỗi offline.
- `A`: số khoảng hoạt động của cạnh.
- `n`: số đỉnh.

Mỗi khoảng cạnh được lưu ở `O(log Q)` nút segment tree, nên tổng số bản sao cạnh là `O(A log Q)`. Mỗi union/find trong rollback DSU tốn `O(log n)` worst-case nhờ union-by-size không path compression.

Một cận tổng quát:

- Thời gian: `O((A log Q + Q) log n)`.
- Bộ nhớ: `O(A log Q + Q + n)`.

Các cận này giả định mỗi truy vấn connectivity cần một số hằng thao tác `find`; nếu có nhiều loại truy vấn khác, cần cộng chi phí xử lý tương ứng.

### 7.6. Khi nào phương pháp offline phù hợp?

- Toàn bộ chuỗi add/remove/query đã biết trước.
- Cần trả lời connectivity ở nhiều thời điểm lịch sử.
- Không yêu cầu trả lời ngay khi từng thao tác đến trực tuyến.
- Số khoảng cạnh hoạt động và số truy vấn đủ nhỏ để lưu trong segment tree thời gian.

Nếu hệ thống nhận thao tác xóa cạnh bất ngờ và phải trả lời ngay, cách offline này không phù hợp nếu không thể trì hoãn truy vấn.

## 8. Giải pháp 3: cấu trúc dynamic connectivity trực tuyến

Nếu phải hỗ trợ thêm và xóa cạnh trực tuyến, cần cấu trúc lưu nhiều thông tin hơn phân hoạch DSU.

### 8.1. Nếu đồ thị luôn là rừng

Nếu đồ thị luôn là một rừng (không có chu trình), xóa một cạnh sẽ tách đúng một cây thành hai cây. Có thể dùng cấu trúc dynamic forest:

- **Euler Tour Tree:** biểu diễn cây bằng chuỗi Euler trong một cây cân bằng, hỗ trợ link/cut và truy vấn thành phần.
- **Link-Cut Tree:** hỗ trợ link/cut và truy vấn trên đường đi trong rừng động.

Các cấu trúc này giải quyết thao tác trên rừng, nơi mỗi cặp đỉnh trong cùng cây có đúng một đường đi đơn.

### 8.2. Nếu đồ thị tổng quát có chu trình

Trong đồ thị tổng quát, xóa một cạnh cây trong cây khung có thể làm cây khung tách đôi, nhưng một cạnh khác ngoài cây khung có thể nối lại hai phía. Thuật toán phải tìm **cạnh thay thế** (*replacement edge*) nếu tồn tại.

Vì vậy dynamic connectivity tổng quát cần duy trì:

- Một cây khung cho mỗi thành phần.
- Các cạnh không thuộc cây khung.
- Cơ chế tìm cạnh thay thế khi một cạnh cây bị xóa.
- Thông tin phân cấp hoặc đánh dấu để tìm cạnh thay thế hiệu quả.

Các thuật toán fully dynamic connectivity có thể dùng cấu trúc nâng cao như họ thuật toán Holm–de Lichtenberg–Thorup. Đây là chủ đề chuyên sâu hơn DSU cơ bản; không thể thay bằng một lệnh `cut` đơn giản trên mảng `parent`.

### 8.3. Chọn cấu trúc theo loại đồ thị

| Bài toán | Hướng phù hợp |
| --- | --- |
| Chỉ thêm cạnh, hỏi connectivity | DSU chuẩn |
| Thêm cạnh và rollback theo stack | Rollback DSU |
| Add/remove/query đã biết toàn bộ trước | Segment tree thời gian + rollback DSU |
| Đồ thị luôn là rừng, cần link/cut trực tuyến | Euler Tour Tree hoặc Link-Cut Tree |
| Đồ thị tổng quát, add/remove trực tuyến | Fully dynamic connectivity |

## 9. Tách nhóm trong dữ liệu không phải đồ thị

Đôi khi “xóa liên kết” không phải xóa cạnh của đồ thị mà là chia một nhóm dữ liệu thành các nhóm nhỏ hơn.

Ví dụ:

```text
Nhóm thành viên:
{An, Bình, Chi, Dũng, Hà}

Yêu cầu:
Tách thành {An, Bình, Chi}
và {Dũng, Hà}
```

DSU chỉ lưu quan hệ cùng nhóm. Nó không lưu danh sách thành viên theo cấu trúc thuận tiện để chia nhóm tùy ý.

Nếu thao tác tách nhóm là yêu cầu cốt lõi, cân nhắc:

- Lưu từng nhóm bằng set/list hoặc một cấu trúc có thể chia.
- Lưu `group_id` cho từng phần tử và cập nhật ID của nhóm bị tách.
- Dùng balanced tree/map nếu cần tìm, thêm, xóa thành viên có thứ tự.
- Dùng bitset nếu miền phần tử nhỏ và thao tác tập hợp theo bit nhanh.
- Dùng small-to-large để giới hạn tổng số lần di chuyển phần tử trong các lần gộp/tách phù hợp.

Không có một lựa chọn chung cho mọi ngữ nghĩa split. Cần xác định chính xác: tách theo một cạnh, theo một tập thành viên, theo điều kiện thuộc tính, hay theo một phân hoạch do người dùng chỉ định.

## 10. So sánh DSU chuẩn, rollback DSU và dynamic connectivity

| Thuộc tính | DSU chuẩn | Rollback DSU | Dynamic connectivity |
| --- | --- | --- | --- |
| Thêm cạnh/union | Có | Có | Có |
| Hỏi cùng thành phần | Có | Có | Có |
| Xóa union mới nhất theo snapshot | Không có sẵn | Có | Có |
| Xóa cạnh bất kỳ | Không | Không trực tiếp | Có |
| Path compression | Có | Thường không | Tùy cấu trúc |
| Lịch thao tác | Thường trực tuyến | Theo stack/snapshot | Có thể offline hoặc online |
| Độ phức tạp | Rất thấp | Thấp–trung bình | Trung bình đến rất cao |
| Trường hợp phù hợp | Chỉ hợp nhất | Backtracking, offline queries | Add/remove cạnh tổng quát |

### 10.1. Một câu hỏi để chọn đúng mô hình

Trước khi chọn cấu trúc, hãy hỏi:

**“Tôi muốn hoàn tác thao tác hợp nhất gần nhất, hay muốn xóa một quan hệ bất kỳ trong dữ liệu hiện tại?”**

- Nếu hoàn tác một hậu tố thao tác: rollback DSU có thể phù hợp.
- Nếu xóa cạnh bất kỳ trong chuỗi đã biết: offline dynamic connectivity có thể phù hợp.
- Nếu xóa cạnh bất kỳ và cần trả lời ngay: cần dynamic connectivity trực tuyến.
- Nếu chia nhóm theo danh sách thành viên tùy ý: cần mô hình dữ liệu nhóm khác.

## 11. Những lỗi thường gặp

| Sai lầm | Vì sao sai? | Cách tránh |
| --- | --- | --- |
| Nghĩ `union` có phép nghịch đảo tự nhiên | Trạng thái DSU không lưu lịch sử và quan hệ gốc | Lưu history nếu chỉ cần rollback theo stack |
| Xóa `parent[x]` để xóa cạnh đồ thị | Liên kết parent là cấu trúc nội bộ, không nhất thiết là cạnh đồ thị | Lưu đồ thị hoặc dùng dynamic connectivity |
| Cho rằng xóa một cạnh luôn tách thành phần | Có thể còn đường đi thay thế | Kiểm tra tính cầu hoặc dùng thuật toán connectivity động |
| Cho rằng cùng phân hoạch nghĩa là cùng đồ thị | Nhiều đồ thị khác nhau có cùng thành phần | Giữ danh sách cạnh nếu cần xóa cạnh |
| Dùng path compression trong rollback DSU mà không ghi history | `find` cũng sửa parent, rollback không khôi phục đủ | Không path compression hoặc ghi lại mọi thay đổi |
| Gọi rollback đến snapshot không thuộc history hiện tại | Có thể khôi phục sai nhánh trạng thái | Dùng snapshot dạng độ dài history và rollback LIFO |
| Dùng rollback DSU để xóa một union cũ tùy ý | Rollback chỉ bỏ hậu tố thao tác | Dùng offline intervals hoặc cấu trúc dynamic connectivity |
| Quên phân biệt cạnh song song | Một lần xóa có thể xóa nhầm nhiều cạnh | Dùng edge ID hoặc đếm số lần thêm/xóa |
| Dùng Link-Cut Tree như lời giải đầy đủ cho mọi đồ thị | Link-Cut Tree quản lý rừng, không tự tìm cạnh thay thế trong đồ thị tổng quát | Phân biệt dynamic forest với general dynamic connectivity |
| Chọn DSU cho nhóm cần split tùy ý | DSU chỉ hỗ trợ merge đơn điệu | Chọn set/map/bitset hoặc cấu trúc có split |

## 12. Bài tập vận dụng

**Bài 1 — Tính đơn điệu.** Vì sao số nhóm trong DSU chuẩn chỉ có thể giảm hoặc giữ nguyên sau mỗi union?

**Bài 2 — Không thể đảo ngược.** Hai lịch sử union khác nhau có thể tạo cùng một phân hoạch cuối không? Cho ví dụ và giải thích hệ quả.

**Bài 3 — Xóa cạnh.** Trong một tam giác `A-B-C-A`, xóa cạnh `A-B` có làm tăng số thành phần liên thông không? Vì sao?

**Bài 4 — Cầu.** Trong đường đi `A-B-C-D`, xóa cạnh `B-C` tạo ra những thành phần nào?

**Bài 5 — Mất thông tin.** Vì sao các liên kết `parent` trong DSU không thể được coi là cạnh của đồ thị ban đầu?

**Bài 6 — Rollback.** Vì sao rollback DSU thường dùng union-by-size nhưng không dùng path compression?

**Bài 7 — Snapshot.** Sau snapshot `s`, thực hiện hai union thành công. Gọi `rollback(s)` thì điều gì được khôi phục? Các union trước snapshot có bị ảnh hưởng không?

**Bài 8 — Offline connectivity.** Một cạnh hoạt động từ thời điểm `l` đến trước `r`. Vì sao biểu diễn bằng khoảng `[l,r)` thuận tiện cho segment tree thời gian?

**Bài 9 — Chọn giải pháp.** Một chuỗi add/remove edge và query connectivity đã được ghi sẵn trong file trước khi chạy. Hãy đề xuất cấu trúc và mô tả các bước chính.

**Bài 10 — Online connectivity.** Một máy chủ nhận xóa cạnh bất kỳ và phải trả lời connectivity ngay lập tức. Vì sao rollback DSU không đủ? Cần loại giải pháp nào?

**Bài 11 — Tách nhóm.** Ứng dụng quản lý thành viên cần tách một nhóm theo danh sách thành viên người dùng chỉ định. Vì sao DSU không phù hợp? Đề xuất mô hình dữ liệu khác.

**Bài 12 — Phân loại thao tác.** Phân loại các tình huống sau vào DSU chuẩn, rollback DSU, offline dynamic connectivity, dynamic forest hoặc general dynamic connectivity: (a) chỉ thêm cạnh; (b) undo union gần nhất; (c) biết trước mọi lần xóa; (d) rừng link/cut trực tuyến; (e) đồ thị tổng quát có add/remove trực tuyến.

<details>
<summary>Gợi ý đáp án</summary>

1. Union chỉ gộp hai nhóm khác nhau thành một; nếu hai phần tử đã cùng nhóm thì không đổi. Không có thao tác chuẩn nào tạo nhóm mới.
2. Có. `union(A,B); union(B,C)` và `union(A,C); union(C,B)` đều tạo `{A,B,C}`. Trạng thái cuối không cho biết lịch sử nào đã xảy ra.
3. Không. Vẫn còn đường `A-C-B`, nên ba đỉnh vẫn thuộc cùng một thành phần.
4. Hai thành phần `{A,B}` và `{C,D}`.
5. Parent edge được chọn để biểu diễn đại diện và tối ưu chiều cao; nó có thể không tồn tại trong đồ thị đầu vào và có thể thay đổi do path compression.
6. Union-by-size bảo đảm chiều cao `O(log n)` mà không sửa nhiều parent. Path compression làm `find` thay đổi nhiều liên kết, khiến phải ghi và khôi phục mọi thay đổi đó.
7. Hai union sau snapshot bị hoàn tác theo thứ tự ngược; trạng thái tại snapshot được khôi phục. Union trước snapshot vẫn giữ nguyên.
8. Khoảng nửa mở gồm đúng các thời điểm cạnh đang hoạt động, không tính thời điểm xóa. Các khoảng có thể phân rã thành `O(log Q)` nút segment tree mà không chồng lấn sai biên.
9. Dùng segment tree trên trục thời gian và rollback DSU: tạo khoảng hoạt động cho từng edge ID, gắn cạnh vào các nút phủ khoảng, DFS cây thời gian với snapshot/union/rollback và trả lời query ở lá.
10. Rollback chỉ hoàn tác hậu tố thao tác theo stack, không xử lý xóa cạnh cũ tùy ý và giữ các cập nhật sau đó. Cần fully dynamic connectivity trực tuyến, duy trì cây khung và cạnh thay thế.
11. DSU không lưu thành viên theo cách hỗ trợ chia nhóm tùy ý và không có split. Dùng set/list, group ID, balanced map hoặc bitset tùy quy mô và thao tác cần hỗ trợ.
12. (a) DSU chuẩn; (b) rollback DSU; (c) offline dynamic connectivity; (d) dynamic forest như Euler Tour Tree/Link-Cut Tree; (e) general fully dynamic connectivity.

</details>

## 13. Ghi nhớ

**DSU tiêu chuẩn là cấu trúc cho các quan hệ chỉ được hợp nhất.** Nó lưu phân hoạch thành nhóm, không lưu đầy đủ các cạnh của đồ thị hay lịch sử union. Vì vậy không thể xóa một cạnh tùy ý hoặc tách một nhóm chỉ bằng cách sửa mảng `parent`.

Nếu cần quay lại một snapshot theo thứ tự LIFO, dùng rollback DSU với union-by-size và thường không path compression. Nếu toàn bộ chuỗi add/remove/query đã biết trước, segment tree trên thời gian kết hợp rollback DSU có thể trả lời connectivity offline. Nếu cần xóa cạnh trực tuyến trong rừng, xem xét Euler Tour Tree hoặc Link-Cut Tree; nếu đồ thị tổng quát có chu trình, cần fully dynamic connectivity với cơ chế tìm cạnh thay thế. Hãy xác định chính xác ý nghĩa của “tách nhóm” trước khi chọn cấu trúc.
