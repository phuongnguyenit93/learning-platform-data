# DSU hoàn tác và lý do thường không dùng nén đường đi tùy ý

Một hệ thống cần trả lời truy vấn liên thông theo từng thời điểm: hai máy có kết nối với nhau không, một cạnh được thêm vào lúc nào, và khi một cạnh bị gỡ thì những truy vấn sau thay đổi ra sao? DSU thông thường xử lý rất nhanh khi chỉ hợp nhất các nhóm, nhưng không có thao tác tách nhóm. Trong một số bài toán, ta có thể xử lý việc thêm và xóa cạnh bằng cách **xử lý ngoại tuyến theo các khoảng thời gian**, kết hợp DSU có khả năng hoàn tác.

**Rollback DSU** (DSU hoàn tác, còn gọi là DSU with rollback) lưu lại những thay đổi cấu trúc do mỗi phép hợp nhất tạo ra. Ta chụp một mốc bằng độ dài ngăn xếp lịch sử, thực hiện một loạt union, rồi quay lại mốc đó bằng cách khôi phục các thay đổi theo thứ tự ngược. Cách cài đặt phổ biến dùng **union by size nhưng không dùng path compression**. Khi đó cây có chiều cao O(log n), find vẫn nhanh, và mỗi lần hợp nhất thành công chỉ cần ghi một lượng thông tin hằng số.

Bài thuộc chương **Tập hợp rời nhau** của mô-đun **COMPUTER_SCIENCE_DATA_STRUCTURES**. Mô-đun xây dựng nền tảng qua **mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị**, tập trung vào bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này tập trung vào cách lưu lịch sử, tạo snapshot, rollback theo thứ tự LIFO, lý do thường bỏ path compression trong biến thể này, và ứng dụng trong truy vấn liên thông động được biết trước toàn bộ dòng thời gian.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao DSU thông thường không hỗ trợ tách một nhóm sau khi đã union.
2. Mô tả ý tưởng rollback: ghi lại thay đổi và hoàn tác theo thứ tự ngược.
3. Phát biểu bất biến của parent forest, size ở root và component count trong rollback DSU.
4. Tạo snapshot bằng độ dài lịch sử và khôi phục trạng thái tới snapshot đó.
5. Giải thích vì sao rollback DSU thường kết hợp union by size với find không nén đường đi.
6. Cài đặt rollback DSU bằng Python với union, find, connected, snapshot và rollback.
7. Xử lý union không làm thay đổi trạng thái và các snapshot lồng nhau.
8. Phân tích find/union O(log n), snapshot O(1) và rollback O(t) cho t lần hợp nhất cần hoàn tác.
9. Dùng segment tree trên trục thời gian để xử lý ngoại tuyến các cạnh có khoảng hoạt động.
10. Phân biệt rollback DSU với persistent DSU và thuật toán dynamic connectivity trực tuyến.

## 2. Vì sao DSU thông thường khó hoàn tác?

### 2.1. DSU thường chỉ tiến về phía hợp nhất

DSU thông thường bắt đầu với n nhóm đơn. Mỗi thao tác union thành công làm hai nhóm nhập thành một nhóm. Số thành phần giảm đi một và không tăng trở lại.

~~~text
Ban đầu:
{A}  {B}  {C}  {D}

union(A, B):
{A, B}  {C}  {D}

union(B, C):
{A, B, C}  {D}
~~~

Sau hai lần union, DSU biết A, B, C thuộc cùng nhóm. Nhưng nếu ứng dụng yêu cầu xóa quan hệ B—C để tách {A, B} khỏi {C}, DSU không biết phải làm gì.

### 2.2. Parent forest không phải đồ thị gốc

Các liên kết parent chỉ là cách biểu diễn đại diện nhóm. Chúng không tương ứng một-một với những cạnh thực tế đã được thêm vào đồ thị.

Ví dụ đồ thị có các cạnh:

~~~text
A --- B --- C
 \_________/
~~~

Cả ba đỉnh thuộc cùng một thành phần. DSU có thể biểu diễn thành một cây parent với root A, nhưng cây này không lưu đủ ba cạnh gốc. Nếu xóa cạnh B—C, thành phần vẫn liên thông nhờ cạnh A—C; nếu xóa cạnh A—C, thành phần vẫn liên thông nhờ A—B—C. Chỉ nhìn parent forest không thể xác định kết quả của các thao tác xóa đó.

### 2.3. Path compression làm việc khôi phục phức tạp hơn

Trong DSU thông thường, find có thể đổi parent của nhiều nút để nén đường đi:

~~~text
Trước find:
A
|
B
|
C
|
D

Sau find(D):
    A
  / | \
 B  C  D
~~~

Những thay đổi này chỉ nhằm tăng tốc lần tìm tiếp theo, không làm thay đổi phân hoạch. Nhưng nếu muốn rollback, mỗi lần ghi đè parent đều phải được lưu để có thể khôi phục chính xác.

Một chuỗi find có thể tạo thêm nhiều thay đổi trong lịch sử dù không hề có union. Nếu sau đó quay lui qua một nhánh, các cập nhật nén đường đi cũng phải được đảo ngược đúng thứ tự.

**Path compression không bất khả thi trong mọi cấu trúc có rollback.** Ta có thể ghi log từng thay đổi của nó. Tuy nhiên, cách đó làm lịch sử lớn hơn, khiến find cũng trở thành thao tác ghi, và việc phân tích lợi ích khấu hao qua nhiều lần rollback phức tạp hơn. Rollback DSU phổ biến thường bỏ path compression để mỗi union thành công chỉ cần ghi một bản ghi nhỏ, còn find hoàn toàn không sửa trạng thái.

## 3. Ý tưởng rollback: lưu lịch sử thay đổi

### 3.1. Mỗi union thành công thay đổi những gì?

Dùng union by size. Khi hợp nhất hai root:

- Chọn root của cây lớn hơn làm root mới.
- Đổi parent của root cây nhỏ để trỏ tới root cây lớn.
- Cộng size của root lớn.
- Giảm component count đi một.

