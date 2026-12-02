# Cây đoạn nhiều phiên bản cho truy vấn lịch sử

**Cây đoạn nhiều phiên bản** (*persistent segment tree*) là cấu trúc dữ liệu cho phép giữ lại nhiều trạng thái của cùng một mảng sau các lần cập nhật. Mỗi phiên bản có một gốc cây riêng; khi cập nhật một phiên bản, ta tạo các node mới trên đường đi từ gốc đến lá bị thay đổi và dùng lại toàn bộ node không bị ảnh hưởng. Nhờ vậy, phiên bản cũ vẫn nguyên vẹn, còn phiên bản mới chỉ cần thêm O(log n) node.

Cấu trúc này đặc biệt hữu ích cho truy vấn lịch sử: “Tổng đoạn [l,r) ở trạng thái sau lần cập nhật thứ 5 là bao nhiêu?”, “Giá trị tại vị trí i trước khi sửa là gì?”, hoặc “Hai nhánh lịch sử có chung trạng thái ban đầu nào?”. Thay vì sao chép toàn bộ mảng cho mỗi phiên bản, persistent segment tree chia sẻ phần lớn cấu trúc giữa các phiên bản.

Ý tưởng cốt lõi là **bất biến** (*immutability*): node đã được tạo thì không sửa nội dung. Một cập nhật tạo đường node mới, nhưng các nhánh không đổi tiếp tục trỏ đến node cũ. Mỗi root là một snapshot logic hoàn chỉnh của mảng tại một thời điểm.

Bài thuộc chương **Bất biến và phiên bản** của học phần cấu trúc dữ liệu. Ta sẽ xây dựng cây đoạn tổng, áp dụng path copying, quản lý root theo phiên bản, truy vấn một phiên bản bất kỳ, phân tích bộ nhớ và so sánh với sao chép toàn bộ mảng, rollback và các cấu trúc persistent khác.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích persistence và phân biệt partial, full persistence ở mức khái niệm.
- Mô tả vì sao cây đoạn phù hợp để tạo nhiều phiên bản bằng path copying.
- Giải thích node bất biến, root phiên bản và structural sharing.
- Xây dựng cây đoạn ban đầu cho mảng.
- Tạo phiên bản mới khi gán một phần tử tại vị trí i.
- Truy vấn tổng đoạn trên bất kỳ phiên bản cũ hoặc mới nào.
- Phân tích số node mới mỗi lần cập nhật và tổng bộ nhớ.
- Phân biệt cập nhật trên một nhánh lịch sử với cập nhật từ bất kỳ phiên bản nào.
- Nhận biết lỗi thường gặp khi vô tình sửa node dùng chung.
- So sánh persistent segment tree với snapshot toàn mảng, rollback và cây đoạn thông thường.

## 1. Bài toán lưu lịch sử trạng thái

Giả sử một mảng số nguyên được cập nhật nhiều lần:

- Phiên bản 0: trạng thái ban đầu.
- Phiên bản 1: sửa vị trí 2.
- Phiên bản 2: sửa vị trí 5 dựa trên phiên bản 1.
- Phiên bản 3: quay lại phiên bản 0 rồi sửa vị trí 1.

Ta muốn giữ khả năng truy vấn bất kỳ phiên bản nào sau khi đã tạo các phiên bản khác.

Nếu chỉ có một mảng mutable, cập nhật sẽ ghi đè giá trị cũ. Muốn giữ lịch sử, cách đơn giản là sao chép cả mảng trước mỗi cập nhật. Nhưng nếu mảng có n phần tử và có q lần cập nhật, cách đó cần O(nq) bộ nhớ cho các bản sao.

Persistent segment tree tận dụng cấu trúc phân cấp của cây đoạn. Một cập nhật điểm chỉ ảnh hưởng đến một lá và các tổ tiên của nó; các nhánh khác vẫn giữ nguyên. Ta chỉ tạo bản sao cho đường bị ảnh hưởng.

### Ví dụ nhỏ

Mảng ban đầu:

\[
A_0=[2,4,6,8].
\]

Tạo phiên bản 1 bằng cách gán A[1]=10:

\[
A_1=[2,10,6,8].
\]