Giả sử root A có size 3, root B có size 2:

~~~text
Trước:
parent[A] = A, size[A] = 3
parent[B] = B, size[B] = 2
components = 4

Sau union(A, B):
parent[B] = A
size[A] = 5
components = 3
~~~

Để hoàn tác, chỉ cần biết root B đã bị gắn xuống dưới root A và size cũ của A. Khi undo, ta cho B tự trở thành root, khôi phục size[A], rồi tăng component count.

Ta không cần ghi lại mọi nút trong hai cây vì union chỉ đổi parent của một root; các liên kết khác không thay đổi.

### 3.2. Ngăn xếp lịch sử

Mỗi lần union thành công, đẩy một bản ghi vào stack:

~~~text
history:
[
  (child_root=B, parent_root=A, old_parent_size=3),
  ...
]
~~~

Khi rollback, lấy bản ghi cuối cùng ra trước:

1. Cho child_root tự trở thành root lại.
2. Khôi phục size của parent_root.
3. Tăng component count.
4. Tiếp tục cho tới khi lịch sử có độ dài bằng snapshot được yêu cầu.

Thứ tự ngược là bắt buộc. Nếu union thứ hai phụ thuộc vào kết quả union thứ nhất, ta phải undo union thứ hai trước rồi mới undo union thứ nhất.

### 3.3. Vì sao chỉ cần log union thành công?

Nếu find(a) == find(b), union không đổi parent, size hay component count. Trong cài đặt dùng snapshot là độ dài lịch sử, ta không cần ghi một bản ghi cho thao tác này.

Điều đó có nghĩa snapshot đại diện cho **trạng thái cấu trúc**, không phải số lần API union đã được gọi. Nếu một ứng dụng cần undo đúng từng lời gọi, kể cả union không thành công, nó có thể ghi thêm một marker cho thao tác no-op. Bài này dùng mô hình checkpoint theo trạng thái nên bỏ qua no-op.

## 4. Snapshot và quy tắc LIFO

### 4.1. Snapshot là gì?

Snapshot lưu độ dài hiện tại của stack lịch sử:

\[
snapshot()=|history|.
\]

Ví dụ:

~~~text
history có 3 bản ghi

snapshot() trả về 3
~~~

Ta có thể thực hiện thêm union, làm lịch sử dài lên 5. Gọi rollback(3) sẽ undo các bản ghi thứ 5 và thứ 4, trả DSU về trạng thái tại snapshot.

Snapshot không cần sao chép toàn bộ mảng parent và size; nó chỉ là một số nguyên.

### 4.2. Ví dụ hai mốc

~~~text
Trạng thái S0:
{0} {1} {2} {3} {4}
history length = 0
s0 = snapshot() = 0

union(0, 1)
Trạng thái S1:
{0,1} {2} {3} {4}
history length = 1
s1 = snapshot() = 1

union(1, 2)
Trạng thái S2:
{0,1,2} {3} {4}
history length = 2

rollback(s1)
Trở lại S1:
{0,1} {2} {3} {4}
history length = 1

rollback(s0)
Trở lại S0:
{0} {1} {2} {3} {4}
history length = 0
~~~

### 4.3. Snapshot lồng nhau

Có thể tạo snapshot trong một nhánh công việc:

~~~text
base = snapshot()
union(A, B)

branch = snapshot()
union(B, C)
union(D, E)

rollback(branch)
~~~

Sau rollback(branch), union(A, B) vẫn còn; hai union xảy ra sau branch bị hoàn tác. Sau đó gọi rollback(base) sẽ hoàn tác cả union(A, B).

Đây là cách dùng theo ngăn xếp: checkpoint trong phải được khôi phục trước checkpoint ngoài nếu muốn quay ngược qua cả hai.

### 4.4. Mốc đã bị vượt qua không còn là phiên bản độc lập

Một snapshot chỉ là độ dài lịch sử tại một thời điểm. Nếu đã rollback qua mốc đó, rồi thực hiện nhánh union mới, cùng một con số có thể lại được dùng cho một trạng thái khác.

Vì vậy, đừng xem số snapshot như một ID phiên bản bất biến có thể dùng mãi mãi. Nó chỉ có ý nghĩa khi tiền tố lịch sử tương ứng vẫn còn. Rollback DSU hỗ trợ các checkpoint lồng nhau theo LIFO; nó không giữ mọi phiên bản cũ để truy cập tùy ý.

## 5. Vì sao thường dùng union by size nhưng bỏ path compression?

### 5.1. Union by size vẫn kiểm soát chiều cao

Khi root của cây nhỏ được nối dưới root cây lớn, kích thước thành phần chứa mỗi nút trên cây nhỏ ít nhất tăng gấp đôi. Vì vậy một nút chỉ có thể tăng độ sâu tối đa O(log n) lần.

Kết quả:

\[
height(DSU)=O(\log n).
\]

Không dùng path compression nhưng find vẫn chỉ đi qua tối đa O(log n) parent pointer.

### 5.2. Find không nén đường đi là thao tác chỉ đọc

Trong rollback DSU, find được cài đặt:

~~~python
def find(self, x):
    while self.parent[x] != x:
        x = self.parent[x]
    return x
~~~

Hàm không gán lại parent. Do đó:

- Find không thêm bản ghi vào history.
- Find không cần rollback.
- Snapshot không bị thay đổi khi chỉ truy vấn.
- Một bản ghi history tương ứng với một union thành công.

### 5.3. So sánh hai cách

| Đặc điểm | DSU thường tối ưu đầy đủ | Rollback DSU phổ biến |
| --- | --- | --- |
| Union policy | Size hoặc rank | Size hoặc rank |
| Path compression | Có | Thường không |
| Find | O(α(n)) khấu hao | O(log n) worst-case |
| Union | O(α(n)) khấu hao | O(log n) worst-case |
| Find có sửa parent | Có thể có | Không |
| Lịch sử cần ghi | Không cần nếu không rollback | Mỗi union thành công ghi O(1) |
| Rollback | Không có sẵn | Có theo snapshot LIFO |

Rollback DSU chấp nhận find chậm hơn một chút để đổi lấy lịch sử dễ quản lý và thao tác undo dự đoán được.

### 5.4. Có thể dùng path compression và ghi log không?

Về nguyên tắc, có thể. Mỗi lần find đổi parent của một nút, ta ghi lại giá trị cũ; rollback sẽ khôi phục từng thay đổi theo thứ tự ngược.

Nhưng cách này có các hệ quả:

- Một find có thể tạo nhiều bản ghi history.
- Bộ nhớ lịch sử phụ thuộc cả số lần find và độ dài đường đi.
- Khi rollback rồi đi lại nhánh khác, những thay đổi nén trước đó có thể phải thực hiện lại.
- Cận khấu hao quen thuộc của DSU có path compression không tự động áp dụng nguyên vẹn cho lịch sử có nhiều lần undo.

Trong các bài toán dùng segment tree theo thời gian, union by size không nén đường đi thường là lựa chọn đủ nhanh và đơn giản hơn. Chỉ nên thêm compression có rollback khi có phân tích riêng chứng minh lợi ích và chi phí phù hợp.

## 6. Cài đặt Rollback DSU bằng Python

Ví dụ sau dùng:

- Phần tử là số nguyên từ 0 đến n−1.
- Union by size.
- Find không path compression.
- History chỉ ghi union thành công.
- Snapshot là độ dài history.

### 6.1. Lớp RollbackDSU

~~~python
class RollbackDSU:
    def __init__(self, n):
        if n < 0:
            raise ValueError("n phải không âm")

        self.parent = list(range(n))
        self.size = [1] * n
        self.component_count = n

        # Mỗi bản ghi: (child_root, parent_root, old_parent_size).
        self.history = []

    def _check(self, x):
        if not isinstance(x, int) or not 0 <= x < len(self.parent):
            raise IndexError(f"phần tử ngoài miền: {x}")

    def find(self, x):
        self._check(x)

        # Cố ý không nén đường đi: find không thay đổi trạng thái.
        while self.parent[x] != x:
            x = self.parent[x]

        return x

    def union(self, a, b):
        root_a = self.find(a)
        root_b = self.find(b)

        if root_a == root_b:
            # Không có thay đổi nên không cần ghi history.
            return False

        # Root của cây lớn hơn sẽ làm cha.
        if self.size[root_a] < self.size[root_b]:
            root_a, root_b = root_b, root_a

        self.history.append(
            (root_b, root_a, self.size[root_a])
        )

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

    def snapshot(self):
        return len(self.history)

    def rollback(self, snapshot):
        if not isinstance(snapshot, int):
            raise TypeError("snapshot phải là số nguyên")

        if snapshot < 0 or snapshot > len(self.history):
            raise ValueError("snapshot không thuộc lịch sử hiện tại")

        while len(self.history) > snapshot:
            child_root, parent_root, old_parent_size = self.history.pop()

            # Khôi phục child thành root của cây riêng.
            self.parent[child_root] = child_root

            # Khôi phục size của root nhận cây.
            self.size[parent_root] = old_parent_size

            # Một lần union thành công đã được hoàn tác.
            self.component_count += 1

    def validate(self):
        """Kiểm tra parent forest, size ở root và component count."""
        n = len(self.parent)
        roots = 0
        root_sizes = {}

        for x in range(n):
            seen = set()
            current = x

            while self.parent[current] != current:
                if current in seen:
                    return False
                seen.add(current)
                current = self.parent[current]

            root_sizes[current] = root_sizes.get(current, 0) + 1

        for root, actual_size in root_sizes.items():
            roots += 1
            if self.size[root] != actual_size:
                return False

        return roots == self.component_count
~~~

Hàm validate có thể tốn O(n log n) trong cận cây union-by-size nếu tìm root riêng cho từng phần tử; nó phục vụ kiểm thử/debug, không phải thao tác thường gọi trong production. Có thể tối ưu validator bằng cách gom số lượng nút theo root trong một lượt nếu cần.

### 6.2. Ví dụ snapshot và rollback

~~~python
dsu = RollbackDSU(5)

s0 = dsu.snapshot()
assert s0 == 0
assert dsu.count() == 5

assert dsu.union(0, 1) is True
s1 = dsu.snapshot()

assert dsu.union(1, 2) is True
assert dsu.union(3, 4) is True

assert dsu.connected(0, 2) is True
assert dsu.connected(3, 4) is True
assert dsu.count() == 2
assert dsu.validate()

# Hoàn tác về sau union(0, 1).
dsu.rollback(s1)

assert dsu.connected(0, 1) is True
assert dsu.connected(0, 2) is False
assert dsu.connected(3, 4) is False
assert dsu.count() == 4
assert dsu.validate()

# Hoàn tác toàn bộ về trạng thái ban đầu.
dsu.rollback(s0)

assert dsu.count() == 5
assert all(dsu.component_size(x) == 1 for x in range(5))
assert dsu.validate()
~~~

### 6.3. Union không thành công không tạo lịch sử

~~~python
dsu = RollbackDSU(3)

dsu.union(0, 1)
checkpoint = dsu.snapshot()

# 0 và 1 đã cùng nhóm.
assert dsu.union(0, 1) is False
assert dsu.snapshot() == checkpoint

# Rollback checkpoint không làm thay đổi nhóm {0,1}.
dsu.rollback(checkpoint)
assert dsu.connected(0, 1) is True
~~~

Điều này nhất quán vì checkpoint đo số thay đổi cấu trúc thành công, không đo số lần union được gọi.

### 6.4. Snapshot lồng nhau

~~~python
dsu = RollbackDSU(4)

base = dsu.snapshot()
dsu.union(0, 1)

outer = dsu.snapshot()
dsu.union(1, 2)

inner = dsu.snapshot()
dsu.union(2, 3)

assert dsu.count() == 1

dsu.rollback(inner)
assert dsu.connected(0, 2) is True
assert dsu.connected(0, 3) is False
assert dsu.count() == 2