Tạo phiên bản 2 từ phiên bản 1 bằng cách gán A[3]=1:

\[
A_2=[2,10,6,1].
\]

Ba phiên bản cùng tồn tại. Truy vấn tổng đoạn [0,4) lần lượt trả 20, 26 và 19. Phiên bản 0 vẫn trả về 20 dù hai cập nhật đã diễn ra.

## 2. Persistence và tính bất biến

Một cấu trúc dữ liệu là **persistent** khi các phiên bản trước vẫn có thể được sử dụng sau khi cập nhật tạo phiên bản mới.

Có thể phân biệt:

- **Partial persistence:** đọc được mọi phiên bản, nhưng chỉ cập nhật phiên bản mới nhất.
- **Full persistence:** có thể cập nhật từ bất kỳ phiên bản nào, tạo ra các nhánh lịch sử.
- **Confluent persistence:** có thể kết hợp nhiều phiên bản thành một phiên bản mới; đây là dạng mạnh hơn và cần thiết kế riêng.

Persistent segment tree dùng path copying tự nhiên hỗ trợ full persistence: một lần update nhận root bất kỳ và trả về root mới. Các root cũ không thay đổi.

### Bất biến của node

Với cây đoạn tổng, mỗi node lưu:

- Khoảng chỉ số mà node đại diện.
- Tổng các phần tử trong khoảng đó.
- Con trỏ đến node con trái và phải.

Node bất biến nghĩa là sau khi tạo:

- `sum` không bị sửa.
- Con trỏ `left` và `right` không bị thay đổi.
- Không có cập nhật nào ghi đè dữ liệu của node đang được phiên bản khác dùng.

Khi cần thay đổi một nhánh, ta tạo node mới với con trỏ đến các node con thích hợp. Node cũ vẫn tồn tại để phục vụ các root cũ.

## 3. Cây đoạn cơ sở

Với mảng A có n phần tử, cây đoạn gốc quản lý khoảng chỉ số nửa mở [0,n).

- Lá biểu diễn một phần tử A[i].
- Node nội bộ quản lý hợp của hai khoảng con.
- Với bài toán tổng đoạn, `sum(node) = sum(left) + sum(right)`.

Ví dụ A=[2,4,6,8]:

~~~text
                 [0,4) sum=20
                 /           \
         [0,2) sum=6       [2,4) sum=14
          /      \          /       \
      [0,1)    [1,2)    [2,3)     [3,4)
        2         4        6          8
~~~

Cây cân bằng có chiều cao O(log n). Một truy vấn tổng đoạn tiêu chuẩn chỉ thăm O(log n) node biên và các node phủ trọn đoạn; thời gian O(log n) cho một truy vấn đoạn trên cây đoạn.

### Quy ước khoảng nửa mở

Bài này dùng khoảng [l,r): gồm l nhưng không gồm r.

- Toàn mảng là [0,n).
- Một phần tử ở i là [i,i+1).
- Đoạn rỗng khi l=r.
- Điều kiện hợp lệ là 0≤l≤r≤n.

Quy ước này giúp chia khoảng tại mid mà không bị trùng phần tử: [lo,mid) và [mid,hi).

## 4. Path copying: sao chép đường cập nhật

Giả sử muốn gán A[i]=x.

Trong cây đoạn, chỉ một đường từ root đến lá i bị ảnh hưởng:

1. Tạo node mới cho root.
2. Xác định i thuộc nửa trái hay nửa phải.
3. Đệ quy cập nhật đúng một node con và nhận về con trỏ mới.
4. Con trỏ còn lại tiếp tục trỏ đến node cũ.
5. Tính lại sum của node mới từ hai con.
6. Trả root mới.

Các node không nằm trên đường đi được chia sẻ giữa phiên bản cũ và mới.

~~~text
Trước update tại vị trí 1:

          R0
         /  \
       A      B
      / \    / \
     C   D  E   F

Sau update, chỉ đường R-A-D được tạo mới:

          R1
         /  \
       A'     B  <--- dùng lại
      / \
     C  D'

R0 vẫn trỏ đến A, B.
R1 dùng A', B.
C, B, E, F được chia sẻ.
~~~