dsu.rollback(outer)
assert dsu.connected(0, 1) is True
assert dsu.connected(0, 2) is False
assert dsu.count() == 3

dsu.rollback(base)
assert dsu.count() == 4
assert dsu.validate()
~~~

## 7. Chứng minh rollback khôi phục đúng trạng thái

### 7.1. Bất biến trước union

Trước một union thành công, giả sử:

- root A và root B là hai root khác nhau.
- size[A] và size[B] là kích thước chính xác của hai thành phần.
- component_count là số root trong rừng.

Ta chọn root lớn hơn làm cha, ghi lại root con, root cha và size cũ của cha.

### 7.2. Bất biến sau union

Sau khi gắn B dưới A:

- B không còn là root.
- A đại diện cho hợp của hai thành phần.
- size[A] bằng size cũ của A cộng size[B].
- Số root giảm đúng một.
- Các phần tử trong mỗi thành phần không thay đổi membership.

Một union thành công do đó tạo ra đúng một bản ghi có đủ thông tin để đảo ngược thay đổi.

### 7.3. Đảo ngược bản ghi

Khi rollback:

- Đặt parent[B] = B để B trở lại root.
- Khôi phục size[A] về giá trị trước union.
- Tăng component_count thêm một.

Size[B] không cần ghi vào lịch sử vì thao tác union không sửa size của root bị gắn xuống. Nếu có những union sau đó tác động tới A hoặc B, chúng được undo trước do thứ tự LIFO; vì thế khi xử lý bản ghi của union cũ, các giá trị phụ thuộc đã trở về đúng trạng thái.

### 7.4. Chứng minh theo quy nạp trên số bản ghi bị undo

- Nếu không có bản ghi nào cần undo, trạng thái hiện tại chính là trạng thái tại snapshot.
- Giả sử undo được t−1 bản ghi cuối. Bản ghi thứ t cần đảo ngược là union thành công gần nhất còn lại.
- Các union xảy ra sau nó đã được hoàn tác, nên hai root và size cũ trong bản ghi lại có đúng ý nghĩa.
- Ba cập nhật parent, size và component_count khôi phục trạng thái ngay trước union đó.

Do đó, sau khi undo t bản ghi, DSU trở về chính xác trạng thái tại thời điểm lịch sử có độ dài snapshot.

## 8. Độ phức tạp của rollback DSU

Gọi n là số phần tử, u là số union thành công hiện đang có trong lịch sử, và t là số union cần hoàn tác.

| Thao tác | Độ phức tạp | Giải thích |
| --- | --- | --- |
| Khởi tạo | O(n) | Tạo parent và size |
| Find | O(log n) worst-case | Union by size giới hạn chiều cao |
| Union | O(log n) worst-case | Hai find và một bản ghi O(1) |
| Connected | O(log n) worst-case | Hai lần find |
| Snapshot | O(1) | Trả độ dài history |
| Rollback | O(t) | Mỗi bản ghi được pop và khôi phục O(1) |
| Bộ nhớ DSU | O(n + u) | Mảng và lịch sử union chưa hoàn tác |

### 8.1. Vì sao find là O(log n) dù không nén đường đi?

Union by size bảo đảm mỗi khi một nút trở thành con của root khác, kích thước thành phần chứa nút ít nhất tăng gấp đôi. Một nút không thể nằm trong thành phần lớn hơn n phần tử, nên độ sâu của nó tối đa O(log n).

Find đi theo một đường từ nút tới root; đường dài tối đa O(log n).

### 8.2. Rollback O(t), không phải O(log n)

Mỗi union thành công chỉ ghi một bản ghi. Undo một bản ghi chỉ cần một số phép gán và phép cộng/trừ, tức O(1). Nếu có t union cần undo, tổng chi phí là O(t).

Không thể kỳ vọng rollback về một checkpoint cũ mà không xử lý các thay đổi nằm sau checkpoint; phải pop các bản ghi đó theo thứ tự ngược.

### 8.3. Bộ nhớ lịch sử phụ thuộc nhánh hiện tại

History chỉ giữ các union chưa bị hoàn tác. Khi rollback, các bản ghi đã pop được giải phóng khỏi stack. Nếu một nhánh thực hiện nhiều union rồi rollback, nhánh tiếp theo có thể tái sử dụng dung lượng lịch sử.

Trong DFS trên segment tree thời gian, history thường chứa các union đang có hiệu lực trên đường từ gốc segment tree tới nút hiện tại, không phải tất cả union từng được thử trong toàn bộ quá trình.

## 9. Ứng dụng: truy vấn liên thông có thêm và xóa cạnh

### 9.1. Bài toán dynamic connectivity

Cho đồ thị vô hướng có n đỉnh. Theo thời gian, hệ thống nhận các sự kiện:

- Thêm cạnh (u, v).
- Xóa một cạnh đã thêm.
- Hỏi u và v có còn liên thông không.

DSU thông thường xử lý tốt thao tác thêm cạnh, nhưng không xử lý trực tiếp thao tác xóa cạnh. Rollback DSU giúp giải quyết phiên bản **ngoại tuyến** của bài toán: ta biết trước toàn bộ chuỗi sự kiện/truy vấn, nên có thể xác định khoảng thời gian mỗi cạnh tồn tại.

### 9.2. Khoảng hoạt động của một cạnh

Giả sử cạnh e được thêm tại thời điểm l và bị xóa tại thời điểm r. Ta nói cạnh hoạt động trên khoảng nửa mở:

\[
[l,r).
\]

Nó có mặt ở các trạng thái thời gian l, l+1, ..., r−1 và không có mặt từ r trở đi.

Nếu cạnh không bị xóa trong dòng thời gian, khoảng hoạt động kết thúc ở Q, với Q là số mốc truy vấn.

Dùng khoảng nửa mở giúp xử lý biên rõ ràng: một cạnh được xóa ở thời điểm r không còn được dùng cho truy vấn tại r nếu trạng thái truy vấn được định nghĩa sau khi xử lý sự kiện xóa ở thời điểm đó.

### 9.3. Ví dụ dòng thời gian

Giả sử các trạng thái sau mỗi sự kiện:

~~~text
t=0: add(A, B)
t=1: query(A, B)       -> connected
t=2: add(B, C)
t=3: query(A, C)       -> connected
t=4: remove(A, B)
t=5: query(A, C)       -> disconnected
~~~

Theo các mốc truy vấn sau khi xử lý cập nhật:

- Cạnh A—B hoạt động ở các thời điểm 1, 2, 3, tức [1, 4).
- Cạnh B—C hoạt động ở các thời điểm 3, 4, 5, tức [3, 6).

Tại t=1 chỉ A—B tồn tại; tại t=3 cả hai cạnh tồn tại; tại t=5 chỉ B—C còn tồn tại.

### 9.4. Vì sao không thể chỉ gọi union rồi rollback khi xóa?

Nếu xử lý trực tuyến, thao tác remove có thể xảy ra trước nhiều thao tác union khác. Một union về sau có thể phụ thuộc vào thành phần được tạo bởi nhiều cạnh. Không có một phép undo đơn giản cho đúng cạnh bị xóa nếu những union sau đã chồng lên trạng thái đó.

Ý tưởng ngoại tuyến là tổ chức các cạnh theo khoảng thời gian hoạt động, rồi duyệt những khoảng thời gian theo thứ tự phân cấp. Snapshot/rollback bảo đảm mỗi nhánh chỉ thấy những cạnh đang hoạt động trên nhánh đó.

## 10. Segment tree trên trục thời gian

### 10.1. Phân rã một khoảng thành các nút

Xây một segment tree trên các mốc thời gian 0 đến Q−1. Mỗi nút đại diện một đoạn thời gian liên tiếp.

Một khoảng hoạt động [l, r) có thể được phân rã thành O(1 + log Q) đoạn segment tree không giao nhau. Lưu cạnh vào các nút đại diện những đoạn đó.

Khi DFS từ gốc xuống một lá thời gian t:

- Các cạnh lưu ở nút gốc đang hoạt động trên toàn bộ dòng thời gian.
- Các cạnh lưu ở nút con đang hoạt động trên đoạn con tương ứng.
- Tập cạnh trên đường từ gốc tới lá t chính là tập cạnh hoạt động tại thời điểm t.

### 10.2. DFS kết hợp snapshot và rollback

Tại mỗi nút segment tree:

1. Lấy snapshot DSU.
2. Union tất cả cạnh lưu ở nút hiện tại.
3. Nếu là lá thời gian, trả lời các truy vấn tại thời điểm đó.
4. Nếu không, DFS hai con.
5. Rollback về snapshot trước khi rời nút.

~~~text
DFS(node, interval):
    checkpoint = dsu.snapshot()

    for each edge in node.edges:
        dsu.union(edge.u, edge.v)

    if node là lá thời gian:
        trả lời truy vấn tại thời điểm này
    else:
        DFS(node.left)
        DFS(node.right)

    dsu.rollback(checkpoint)
~~~

Khi DFS đi từ nhánh trái sang nhánh phải, các cạnh chỉ hoạt động ở nhánh trái đã được rollback. Nhánh phải bắt đầu từ trạng thái cha chung, nên không bị nhiễm các cạnh của nhánh trái.

### 10.3. Minh họa cây thời gian

~~~text
                  [0, 8)
                 /      \
             [0, 4)    [4, 8)
             /   \      /   \
          [0,2) [2,4) [4,6) [6,8)

Mỗi cạnh được đặt ở các đoạn phủ chính xác khoảng hoạt động.
DFS áp dụng cạnh khi vào nút, rồi rollback khi rời nút.
~~~

Một cạnh có thể được lưu ở một số nút segment tree, nhưng trên bất kỳ đường từ gốc tới một lá, nó chỉ được áp dụng đúng một lần nếu phân rã khoảng là chuẩn.

## 11. Giả mã giải dynamic connectivity offline

~~~text
BUILD_SEGMENT_TREE(Q)

for each edge (u, v) active on [l, r):
    ADD_INTERVAL_TO_SEGMENT_TREE([l, r), (u, v))

DFS(node, left, right):
    checkpoint = dsu.snapshot()

    for (u, v) in node.edges:
        dsu.union(u, v)

    if right - left == 1:
        for query (a, b) at time left:
            answer[query.id] = dsu.connected(a, b)
    else:
        mid = (left + right) // 2
        DFS(node.left, left, mid)
        DFS(node.right, mid, right)

    dsu.rollback(checkpoint)
~~~

Đây là thuật toán ngoại tuyến: các khoảng hoạt động và truy vấn phải được biết trước để xây segment tree. Khi trả lời truy vấn ở lá, DSU đang chứa chính xác các cạnh có hiệu lực tại thời điểm đó.

### 11.1. Ví dụ đầu vào theo khoảng

Giả sử có 6 mốc truy vấn và ba đỉnh 0, 1, 2:

~~~text
Cạnh 0--1 hoạt động [1, 4)
Cạnh 1--2 hoạt động [3, 6)

Truy vấn:
time 1: connected(0, 1) -> True
time 3: connected(0, 2) -> True
time 5: connected(0, 2) -> False
~~~

Tại thời điểm 5, cạnh 0—1 đã hết hiệu lực; chỉ còn 1—2. DSU trong lá thời gian 5 sẽ chỉ chứa cạnh 1—2, nên trả False.

## 12. Ví dụ code segment tree theo thời gian

Đoạn code dưới đây nhận:

- n: số đỉnh.
- q: số mốc truy vấn.
- edge_intervals: danh sách (left, right, u, v) với khoảng hoạt động nửa mở.
- queries: danh sách (time, u, v, query_id).

Hàm giả định lớp RollbackDSU ở mục 6 đã được định nghĩa.