Với cây cân bằng, đường từ root đến lá có O(log n) node. Vì vậy, mỗi point update chỉ tạo O(log n) node mới, thay vì sao chép toàn bộ O(n) node.

### Structural sharing

**Structural sharing** là việc nhiều phiên bản cùng trỏ đến một node bất biến. Đây là lý do bộ nhớ giảm: node không thay đổi được dùng chung, node thay đổi được thay bằng bản mới.

Chia sẻ chỉ an toàn khi node thực sự bất biến. Nếu một phiên bản sửa trực tiếp node B dùng chung, phiên bản khác cũng bị thay đổi theo.

## 5. Cập nhật điểm và tạo root mới

Định nghĩa thao tác:

\[
update(root, lo, hi, i, x)\rightarrow root'.
\]

Điều kiện:

- root quản lý khoảng [lo,hi).
- i thuộc khoảng đó.
- x là giá trị mới cần gán tại i.

Nếu hi−lo=1, đây là lá; tạo lá mới có sum=x.

Nếu là node nội bộ:

- mid=(lo+hi)//2.
- Nếu i<mid, cập nhật con trái; giữ nguyên con phải.
- Ngược lại, cập nhật con phải; giữ nguyên con trái.
- Tạo node mới với tổng bằng tổng hai con mới/cũ.

Không sửa node cũ. Kết quả là một root mới đại diện cho toàn bộ mảng sau cập nhật.

### Gán giá trị và cộng delta

Có hai API thường gặp:

- **Point assignment:** gán A[i]=x. Đây là API trong bài.
- **Point addition:** A[i]+=delta. Muốn dùng cách này, cần đọc giá trị cũ tại i hoặc truyền giá trị mới đã tính từ tầng gọi.

Với assignment, lá mới lưu trực tiếp x. Các node tổ tiên tính lại tổng. Cả hai loại đều chỉ cần O(log n) node mới.

## 6. Truy vấn một phiên bản bất kỳ

Vì mỗi phiên bản có root riêng, truy vấn nhận root của phiên bản cần đọc:

\[
query(root,l,r)\rightarrow sum(A_{version}[l:r]).
\]

Quy tắc đệ quy:

- Nếu node rỗng hoặc khoảng node không giao [l,r), trả 0.
- Nếu khoảng node nằm trọn trong [l,r), trả sum của node.
- Nếu giao một phần, truy vấn hai con rồi cộng kết quả.

Truy vấn chỉ đọc node, không tạo node mới và không sửa trạng thái.

### Ví dụ truy vấn lịch sử

Với:

- A0=[2,4,6,8]
- A1=[2,10,6,8]
- A2=[2,10,6,1]

Ta có:

| Phiên bản | Root | Query [0,4) | Query [1,3) |
|---|---|---:|---:|
| 0 | root0 | 20 | 10 |
| 1 | root1 | 26 | 16 |
| 2 | root2 | 19 | 16 |

Cùng một hàm query hoạt động trên cả ba root. Không cần rollback về trạng thái cũ trước khi truy vấn.

## 7. Quản lý phiên bản và phân nhánh lịch sử

Có thể lưu một danh sách `roots`, trong đó `roots[v]` là root của phiên bản v.

- `roots[0]` là cây ban đầu.
- Khi cập nhật phiên bản mới nhất, dùng `roots[-1]` làm nguồn.
- Khi muốn phân nhánh từ lịch sử, chọn bất kỳ `roots[v]`.
- Root trả về được thêm vào danh sách để tạo một phiên bản mới.

Ví dụ:

~~~text
                 root0
                /     \
           update A   update B
              |          |
            root1      root2
              |
           update C
              |
            root3

root2 vẫn là nhánh độc lập từ root0.
root3 được tạo từ root1.
~~~

Đây là full persistence: phiên bản mới có thể được tạo từ bất kỳ root cũ nào. Thứ tự phiên bản là thứ tự tạo, không nhất thiết là một chuỗi tuyến tính duy nhất.

### Version ID

Một API có thể cấp version ID tăng dần:

- `update(version_id, i, value)` đọc root nguồn.
- Tạo root mới.
- Lưu root mới tại version ID tiếp theo.
- Trả về ID mới.