~~~python
def offline_connectivity(n, q, edge_intervals, queries):
    if q < 0:
        raise ValueError("q phải không âm")

    edge_intervals = list(edge_intervals)
    queries = list(queries)

    for left, right, u, v in edge_intervals:
        if not 0 <= left <= right <= q:
            raise ValueError("khoảng hoạt động không hợp lệ")

    if q == 0:
        if queries:
            raise ValueError("không có mốc thời gian để truy vấn")
        return {}

    tree = [[] for _ in range(4 * q)]
    queries_at = [[] for _ in range(q)]

    def add_interval(node, left, right, ql, qr, edge):
        if qr <= left or right <= ql:
            return

        if ql <= left and right <= qr:
            tree[node].append(edge)
            return

        mid = (left + right) // 2

        if ql < mid:
            add_interval(node * 2, left, mid, ql, qr, edge)

        if mid < qr:
            add_interval(node * 2 + 1, mid, right, ql, qr, edge)

    for left, right, u, v in edge_intervals:
        if left < right:
            add_interval(1, 0, q, left, right, (u, v))

    for time, u, v, query_id in queries:
        if not 0 <= time < q:
            raise ValueError("thời điểm truy vấn ngoài miền")
        queries_at[time].append((u, v, query_id))

    dsu = RollbackDSU(n)
    answers = {}

    def dfs(node, left, right):
        checkpoint = dsu.snapshot()

        for u, v in tree[node]:
            dsu.union(u, v)

        if right - left == 1:
            for u, v, query_id in queries_at[left]:
                answers[query_id] = dsu.connected(u, v)
        else:
            mid = (left + right) // 2
            dfs(node * 2, left, mid)
            dfs(node * 2 + 1, mid, right)

        dsu.rollback(checkpoint)

    dfs(1, 0, q)
    return answers
~~~

Ví dụ:

~~~python
intervals = [
    (1, 4, 0, 1),  # Cạnh 0--1 hoạt động ở thời điểm 1, 2, 3.
    (3, 6, 1, 2),  # Cạnh 1--2 hoạt động ở thời điểm 3, 4, 5.
]

queries = [
    (1, 0, 1, "q1"),
    (3, 0, 2, "q2"),
    (5, 0, 2, "q3"),
]

answers = offline_connectivity(3, 6, intervals, queries)

assert answers == {
    "q1": True,
    "q2": True,
    "q3": False,
}
~~~

Đây là minh họa thuật toán. Một ứng dụng thực tế còn phải chuyển chuỗi sự kiện add/remove thành các khoảng hoạt động chính xác, xử lý nhiều lần thêm cùng một cạnh, ID cạnh song song và quy tắc thời điểm truy vấn nhìn thấy cập nhật.

## 13. Phân tích độ phức tạp của dynamic connectivity offline

Gọi:

- n: số đỉnh.
- Q: số mốc thời gian.
- M: số khoảng hoạt động của cạnh.
- R: số truy vấn liên thông.
- O(1 + log Q): số nút segment tree dùng để biểu diễn một khoảng hoạt động.

### 13.1. Số lần thêm cạnh vào segment tree

Mỗi khoảng [l, r) được phân rã thành O(log Q) đoạn segment tree. Tổng số bản ghi cạnh lưu trong các nút là:

\[
O(M(1+\log Q)).
\]

### 13.2. Chi phí DSU

Mỗi bản ghi cạnh trong segment tree được áp dụng một lần trong DFS. Rollback DSU dùng union by size không nén đường đi:

- Một union: O(log n) worst-case.
- Một connected query: O(log n) worst-case.
- Undo một union thành công: O(1).

Vì vậy phần xử lý cạnh tốn:

\[
O(M(1+\log Q)\log n).
\]

Các truy vấn tốn:

\[
O(R\log n).
\]

### 13.3. Tổng thời gian và bộ nhớ

Tổng thời gian:

\[
O((M(1+\log Q)+R)\log n+Q).
\]

Bộ nhớ segment tree lưu cạnh là O(M(1 + log Q) + Q); DSU dùng O(n) cho parent/size và tối đa O(n) union thành công trên một trạng thái hiện hành vì một rừng n đỉnh có tối đa n−1 cạnh hợp nhất. Tổng bộ nhớ có bậc:

\[
O(M(1+\log Q)+Q+n).
\]

Các cận trên bỏ qua chi phí đọc/ghi đầu vào và lưu kết quả R truy vấn; nếu giữ toàn bộ câu trả lời trong dictionary, phần output cần thêm O(R).

## 14. Rollback DSU khác persistent DSU thế nào?

Hai khái niệm đều liên quan đến nhiều trạng thái, nhưng semantics khác nhau.

| Tiêu chí | Rollback DSU | Persistent DSU |
| --- | --- | --- |
| Trạng thái | Một trạng thái mutable hiện tại | Nhiều phiên bản được giữ lại |
| Cách quay lại | Undo các thay đổi theo LIFO | Truy cập trực tiếp phiên bản cũ |
| Phân nhánh | Thực hiện nhánh, rollback rồi thử nhánh khác | Có thể giữ nhiều nhánh đồng thời |
| Lịch sử | Stack thay đổi | Cấu trúc phiên bản/persistent nodes |
| Bộ nhớ | Chủ yếu thay đổi chưa rollback | Có thể tăng theo số phiên bản và cập nhật |
| Ứng dụng điển hình | DFS backtracking, segment tree theo thời gian | Truy vấn nhiều phiên bản lịch sử |

Rollback DSU không giữ đồng thời mọi trạng thái. Khi rollback, các thay đổi của nhánh vừa đi qua bị loại khỏi trạng thái hiện tại. Persistent DSU cần biểu diễn sao cho cập nhật tạo phiên bản mới mà phiên bản cũ vẫn truy cập được; đây là một thiết kế khác.

## 15. Những giới hạn của rollback DSU

### 15.1. Rollback không phải xóa cạnh trực tuyến tùy ý

Rollback chỉ quay về một checkpoint theo thứ tự LIFO. Nó không nhận một cạnh bất kỳ rồi xóa riêng ảnh hưởng của cạnh đó khỏi trạng thái hiện tại.

Để xử lý add/remove đã biết trước, ta chuyển mỗi cạnh thành khoảng hoạt động và dùng segment tree theo thời gian. Nếu cần trả lời cập nhật tùy ý ngay khi chúng đến mà không biết tương lai, cần cấu trúc dynamic connectivity trực tuyến chuyên biệt.

### 15.2. Không có path compression trong biến thể phổ biến

Find O(log n) thay vì O(α(n)) khấu hao. Với phần lớn bài toán dùng segment tree theo thời gian, cận logarithmic này đủ tốt và đổi lại history gọn.

### 15.3. Thứ tự rollback bắt buộc là LIFO

Không thể undo union cũ trước union mới hơn nếu các thao tác sau phụ thuộc vào nó. Muốn rollback một nhánh, phải khôi phục snapshot tương ứng và loại bỏ toàn bộ thay đổi nằm sau mốc đó.

### 15.4. Chỉ quản lý quan hệ tương đương

Rollback DSU vẫn chỉ trả lời hai phần tử có cùng thành phần hay không. Nó không lưu đường đi cụ thể, khoảng cách, danh sách cạnh hay reachability có hướng.

### 15.5. Metadata bổ sung cũng phải được ghi log

Nếu mỗi thành phần có thêm tổng trọng số, min/max, parity hoặc một thuộc tính khác, union có thể sửa các trường metadata ở root. Mọi trường bị thay đổi phải có giá trị cũ trong history để rollback khôi phục đầy đủ.

Một quy tắc an toàn là: **mọi mutation có ảnh hưởng đến trạng thái quan sát được đều phải được ghi lại**. Nếu quên một trường, parent có thể đúng nhưng metadata sau rollback vẫn sai.

## 16. Những lỗi thường gặp khi cài đặt

**Lỗi 1 — Dùng path compression mà không ghi log.** Find làm thay đổi parent; rollback sẽ không khôi phục được trạng thái trước đó.

**Lỗi 2 — Nghĩ rollback DSU không cần union by size.** Nếu không nén đường đi, union by size giữ chiều cao O(log n); nếu bỏ cả hai tối ưu, find có thể O(n).

**Lỗi 3 — Ghi log cả trạng thái toàn bộ mảng cho mỗi union.** Không cần thiết; union by size chỉ thay đổi một parent và size của một root cùng component count.

**Lỗi 4 — Không lưu size cũ của root cha.** Khi undo, không thể khôi phục chính xác kích thước thành phần.

**Lỗi 5 — Undo theo thứ tự xuôi.** Phải pop history từ cuối về snapshot vì union sau có thể phụ thuộc union trước.

**Lỗi 6 — Quên tăng component count khi rollback.** Mỗi union thành công làm giảm một thành phần; undo phải tăng lại một.

**Lỗi 7 — Ghi history khi union hai phần tử đã cùng nhóm nhưng không xử lý nhất quán.** Có thể ghi marker no-op nếu muốn đếm từng lời gọi; nếu snapshot là history length của union thành công, bỏ qua no-op cũng đúng. Không trộn lẫn hai semantics.

**Lỗi 8 — Dùng snapshot như ID phiên bản vĩnh viễn.** Snapshot chỉ là độ dài tiền tố history hiện tại; sau khi rollback và rẽ nhánh, giá trị số cũ có thể đại diện một trạng thái khác.

**Lỗi 9 — Xóa cạnh trực tiếp bằng rollback gần nhất.** Union gần nhất có thể không tương ứng cạnh cần xóa; phải dùng khoảng thời gian hoặc thuật toán dynamic connectivity thích hợp.

**Lỗi 10 — Sai quy ước biên khoảng hoạt động.** Phải xác định cạnh có hiệu lực tại thời điểm query nào; dùng khoảng nửa mở [l,r) giúp tránh tính cả thời điểm đã xóa.

**Lỗi 11 — Không rollback sau khi duyệt một nhánh segment tree.** Cạnh của nhánh trái có thể rò sang nhánh phải và làm truy vấn sai.

**Lỗi 12 — Ghi metadata mà quên lưu giá trị cũ.** Tất cả trường bị union thay đổi phải được phục hồi khi undo.

**Lỗi 13 — Nghĩ rollback DSU giải quyết dynamic connectivity online.** Phương pháp segment tree theo thời gian cần biết trước các khoảng hoạt động; bài toán online cần cấu trúc khác.

**Lỗi 14 — Nhầm rollback với persistence.** Rollback bỏ trạng thái nhánh cũ khỏi trạng thái hiện tại; persistence giữ nhiều phiên bản để truy cập độc lập.

## 17. Bài tập vận dụng có đáp án

Dùng DSU có 5 phần tử, ban đầu mỗi phần tử là một nhóm đơn. Lịch sử chỉ ghi union thành công.

### Bài 1 — Snapshot ban đầu

Ngay sau khởi tạo, snapshot() trả về bao nhiêu?

**Đáp án:** 0 vì history chưa có bản ghi.

### Bài 2 — Union thành công

Gọi union(0,1), sau đó snapshot. Lịch sử có bao nhiêu bản ghi?

**Đáp án:** 1. Một union thành công tạo một bản ghi hoàn tác.

### Bài 3 — Union no-op

Sau union(0,1), gọi union(1,0). History có tăng không?

**Đáp án:** Không. Hai phần tử đã cùng root nên không có trạng thái thay đổi.

### Bài 4 — Rollback một bước

Thực hiện union(0,1), lấy snapshot s1; tiếp tục union(1,2), rồi rollback(s1). Các cặp nào còn liên thông?

**Đáp án:** 0 và 1 vẫn liên thông; 2 trở lại nhóm riêng.

### Bài 5 — Snapshot lồng nhau

Lấy base, union(0,1), lấy inner, union(1,2), rollback(inner). Trạng thái nào được giữ?

**Đáp án:** Nhóm {0,1} được giữ; 2 trở lại nhóm riêng.

### Bài 6 — Vì sao không nén đường đi?

Find trong rollback DSU không nén đường đi để bảo đảm tính chất nào?

**Đáp án:** Find không sửa parent và không tạo thay đổi cần ghi log; history chỉ cần ghi những thay đổi do union.

### Bài 7 — Union by size