Không nên ghi đè `roots[version_id]` cũ. Nếu muốn loại bỏ lịch sử, đó là thao tác quản lý vòng đời phiên bản riêng và cần bảo đảm không còn client nào sử dụng root đó.

## 8. Cài đặt persistent segment tree trong Python

Ví dụ dùng node bất biến với `dataclass(frozen=True)` (Python 3.7 trở lên). Mỗi lần cập nhật tạo node mới trên đường đi và dùng lại node con không thay đổi.

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class Node:
    total: int
    left: "Node | None" = None
    right: "Node | None" = None


class PersistentSegmentTree:
    def __init__(self, values):
        if not values:
            raise ValueError("values must not be empty")

        self.n = len(values)
        self.roots = [self._build(values, 0, self.n)]

    def _build(self, values, lo, hi):
        if hi - lo == 1:
            return Node(total=values[lo])

        mid = (lo + hi) // 2
        left = self._build(values, lo, mid)
        right = self._build(values, mid, hi)
        return Node(total=left.total + right.total, left=left, right=right)

    def update(self, version, index, value):
        if (
            not isinstance(version, int)
            or isinstance(version, bool)
            or not 0 <= version < len(self.roots)
        ):
            raise IndexError("unknown version")
        if (
            not isinstance(index, int)
            or isinstance(index, bool)
            or not 0 <= index < self.n
        ):
            raise IndexError("index out of range")

        new_root = self._update(
            self.roots[version], 0, self.n, index, value
        )
        self.roots.append(new_root)
        return len(self.roots) - 1

    def _update(self, node, lo, hi, index, value):
        if hi - lo == 1:
            return Node(total=value)

        mid = (lo + hi) // 2
        if index < mid:
            new_left = self._update(node.left, lo, mid, index, value)
            new_right = node.right
        else:
            new_left = node.left
            new_right = self._update(node.right, mid, hi, index, value)

        return Node(
            total=new_left.total + new_right.total,
            left=new_left,
            right=new_right,
        )

    def query(self, version, left, right):
        if (
            not isinstance(version, int)
            or isinstance(version, bool)
            or not 0 <= version < len(self.roots)
        ):
            raise IndexError("unknown version")
        if (
            not isinstance(left, int)
            or isinstance(left, bool)
            or not isinstance(right, int)
            or isinstance(right, bool)
            or not 0 <= left <= right <= self.n
        ):
            raise ValueError("invalid query range")
        if left == right:
            return 0

        return self._query(
            self.roots[version], 0, self.n, left, right
        )

    def _query(self, node, lo, hi, ql, qr):
        if node is None or qr <= lo or hi <= ql:
            return 0
        if ql <= lo and hi <= qr:
            return node.total

        mid = (lo + hi) // 2
        return (
            self._query(node.left, lo, mid, ql, qr)
            + self._query(node.right, mid, hi, ql, qr)
        )


tree = PersistentSegmentTree([2, 4, 6, 8])
v0 = 0

v1 = tree.update(v0, 1, 10)  # [2, 10, 6, 8]
v2 = tree.update(v1, 3, 1)   # [2, 10, 6, 1]
v3 = tree.update(v0, 0, 7)   # nhánh mới từ v0: [7, 4, 6, 8]

assert tree.query(v0, 0, 4) == 20
assert tree.query(v1, 0, 4) == 26
assert tree.query(v2, 0, 4) == 19
assert tree.query(v3, 0, 4) == 25

assert tree.query(v0, 1, 3) == 10
assert tree.query(v1, 1, 3) == 16
assert tree.query(v2, 1, 3) == 16
assert tree.query(v3, 1, 3) == 10

assert tree.query(v0, 2, 2) == 0
~~~

### Đọc code theo bất biến

- `Node` là frozen nên không thể gán lại `total`, `left` hoặc `right`.
- `_build` tạo cây ban đầu.
- `_update` chỉ tạo node mới trên một đường; con không thay đổi được dùng lại.
- `roots` lưu một root cho mỗi phiên bản.
- `query` chỉ đọc root được chọn.
- `update(version, ...)` có thể nhận bất kỳ version ID nào, nên ví dụ hỗ trợ phân nhánh.