Vì sao union by size giới hạn chiều cao O(log n) ngay cả khi không path compression?

**Đáp án:** Mỗi lần một nút tăng độ sâu, kích thước thành phần chứa nó ít nhất gấp đôi; kích thước tối đa n nên chỉ có O(log n) lần tăng độ sâu.

### Bài 8 — Chi phí rollback

Nếu có t union thành công sau snapshot, rollback về snapshot tốn bao nhiêu?

**Đáp án:** O(t), vì mỗi bản ghi được pop và khôi phục trong O(1).

### Bài 9 — Tại sao phải LIFO?

Nếu union B dưới A, sau đó hợp nhất thành phần A với C, tại sao phải undo union thứ hai trước?

**Đáp án:** Vì union sau có thể thay đổi root hoặc size liên quan tới union trước. Undo theo thứ tự ngược khôi phục đúng tiền trạng thái của từng bản ghi.

### Bài 10 — Cạnh hoạt động theo thời gian

Một cạnh được thêm trước mốc truy vấn 2 và bị xóa sau mốc truy vấn 5. Nếu dùng khoảng nửa mở trên các mốc query, khoảng hoạt động là gì?

**Đáp án:** [2,6) nếu cạnh có mặt tại các mốc 2, 3, 4, 5 và không còn ở mốc 6. Phải xác định rõ thời điểm query quan sát cập nhật.

### Bài 11 — Segment tree theo thời gian

Vì sao một khoảng hoạt động được lưu ở O(log Q) nút segment tree?

**Đáp án:** Một đoạn liên tiếp có thể được phân rã thành O(1 + log Q) đoạn chuẩn không giao nhau trong segment tree.

### Bài 12 — Rollback giữa hai nhánh

Khi DFS xong nhánh trái của segment tree, tại sao phải rollback trước khi DFS nhánh phải?

**Đáp án:** Để các cạnh chỉ hoạt động trong nhánh trái không ảnh hưởng tới truy vấn ở nhánh phải. Nhánh phải phải bắt đầu từ trạng thái chung của cha.

### Bài 13 — Rollback và persistence

Một ứng dụng cần truy cập đồng thời trạng thái DSU của 10 phiên bản cũ mà không bỏ trạng thái hiện tại. Rollback DSU có phù hợp trực tiếp không?

**Đáp án:** Không. Rollback DSU giữ một trạng thái mutable và hoàn tác LIFO; cần persistent DSU hoặc một cách lưu phiên bản khác.

### Bài 14 — Dynamic connectivity online

Một server nhận add/remove cạnh tùy ý và phải trả lời truy vấn ngay, không biết trước các sự kiện tương lai. Segment tree theo thời gian có áp dụng trực tiếp không?

**Đáp án:** Không. Cách này cần biết trước khoảng hoạt động; bài toán online cần cấu trúc dynamic connectivity chuyên biệt hoặc một chiến lược khác phù hợp.

## 18. Quy trình thiết kế rollback DSU

Trước khi chọn rollback DSU, hãy kiểm tra:

1. **Có cần undo không?** Nếu chỉ thêm quan hệ và không quay lui, DSU thông thường với path compression thường phù hợp hơn.
2. **Undo có theo LIFO không?** Nếu có, snapshot và history stack là mô hình tự nhiên.
3. **Có thể dùng union by size/rank không?** Đây là điều kiện để find O(log n) khi bỏ path compression.
4. **Find có được phép sửa trạng thái không?** Trong biến thể phổ biến, find phải chỉ đọc.
5. **Mỗi mutation thay đổi những trường nào?** Ghi lại parent, size và mọi metadata liên quan.
6. **Snapshot biểu diễn điều gì?** Chọn rõ độ dài history hay số thao tác; bài này dùng độ dài history của union thành công.
7. **Có no-op union không?** Xác định có ghi marker hay bỏ qua; đừng trộn hai semantics.
8. **Rollback theo checkpoint nào?** Bảo đảm checkpoint còn thuộc tiền tố lịch sử hiện tại.
9. **Có thể xử lý offline không?** Nếu biết trước các khoảng hoạt động, segment tree theo thời gian là lựa chọn phổ biến.
10. **Có cần trạng thái cũ tồn tại đồng thời không?** Nếu có, cân nhắc persistence thay vì rollback.
11. **Có xóa cạnh online không?** Nếu có, rollback DSU đơn lẻ không đủ.
12. **Đo đúng chi phí:** find/union O(log n), rollback O(số union thành công bị undo), history O(số union chưa rollback).

## 19. Tổng kết

Rollback DSU mở rộng DSU bằng một **ngăn xếp lịch sử thay đổi**. Mỗi union thành công ghi lại root con, root cha và size cũ; snapshot lưu độ dài history; rollback pop các bản ghi theo thứ tự ngược để khôi phục parent, size và component count.

Rollback DSU thường **không dùng path compression** vì find khi đó chỉ đọc parent và không tạo thay đổi cần ghi log. Kết hợp union by size, chiều cao cây được giữ ở O(log n), nên find và union có O(log n) worst-case; snapshot O(1), còn rollback t bản ghi O(t).

Giá trị lớn của kỹ thuật này xuất hiện trong các thuật toán duyệt nhiều nhánh hoặc xử lý ngoại tuyến. Với dynamic connectivity đã biết trước dòng thời gian, ta đưa khoảng hoạt động của mỗi cạnh vào segment tree theo thời gian, DFS cây đó, áp dụng union khi đi xuống và rollback khi đi lên. Nhờ vậy, mỗi truy vấn nhìn thấy đúng tập cạnh đang hoạt động tại thời điểm tương ứng.

Hãy nhớ ba điểm: **rollback là LIFO**, **find thường không nén đường đi**, và **rollback DSU không phải cấu trúc xóa cạnh trực tuyến tùy ý**. Chọn nó khi bài toán cần quay lui giữa các trạng thái hoặc xử lý khoảng thời gian đã biết; nếu chỉ hợp nhất nhóm theo một chiều, DSU thông thường thường đơn giản và nhanh hơn.