Python dùng tham chiếu object để chia sẻ node. Trong ngôn ngữ quản lý bộ nhớ thủ công, cần bảo đảm node cũ còn sống chừng nào còn root hoặc node khác trỏ tới nó.

## 9. Độ phức tạp thời gian

Với n phần tử và cây cân bằng:

| Thao tác | Thời gian |
|---|---:|
| Build ban đầu | O(n) |
| Query tổng đoạn | O(log n) |
| Point assignment tạo phiên bản mới | O(log n) |
| Lấy root theo version ID | O(1) |
| Lưu một root mới | O(1) |

Một point update tạo O(log n) node mới vì chỉ có một đường từ gốc đến lá bị sao chép. Query tiêu chuẩn trên segment tree thăm O(log n) node biên/canonical nodes cho một đoạn liên tục.

Nếu dùng thao tác khác như range update với lazy propagation, chi phí và cách sao chép node sẽ khác; cần clone mọi node có lazy tag hoặc con trỏ bị thay đổi. Không thể tái sử dụng code point update ở trên như thể nó hỗ trợ range update.

## 10. Độ phức tạp bộ nhớ

Cây đoạn ban đầu có O(n) node. Mỗi lần point update tạo O(log n) node mới. Với q phiên bản mới được tạo bằng q lần cập nhật:

Với cách chia đôi khoảng đến khi mỗi lá chứa một phần tử, cây ban đầu có đúng 2n−1 node. Độ sâu lớn nhất là O(log n), nên mỗi update tạo tối đa O(log n) node dọc theo một đường root-to-leaf.

\[
Space=O(n+q\log n).
\]

Nếu chỉ tạo q truy vấn mà không cập nhật, không có node mới được tạo. Nếu cập nhật nhiều lần từ các root khác nhau, cận tổng vẫn là O(n+q log n) vì mỗi update thêm tối đa O(log n) node.

### So sánh với sao chép toàn bộ mảng

| Cách lưu lịch sử | Bộ nhớ cho q lần cập nhật |
|---|---:|
| Sao chép mảng mỗi lần | O(nq) |
| Persistent segment tree | O(n+q log n) |
| Chỉ giữ trạng thái mới nhất | O(n) |

Khi q lớn và n lớn, path copying có thể tiết kiệm đáng kể. Tuy nhiên, mỗi node có overhead con trỏ và object; với mảng nhỏ hoặc số phiên bản ít, bản sao mảng có thể đơn giản và nhanh hơn trong thực tế.

## 11. Vì sao node cũ không được sửa?

Giả sử root0 và root1 cùng trỏ đến node B. Nếu update root1 sửa trực tiếp `B.total`, root0 cũng quan sát giá trị mới vì cả hai root cùng tham chiếu một object.

Điều đó phá vỡ ý nghĩa snapshot: root0 không còn đại diện cho trạng thái cũ.

Bất biến yêu cầu:

- Node đã được chia sẻ chỉ đọc.
- Mọi thay đổi tạo node mới.
- Node mới có thể trỏ đến node cũ không đổi.
- Root phiên bản là điểm vào duy nhất xác định trạng thái.

Trong code Python, `frozen=True` giúp chặn phép gán thuộc tính sau khi khởi tạo. Nhưng bất biến là quy tắc thiết kế rộng hơn: nếu node chứa một list mutable và code sửa list đó, `frozen=True` không tự làm nội dung list trở nên bất biến. Vì vậy ví dụ chỉ dùng tham chiếu node bất biến.

## 12. Những biến thể và mở rộng

### Persistent segment tree cho min/max/gcd

Cấu trúc cây không chỉ lưu tổng. Có thể lưu:

- Minimum hoặc maximum của đoạn.
- GCD của đoạn.
- XOR của đoạn.
- Một phép kết hợp có tính kết hợp (associative operation).

Điều kiện là mỗi node có thể tính giá trị tổng hợp từ hai node con. Khi đó path copying giữ nguyên nguyên lý.

### Persistent frequency tree

Một biến thể lưu tần suất khóa trong từng đoạn giá trị. Nó thường được dùng cho truy vấn thống kê như kth smallest hoặc số phần tử nhỏ hơn x trong một prefix. Mỗi phiên bản biểu diễn phân bố tần suất tại một thời điểm.

### Lazy propagation

Persistent segment tree hỗ trợ range update bằng cách sao chép các node được thăm và giữ lazy tag riêng cho từng phiên bản. Phải cẩn thận không sửa tag hoặc con trỏ trên node được chia sẻ. Một thao tác range update thường tạo O(log n) node với một số cấu trúc lazy chuẩn, nhưng chi tiết phụ thuộc loại cập nhật và cách đẩy tag; cần phân tích riêng thay vì áp dụng máy móc.

## 13. So sánh với snapshot, rollback và cây đoạn mutable

| Kỹ thuật | Giữ được phiên bản cũ? | Tạo nhánh từ phiên bản cũ? | Ý tưởng bộ nhớ |
|---|---|---|---|
| Mutable segment tree | Không | Không | O(n) cho trạng thái hiện tại |
| Sao chép toàn mảng | Có | Có | O(n) mỗi phiên bản |
| Rollback + log thay đổi | Trong phạm vi log và thứ tự rollback | Thường cần điều phối tuần tự | O(số thay đổi được ghi) |
| Persistent segment tree | Có | Có | O(n+q log n) cho q point updates |

### Snapshot toàn mảng

Dễ hiểu và dễ triển khai. Mỗi phiên bản độc lập, không cần lo node chia sẻ. Đổi lại, sao chép O(n) phần tử mỗi lần cập nhật.

### Rollback

Rollback lưu lại giá trị cũ trước khi sửa, rồi khôi phục theo thứ tự ngược. Kỹ thuật này hữu ích trong thuật toán offline hoặc DFS trên không gian trạng thái. Nhưng thường chỉ duy trì một trạng thái mutable đang hoạt động cùng log; muốn truy cập ngẫu nhiên nhiều phiên bản đồng thời cần quản lý checkpoint và thứ tự thao tác cẩn thận.

### Persistent segment tree

Giữ nhiều root cùng lúc, cho phép truy vấn lịch sử và phân nhánh trực tiếp. Đổi lại, cần quản lý vòng đời node, root và bộ nhớ chia sẻ.

## 14. Các lỗi thường gặp

1. **Sửa node cũ tại chỗ:** mọi phiên bản đang chia sẻ node đó đều bị thay đổi.
2. **Sao chép cả hai nhánh ở mỗi update:** làm mất lợi ích structural sharing và có thể tăng chi phí lên O(n).
3. **Chỉ lưu root mới nhất:** không còn cách truy vấn các phiên bản trước.
4. **Cập nhật nhầm root nguồn:** một nhánh lịch sử có thể bắt đầu từ phiên bản không mong muốn.
5. **Nhầm assignment với addition:** `A[i]=x` khác `A[i]+=delta`.
6. **Dùng khoảng đóng ở một hàm và nửa mở ở hàm khác:** dễ lệch chỉ số hoặc tính thừa phần tử.
7. **Không kiểm tra version ID:** có thể truy vấn root không tồn tại.
8. **Không kiểm tra i hoặc [l,r):** truy cập ngoài miền hoặc trả kết quả sai.
9. **Không tạo node mới cho tổ tiên:** tổng của phiên bản mới không được cập nhật đầy đủ.
10. **Dùng mutable payload bên trong node frozen:** thuộc tính ngoài bất biến nhưng dữ liệu lồng bên trong vẫn có thể thay đổi.
11. **Giả định query tạo phiên bản:** query chỉ đọc, không cần thêm root.
12. **Tưởng bộ nhớ chỉ O(log n):** mỗi update chỉ tạo O(log n) node, nhưng tổng bộ nhớ còn có cây ban đầu và tất cả node của các update trước.
13. **Nhầm số version với số nhánh:** nhiều version có thể cùng bắt nguồn từ một root cũ.
14. **Dùng persistent segment tree khi chỉ cần trạng thái hiện tại:** mutable segment tree có thể đơn giản và tiết kiệm hơn.
15. **Áp dụng path copying không kiểm soát với lazy propagation:** cần sao chép tag/node trước khi thay đổi.

## 15. Bài tập tự kiểm tra

**Câu 1.** Persistent data structure khác mutable data structure ở điểm cốt lõi nào?

**Câu 2.** Vì sao point update trên persistent segment tree chỉ cần tạo O(log n) node mới?

**Câu 3.** Với A0=[2,4,6,8], tạo A1 bằng cách gán A1[1]=10. Tổng [0,4) của A0 và A1 lần lượt là bao nhiêu?

**Câu 4.** Nếu root0 và root1 cùng trỏ đến node B, điều gì xảy ra nếu sửa B tại chỗ?

**Câu 5.** Vì sao node bất biến cho phép structural sharing an toàn?

**Câu 6.** Trong API dùng roots[v], làm thế nào để tạo một nhánh mới từ phiên bản 0 sau khi đã có phiên bản 2?

**Câu 7.** Với cây ban đầu có n lá và q lần point update, tổng bộ nhớ là bao nhiêu?

**Câu 8.** Query [l,r) có tạo node mới không? Vì sao?

**Câu 9.** Phân biệt partial persistence và full persistence.

**Câu 10.** Khi nào sao chép toàn mảng có thể là lựa chọn tốt hơn persistent segment tree?

**Câu 11.** Vì sao `frozen=True` không tự bảo đảm mọi dữ liệu lồng trong node đều bất biến?

**Câu 12.** Muốn hỗ trợ range update với lazy propagation, cần lưu ý gì khi path copying?

### Gợi ý đáp án

1. Persistent giữ các phiên bản cũ có thể truy vấn sau cập nhật; mutable thường ghi đè trạng thái hiện tại.
2. Chỉ một đường root-to-leaf có thể thay đổi; cây cân bằng có chiều cao O(log n), các nhánh khác được chia sẻ.
3. A0 có tổng 20; A1=[2,10,6,8] có tổng 26.
4. Root0 cũng nhìn thấy thay đổi qua node B, nên snapshot cũ bị phá vỡ.
5. Node đã tạo không đổi, vì vậy mọi root cùng trỏ đến nó đều quan sát cùng một nội dung ổn định.
6. Gọi update với version=0; root mới được thêm thành một version ID mới, không ghi đè roots[0].
7. O(n+q log n).
8. Không. Query chỉ đọc các node và cộng kết quả.
9. Partial persistence cho phép đọc mọi phiên bản nhưng chỉ cập nhật phiên bản mới nhất; full persistence cho phép cập nhật từ bất kỳ phiên bản nào.
10. Khi n nhỏ, q ít hoặc overhead node/con trỏ lớn hơn chi phí copy mảng.
11. Nó ngăn gán lại field, nhưng một list/dict mutable được tham chiếu từ field vẫn có thể bị sửa.
12. Mọi node hoặc lazy tag bị thay đổi phải được clone; không được đẩy tag bằng cách sửa node được chia sẻ.

## Ghi nhớ

Persistent segment tree giữ nhiều phiên bản của một mảng bằng cách lưu root riêng cho mỗi phiên bản. Node bất biến không bị sửa sau khi tạo; point update dùng path copying để tạo node mới trên đường từ root đến lá, còn các nhánh không đổi được chia sẻ với phiên bản cũ.

Với cây đoạn tổng trên n phần tử, build cần O(n), query đoạn O(log n), point update tạo phiên bản mới O(log n). Sau q lần cập nhật, tổng bộ nhớ là O(n+q log n). Vì update nhận root nguồn bất kỳ, cấu trúc hỗ trợ full persistence và có thể tạo nhánh lịch sử.

Bảo đảm lịch sử phụ thuộc vào việc không sửa node dùng chung. Dùng khoảng nửa mở [l,r), kiểm tra version/index hợp lệ, phân biệt assignment với addition và sao chép lazy tag/node đúng cách nếu mở rộng sang range update. Persistent segment tree phù hợp khi cần truy vấn lịch sử hoặc nhiều nhánh trạng thái; nếu chỉ cần trạng thái mới nhất, cây đoạn mutable thường đơn giản hơn.
