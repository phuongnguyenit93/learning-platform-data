# Cây đoạn động cho miền chỉ số lớn và thưa

Một hệ thống có thể cần lưu số lượt truy cập theo ID người dùng từ 0 đến một tỷ, số sự kiện theo timestamp 64-bit, hoặc điểm số trên một lưới tọa độ rất rộng. Mảng thông thường phải dành chỗ cho toàn bộ miền chỉ số, dù phần lớn vị trí chưa từng được sử dụng. **Cây đoạn động (dynamic segment tree)** giải quyết vấn đề này bằng cách chỉ tạo các nút cần thiết khi có cập nhật.

Cây đoạn động còn được gọi là *implicit segment tree* hoặc *sparse segment tree*. Mỗi nút đại diện cho một đoạn của miền chỉ số; hai con đại diện cho nửa trái và nửa phải. Nếu một vùng chưa có dữ liệu và chưa từng được cập nhật, ta có thể để nút tương ứng ở trạng thái chưa cấp phát và hiểu nó như một đoạn chứa giá trị mặc định.

Bài này dùng ví dụ cây đoạn động hỗ trợ **cộng một giá trị trên đoạn và truy vấn tổng đoạn** trên miền số nguyên lớn. Cây dùng lazy propagation để cập nhật đoạn trong O(log U), truy vấn tổng trong O(log U), và chỉ cấp phát nút trên những nhánh cần thiết. Truy vấn không tạo nút mới: khi gặp một nhánh chưa được cấp phát, thuật toán tính đóng góp của nó từ giá trị lazy kế thừa.

Bài thuộc chương **Truy vấn đoạn** của mô-đun **COMPUTER_SCIENCE_DATA_STRUCTURES**. Mô-đun xây dựng nền tảng qua **mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị**, tập trung vào bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này tập trung vào miền chỉ số rất lớn nhưng chỉ một phần nhỏ được cập nhật, cách cấp phát nút theo nhu cầu, lazy propagation, phân tích bộ nhớ và lựa chọn giữa cây đoạn động với nén tọa độ hoặc các cấu trúc khác.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao mảng và cây đoạn cấp phát đầy đủ có thể lãng phí bộ nhớ trên miền chỉ số lớn và thưa.
2. Mô tả cây đoạn động bằng các nút đại diện cho những đoạn lồng nhau.
3. Dùng miền nửa mở [lo, hi) để định nghĩa các đoạn và chia đôi miền.
4. Cài đặt cây đoạn động chỉ cấp phát nút khi cập nhật đi tới nhánh đó.
5. Dùng lazy propagation để hỗ trợ cộng trên đoạn và truy vấn tổng.
6. Trả lời truy vấn trên nhánh chưa cấp phát mà không tạo nút.
7. Phân tích thời gian O(log U) và bộ nhớ O(Q log U) trong đó U là độ rộng miền và Q là số cập nhật.
8. Phân biệt cây đoạn động với cây đoạn cấp phát đầy đủ, Fenwick tree và nén tọa độ.
9. Nhận diện khi nào nén tọa độ đơn giản hơn, và khi nào phải giữ độ dài thực của các đoạn.
10. Chọn cấu trúc phù hợp cho cập nhật trực tuyến trên miền tọa độ lớn.

## 2. Vì sao cần cây đoạn động?

### 2.1. Miền chỉ số lớn nhưng dữ liệu thưa

Giả sử cần lưu tổng số sự kiện theo ID nguyên từ 0 đến 1.000.000.000. Chỉ có vài nghìn ID xuất hiện.

Nếu dùng một mảng có một tỷ phần tử, phần lớn bộ nhớ được dành cho các vị trí bằng 0. Một cây đoạn thông thường cấp phát đầy đủ cũng có số nút tỷ lệ với kích thước miền:

\[
O(U)
\]

với U là số vị trí có thể có.

Cây đoạn động chỉ tạo các nút trên những đường đi cần thiết. Nếu có Q vị trí được cập nhật, số nút thường chỉ ở cỡ O(Q log U), thay vì O(U).

### 2.2. Ví dụ ứng dụng

- Bộ đếm sự kiện theo timestamp 64-bit.
- Số lượng giao dịch theo mã sản phẩm có miền ID rất rộng.
- Điểm số theo tọa độ trong game hoặc mô phỏng.
- Bộ đếm tần suất theo khóa số nguyên lớn.
- Truy vấn tổng trên các khoảng thời gian được cập nhật trực tuyến.
- Một số bài toán hình học, sweep line hoặc xử lý tọa độ trong miền lớn.

Điểm chung là miền chỉ số có thể rất rộng, nhưng mỗi thời điểm chỉ có một phần nhỏ các vùng được cập nhật.

### 2.3. Cây đoạn động không làm miền chỉ số nhỏ lại

Cây vẫn đại diện cho toàn bộ miền [lo, hi). Nó không bỏ qua các chỉ số chưa dùng về mặt logic; các vùng chưa cấp phát được hiểu là đang mang giá trị mặc định.

Ví dụ nếu chưa cập nhật bất kỳ vị trí nào, root có thể là None. Về mặt bài toán, mọi phần tử vẫn tồn tại và có giá trị 0; về mặt bộ nhớ, chưa cần tạo một nút cho từng phần tử.

## 3. Mô hình miền và cấu trúc nút

### 3.1. Miền nửa mở [lo, hi)

Bài dùng miền số nguyên:

\[
[lo,hi)=\{lo,lo+1,\ldots,hi-1\}.
\]

Độ rộng miền:

\[
U=hi-lo.
\]

Điều kiện khởi tạo:

\[
lo<hi.
\]

Mỗi cập nhật hoặc truy vấn đoạn phải nằm trong miền:

\[
lo\le L\le R\le hi.
\]

Đoạn [L,R) có độ dài R−L. Cập nhật điểm tại chỉ số x tương ứng đoạn [x,x+1).

Miền không nhất thiết bắt đầu từ 0 và cũng không cần có độ rộng là lũy thừa của hai. Cây chia đôi bằng midpoint cho tới khi đoạn có độ dài 1.

### 3.2. Một nút lưu gì?

Trong ví dụ range add/range sum, mỗi nút lưu:

- total: tổng giá trị của toàn bộ đoạn nút quản lý.
- lazy: giá trị cộng đang chờ được truyền xuống hai con.
- left: con trái, có thể chưa được cấp phát.
- right: con phải, có thể chưa được cấp phát.

Nếu nút quản lý [a,b), midpoint là:

\[
mid=a+\lfloor(b-a)/2\rfloor.
\]

Hai con đại diện:

- Con trái: [a, mid).
- Con phải: [mid, b).

Mọi chỉ số nguyên trong đoạn cha nằm trong đúng một trong hai đoạn con.

### 3.3. Nút chưa cấp phát có ý nghĩa gì?

Trong ví dụ này, giá trị ban đầu của mọi vị trí là 0. Vì thế:

- Một nhánh None không chứa cập nhật riêng nào.
- Nếu không có lazy từ tổ tiên, tổng của nhánh đó là 0.
- Nếu tổ tiên có lazy chưa đẩy xuống, nhánh None vẫn nhận phần cộng đó trên từng vị trí.

Điểm thứ ba rất quan trọng. Không thể luôn coi nhánh thiếu là tổng 0 nếu một nút cha đang giữ lazy tag chưa được truyền xuống.

## 4. Cách cây được tạo theo nhu cầu

### 4.1. Chỉ tạo đường đi tới vùng cập nhật

Giả sử miền [0,16) và ta cập nhật điểm 13.

~~~text
[0,16)
       \
      [8,16)
          \
         [12,16)
             /
          [12,14)
              \
             [13,14)
~~~

Chỉ những nút trên đường đi tới lá [13,14) cần được tạo. Những nhánh không liên quan vẫn là None.

Nếu cập nhật một đoạn lớn phủ toàn bộ [0,16), chỉ cần tạo root và lưu lazy tại root; chưa cần tạo hai con.

### 4.2. Chia đôi miền không cần lũy thừa hai

Với miền [0,10):

~~~text
             [0,10)
             /    \
         [0,5)   [5,10)
         /  \      /  \
      [0,2) [2,5) [5,7) [7,10)
~~~

Độ sâu lớn nhất vẫn O(log U), vì mỗi lần chia, độ rộng đoạn giảm gần một nửa.

### 4.3. Khác với cây đoạn cấp phát đầy đủ

Cây đoạn cấp phát đầy đủ tạo trước các nút cho toàn miền, kể cả vùng chưa có dữ liệu. Cây đoạn động chỉ tạo nút khi thao tác cần đi vào vùng đó.

| Đặc điểm | Cây đoạn đầy đủ | Cây đoạn động |
| --- | --- | --- |
| Miền chỉ số | Thường vừa phải | Có thể rất lớn |
| Nút ban đầu | Cấp phát theo toàn miền | Có thể chỉ có root hoặc chưa có nút |
| Bộ nhớ | O(U) | Theo số vùng đã chạm, thường O(Q log U) |
| Cập nhật/truy vấn | O(log U) | O(log U) |
| Vùng chưa dùng | Vẫn chiếm chỗ | Không cần cấp phát |
| Cập nhật trực tuyến | Có | Có |

Dynamic ở đây nói tới việc cấp phát cấu trúc trong lúc chạy và hỗ trợ cập nhật. Nó không có nghĩa cây tự động giữ mọi phiên bản lịch sử; persistence là một biến thể riêng.

## 5. Lazy propagation cho range add và range sum

### 5.1. Hai thao tác

Ta hỗ trợ:

- range_add(L, R, delta): cộng delta vào mọi phần tử trong [L,R).
- range_sum(L, R): trả tổng các phần tử trong [L,R).

Nếu một nút quản lý đoạn [a,b) và cộng delta lên toàn đoạn, tổng tăng:

\[
delta\cdot(b-a).
\]

Ta cập nhật total ngay và cộng delta vào lazy. Chưa cần đi xuống hai con.

### 5.2. Ý nghĩa lazy tag

Lazy tag cho biết một lượng cộng đã được áp dụng cho toàn đoạn nút quản lý nhưng chưa được phản ánh trong các nút con.

Ví dụ:

~~~text
Nút [0,8):
total = 24
lazy  = 3

Điều đó có nghĩa mỗi vị trí trong [0,8) đã được cộng thêm 3.
Tổng tăng 3 * 8 = 24.
~~~

Các con có thể chưa tồn tại hoặc chưa phản ánh lượng cộng này. Khi một cập nhật cần đi sâu vào một phần của đoạn, ta đẩy lazy xuống hai con.

### 5.3. Đẩy lazy (push)

Nếu node quản lý [a,b) có lazy = d và b−a > 1:

1. Tạo con trái và con phải nếu chúng chưa tồn tại.
2. Cộng d × độ dài đoạn trái vào tổng con trái.
3. Cộng d vào lazy của con trái.
4. Làm tương tự với con phải.
5. Đặt lazy của node cha về 0.

Sau đó hai con đã phản ánh đầy đủ phần cập nhật trước đây. Ta có thể tiếp tục cập nhật một nhánh mà không làm mất ảnh hưởng của các lần cộng cũ.

## 6. Cài đặt cây đoạn động trong Python

### 6.1. Nút và lớp DynamicSegmentTree

Cài đặt dưới đây dùng miền số nguyên cố định [lo, hi), giá trị ban đầu bằng 0 và hỗ trợ range add/range sum.

~~~python
class _Node:
    __slots__ = ("total", "lazy", "left", "right")

    def __init__(self):
        self.total = 0
        self.lazy = 0
        self.left = None
        self.right = None


class DynamicSegmentTree:
    def __init__(self, lo, hi):
        if not isinstance(lo, int) or not isinstance(hi, int):
            raise TypeError("lo và hi phải là số nguyên")
        if lo >= hi:
            raise ValueError("miền phải thỏa lo < hi")

        self.lo = lo
        self.hi = hi
        self.root = None

    @staticmethod
    def _sum(node):
        return node.total if node is not None else 0

    @staticmethod
    def _apply(node, seg_lo, seg_hi, delta):
        node.total += delta * (seg_hi - seg_lo)
        node.lazy += delta

    def _push(self, node, seg_lo, seg_hi):
        if node.lazy == 0 or seg_hi - seg_lo == 1:
            return

        mid = (seg_lo + seg_hi) // 2

        if node.left is None:
            node.left = _Node()
        if node.right is None:
            node.right = _Node()

        self._apply(node.left, seg_lo, mid, node.lazy)
        self._apply(node.right, mid, seg_hi, node.lazy)

        node.lazy = 0

    def range_add(self, left, right, delta):
        self._check_range(left, right)

        if left == right or delta == 0:
            return

        self.root = self._range_add(
            self.root, self.lo, self.hi, left, right, delta
        )

    def _range_add(self, node, seg_lo, seg_hi, ql, qr, delta):
        if qr <= seg_lo or seg_hi <= ql:
            return node

        if node is None:
            node = _Node()

        if ql <= seg_lo and seg_hi <= qr:
            self._apply(node, seg_lo, seg_hi, delta)
            return node

        self._push(node, seg_lo, seg_hi)

        mid = (seg_lo + seg_hi) // 2

        node.left = self._range_add(
            node.left, seg_lo, mid, ql, qr, delta
        )
        node.right = self._range_add(
            node.right, mid, seg_hi, ql, qr, delta
        )

        node.total = self._sum(node.left) + self._sum(node.right)
        return node

    def range_sum(self, left, right):
        self._check_range(left, right)

        if left == right:
            return 0

        return self._range_sum(
            self.root, self.lo, self.hi, left, right, 0
        )

    def _range_sum(self, node, seg_lo, seg_hi, ql, qr, carry):
        overlap_lo = max(seg_lo, ql)
        overlap_hi = min(seg_hi, qr)

        if overlap_lo >= overlap_hi:
            return 0

        if node is None:
            # Nhánh chưa cấp phát nhận lazy từ tổ tiên,
            # nên mỗi vị trí có giá trị carry.
            return carry * (overlap_hi - overlap_lo)

        if ql <= seg_lo and seg_hi <= qr:
            # node.total đã gồm lazy của chính node,
            # carry chỉ chứa lazy chưa đẩy từ tổ tiên.
            return node.total + carry * (seg_hi - seg_lo)

        carry += node.lazy
        mid = (seg_lo + seg_hi) // 2

        return (
            self._range_sum(
                node.left, seg_lo, mid, ql, qr, carry
            )
            + self._range_sum(
                node.right, mid, seg_hi, ql, qr, carry
            )
        )

    def point_add(self, index, delta):
        self._check_range(index, index + 1)
        self.range_add(index, index + 1, delta)

    def point_value(self, index):
        self._check_range(index, index + 1)
        return self.range_sum(index, index + 1)

    def point_set(self, index, value):
        self._check_range(index, index + 1)
        old_value = self.point_value(index)
        self.point_add(index, value - old_value)

    def _check_range(self, left, right):
        if not isinstance(left, int) or not isinstance(right, int):
            raise TypeError("biên truy vấn phải là số nguyên")
        if not self.lo <= left <= right <= self.hi:
            raise IndexError("đoạn phải nằm trong miền [lo, hi)")
~~~

### 6.2. Vì sao truy vấn không cần tạo nút?

Trong _range_sum, nếu node là None, thuật toán trả:

\[
carry\times\text{độ dài phần giao}.
\]

carry là tổng các lazy tag từ những tổ tiên chưa đẩy xuống. Vì nhánh chưa cấp phát không có cập nhật riêng, mọi vị trí trong nhánh có cùng giá trị mặc định cộng với carry.

Truy vấn chỉ đọc cây. Nó không gọi _push, không tạo node và không thay đổi lazy tag. Điều này giúp số nút không tăng chỉ vì có nhiều truy vấn trên các vùng chưa từng cập nhật.

Ví dụ, sau khi cộng 2 lên toàn miền, root giữ lazy = 2 nhưng hai con vẫn có thể chưa tồn tại. Truy vấn nửa trái sẽ trả 2 nhân với độ dài nửa trái; nó không cần tạo con trái.

~~~python
lazy_tree = DynamicSegmentTree(0, 16)
lazy_tree.range_add(0, 16, 2)

assert lazy_tree.root.left is None
assert lazy_tree.range_sum(0, 8) == 16
assert lazy_tree.root.left is None
~~~

### 6.3. Ví dụ trên miền một tỷ chỉ số

~~~python
tree = DynamicSegmentTree(0, 1_000_000_000)

tree.range_add(10, 20, 3)
tree.range_add(15, 25, 2)

assert tree.range_sum(10, 25) == 50
assert tree.range_sum(15, 20) == 25
assert tree.range_sum(0, 10) == 0

tree.point_set(17, 1)

assert tree.point_value(17) == 1
assert tree.range_sum(10, 25) == 46
assert tree.range_sum(0, 1_000_000_000) == 46
~~~

Giải thích:

- Lần đầu cộng 3 vào 10 vị trí, tổng tăng 30.
- Lần sau cộng 2 vào 10 vị trí, tổng tăng thêm 20.
- Đoạn [15,20) nhận cả hai lần cộng, mỗi vị trí có giá trị 5, tổng là 25.
- point_set(17, 1) đổi vị trí 17 từ 5 thành 1, tổng toàn miền giảm 4 còn 46.

Mặc dù miền có một tỷ vị trí, các thao tác chỉ tạo những nút cần thiết trên các nhánh liên quan tới hai đoạn cập nhật.

### 6.4. Cập nhật điểm và gán điểm

- point_add(x, delta) tương đương range_add(x, x+1, delta).
- point_value(x) tương đương truy vấn tổng [x,x+1).
- point_set(x, value) đọc giá trị cũ rồi cộng phần chênh lệch.

point_set dùng hai thao tác O(log U), nên vẫn là O(log U).

## 7. Bất biến và tính đúng đắn

### 7.1. Bất biến tổng của node

Với node quản lý đoạn [a,b), total luôn bằng tổng giá trị logic của mọi vị trí trong đoạn đó, bao gồm cả các cập nhật đã lưu trong lazy. Khi lazy chưa được đẩy xuống, bất biến là:

\[
node.total=sum(left)+sum(right)+node.lazy\cdot(b-a),
\]

trong đó một con chưa cấp phát đóng góp 0 vào hai tổng con. Sau khi push lazy, các con nhận phần cộng còn chờ, lazy của cha bằng 0 và tổng hai con bằng tổng cha.

### 7.2. Bất biến lazy

lazy = d nghĩa là mọi vị trí trong đoạn node quản lý đã nhận thêm d, nhưng các nút con chưa nhận phần cộng đó.

Khi đẩy lazy, mỗi con nhận cùng d. Vì tổng con tăng theo độ dài đoạn con, tổng tăng của hai con cộng lại đúng bằng:

\[
d\cdot(mid-a)+d\cdot(b-mid)=d\cdot(b-a).
\]

Do đó việc push giữ nguyên tổng logic của node.

### 7.3. Bất biến của nhánh chưa cấp phát

Nếu một nhánh là None, nhánh đó chưa có cập nhật riêng. Mọi ảnh hưởng từ tổ tiên được truyền dưới dạng carry.

Vì vậy, trên phần giao có độ dài t, tổng của nhánh thiếu là:

\[
carry\cdot t.
\]

Đây là lý do truy vấn có thể trả kết quả chính xác mà không cần tạo node.

### 7.4. Cập nhật một phần đoạn

Khi cập nhật chỉ phủ một phần node:

1. Push lazy của node xuống con nếu cần.
2. Cập nhật đệ quy những con giao với đoạn truy vấn.
3. Tính lại tổng node bằng tổng hai con.

Nhờ bất biến tổng và lazy, mọi cập nhật giữ đúng kết quả cho các truy vấn tiếp theo.

## 8. Độ phức tạp

Gọi U = hi−lo là số vị trí nguyên trong miền, Q là số thao tác cập nhật và H = O(log U) là chiều cao cây.

### 8.1. Thời gian

| Thao tác | Độ phức tạp |
| --- | --- |
| Khởi tạo | O(1) |
| Cập nhật đoạn cộng | O(log U) |
| Truy vấn tổng đoạn | O(log U) |
| Cập nhật điểm | O(log U) |
| Đọc một điểm | O(log U) |
| Gán một điểm | O(log U) |

Mỗi thao tác đi qua một số nút tỷ lệ với chiều cao cây. Cập nhật đoạn với lazy propagation chỉ thăm các nút biên và những nút phủ hoàn toàn; số nút được thăm là O(log U).

### 8.2. Bộ nhớ

Mỗi lần cập nhật chỉ cần tạo các nút trên những nhánh được chạm. Với Q cập nhật, cận trên thường dùng là:

\[
O(Q(1+\log U)).
\]

Số nút cũng không thể vượt quá số nút của cây đầy đủ trên U lá, có bậc O(U). Có thể mô tả cận tổng quát là:

\[
O(\min(U,Q(1+\log U)))
\]

cho chuỗi Q cập nhật đoạn trong mô hình này, bỏ qua hằng số và overhead object.

Nếu nhiều cập nhật lặp lại cùng vùng, các nút cũ được tái sử dụng nên số nút thực tế có thể nhỏ hơn nhiều. Truy vấn không cấp phát nút.

### 8.3. So với cây đoạn cấp phát đầy đủ

Cây đoạn đầy đủ cần O(U) nút ngay từ đầu. Cây đoạn động chỉ dùng bộ nhớ theo các vùng đã được chạm.

Khi dữ liệu dày hoặc phần lớn miền được cập nhật, cây động có thể dần tiến gần kích thước O(U) và không còn lợi thế bộ nhớ. Khi đó một mảng hoặc cây đoạn cấp phát đầy đủ có thể đơn giản và nhanh hơn.

## 9. So sánh với nén tọa độ

### 9.1. Nén tọa độ là gì?

Nếu biết trước tất cả tọa độ sẽ xuất hiện, ta có thể sắp xếp các tọa độ phân biệt và ánh xạ chúng thành chỉ số 0,1,2,...

Ví dụ:

~~~text
Tọa độ gốc:  [10, 1000, 1000000000]
Chỉ số nén:  [ 0,    1,          2]
~~~

Khi chỉ cần lưu giá trị tại các tọa độ đã biết, nén tọa độ biến miền rất lớn thành miền nhỏ có kích thước bằng số tọa độ phân biệt.

### 9.2. Khi nào nén tọa độ tốt hơn?

- Biết trước tất cả điểm cập nhật và truy vấn.
- Số tọa độ phân biệt nhỏ.
- Muốn dùng segment tree/Fenwick tree thông thường.
- Cần giảm chiều sâu hoặc giảm overhead cấp phát node.

Nếu có K tọa độ phân biệt và K nhỏ, cây đoạn trên miền nén dùng O(K) bộ nhớ, có thể đơn giản hơn cây đoạn động trên U rất lớn.

### 9.3. Cẩn thận với độ dài thực của đoạn

Nén tọa độ giữ thứ tự nhưng không giữ khoảng cách giữa các tọa độ.

Ví dụ:

~~~text
Tọa độ:  [10, 1000, 1000000000]
Chỉ số:  [ 0,    1,          2]
~~~

Khoảng cách giữa 10 và 1000 không bằng khoảng cách giữa 1000 và 1.000.000.000. Nếu bài toán cộng một giá trị lên **mọi số nguyên trong một khoảng** rồi hỏi tổng theo số điểm nguyên, không thể coi mỗi chỉ số nén có trọng số 1.

Cần chia trục thành các đoạn cơ sở giữa những biên đã nén và lưu độ dài thực của mỗi đoạn. Khi cập nhật cộng d trên một đoạn có độ dài L, tổng tăng d×L.

Nén tọa độ đơn giản hơn khi các phần tử được xem như các điểm rời rạc; với cập nhật trên khoảng liên tục hoặc số nguyên có độ dài quan trọng, phải giữ trọng số độ dài.

### 9.4. Cây đoạn động và nén tọa độ

| Tiêu chí | Cây đoạn động | Nén tọa độ + cây đoạn |
| --- | --- | --- |
| Biết trước tọa độ | Không bắt buộc | Thường cần |
| Cập nhật trực tuyến tọa độ mới | Tự nhiên trong miền cố định | Cần xây lại hoặc cấu trúc khác |
| Miền chỉ số | Rất lớn, liên tục | K tọa độ đã biết |
| Bộ nhớ | Theo vùng được chạm | O(K) |
| Khoảng cách thực | Giữ trực tiếp theo miền | Phải lưu độ dài nếu cần |
| Cài đặt | Phức tạp hơn | Thường đơn giản hơn |

## 10. So sánh với Fenwick tree và các cấu trúc khác

### 10.1. Fenwick tree

Fenwick tree thường dùng mảng kích thước U và có O(log U) cho cập nhật điểm/truy vấn tổng tiền tố. Nếu U rất lớn, mảng Fenwick đầy đủ vẫn cần O(U) bộ nhớ.

Có thể xây Fenwick thưa bằng hash map để chỉ lưu các chỉ số nội bộ đã chạm, nhưng việc quản lý chỉ số và miền lớn cần cẩn thận. Với range add/range sum và miền thưa, cây đoạn động là một lựa chọn tổng quát, dễ mở rộng lazy tag hơn.

### 10.2. Segment tree thông thường

Nếu U vừa phải, cây đoạn cấp phát đầy đủ có ưu điểm:

- Mảng liên tục, ít overhead object.
- Truy cập cache tốt.
- Không cần kiểm tra node None.
- Cài đặt và gỡ lỗi đơn giản.

Chỉ nên trả chi phí phức tạp của cây động khi miền lớn hoặc sparse allocation đem lại lợi ích rõ ràng.

### 10.3. Persistent dynamic segment tree

Cây đoạn động trong bài là cấu trúc mutable: cập nhật thay đổi root hiện tại. Một biến thể persistent tạo các nút mới trên đường đi cập nhật và chia sẻ những nhánh không đổi với phiên bản trước.

Persistent dynamic segment tree hữu ích khi cần truy vấn nhiều phiên bản lịch sử, nhưng tốn thêm bộ nhớ theo số nút mới của mỗi phiên bản. Không nên nhầm cấp phát động với persistence: cấp phát động tiết kiệm vùng chưa dùng; persistence giữ lại trạng thái cũ.

## 11. Mở rộng: miền lớn, dữ liệu mặc định và lazy tag

### 11.1. Giá trị mặc định khác 0

Nếu mọi vị trí ban đầu có giá trị c, một nhánh chưa cấp phát không còn có tổng 0. Tổng mặc định của đoạn [a,b) là:

\[
c\cdot(b-a).
\]

Có thể thay hàm tổng của node thiếu bằng tổng mặc định đó, đồng thời điều chỉnh lazy tag theo định nghĩa. Cần giữ nhất quán giữa giá trị nền và phần cập nhật cộng thêm.

### 11.2. Phép toán khác tổng

Cây đoạn động không chỉ dành cho tổng. Mỗi node có thể lưu min, max, gcd hoặc một aggregate khác nếu có phép kết hợp phù hợp.

Tuy nhiên, cách xử lý node thiếu phụ thuộc identity/default của phép toán. Ví dụ:

- Tổng: identity 0.
- Min: thường cần +∞ nếu chưa có giá trị.
- Max: thường cần −∞.
- GCD: identity 0.

Nếu cập nhật đoạn, lazy tag phải có cách tác động đúng lên aggregate. Không thể thay công thức tăng tổng bằng cùng công thức cho mọi phép toán.

### 11.3. Lazy assignment và các loại cập nhật khác

Ngoài range add, có thể hỗ trợ:

- Gán toàn bộ đoạn thành một giá trị.
- Cộng rồi gán theo một thứ tự xác định.
- Các phép biến đổi affine x ↦ ax+b.

Khi có nhiều loại tag, phải xác định quy tắc **hợp thành lazy tag**: tag mới áp dụng trước hay sau tag cũ, và tag kết hợp được biểu diễn bằng công thức nào. Thứ tự sai sẽ tạo lỗi khi push xuống con.

## 12. Những lỗi thường gặp

**Lỗi 1 — Cấp phát toàn bộ cây ngay từ đầu.** Làm mất lợi ích chính của dynamic segment tree trên miền lớn.

**Lỗi 2 — Quên rằng node None vẫn có thể chịu lazy từ tổ tiên.** Trả 0 cho mọi nhánh thiếu sẽ sai sau khi có cập nhật toàn đoạn ở một nút cha.

**Lỗi 3 — Query gọi push và tạo node.** Có thể đúng về kết quả nhưng làm truy vấn thay đổi bộ nhớ; nếu muốn query read-only, mang lazy của tổ tiên bằng biến carry.

**Lỗi 4 — Push lazy nhưng không cập nhật tổng hai con theo độ dài đoạn.** Mỗi con phải tăng delta × chiều dài đoạn con.

**Lỗi 5 — Quên xóa lazy ở cha sau khi push.** Nếu không đặt lazy cha về 0, các truy vấn sau có thể cộng cùng một tag hai lần.

**Lỗi 6 — Sau cập nhật một phần không tính lại tổng node.** Tổng cha phải bằng tổng hai con sau khi lazy đã được đẩy.

**Lỗi 7 — Dùng sai miền đóng và nửa mở.** Bài này dùng [lo,hi), nên chỉ số lớn nhất là hi−1 và độ dài đoạn là hi−lo.

**Lỗi 8 — Chia miền sai midpoint.** Dùng midpoint nằm giữa hai nửa và đảm bảo miền con giảm độ rộng; không để đệ quy lặp lại cùng đoạn.

**Lỗi 9 — Dùng None vừa biểu thị vùng chưa cấp phát vừa biểu thị giá trị hợp lệ.** Node thiếu là trạng thái cấu trúc, không phải một giá trị dữ liệu; cần định nghĩa rõ giá trị mặc định.

**Lỗi 10 — Cho rằng nén tọa độ luôn giữ độ dài.** Nén thứ tự không giữ khoảng cách; cập nhật trên đoạn cần độ dài thực phải lưu trọng số độ dài.

**Lỗi 11 — Chọn cây động dù miền nhỏ.** Cây đầy đủ có thể nhanh và tiết kiệm overhead hơn khi U vừa phải.

**Lỗi 12 — Quên giới hạn miền.** Mọi cập nhật và truy vấn phải nằm trong [lo,hi); chỉ số ngoài miền cần bị từ chối hoặc xử lý theo chính sách rõ ràng.

**Lỗi 13 — Nghĩ persistent và dynamic là một khái niệm.** Dynamic nói về cấp phát nút theo nhu cầu; persistent nói về giữ nhiều phiên bản.

**Lỗi 14 — Không kiểm thử cập nhật toàn đoạn rồi truy vấn một phần.** Đây là trường hợp dễ phát hiện lỗi truyền lazy qua nhánh chưa cấp phát.

## 13. Bài tập vận dụng có đáp án

Dùng cây đoạn động trên miền [0, 16), ban đầu mọi giá trị bằng 0.

### Bài 1 — Miền chỉ số

Những chỉ số nguyên nào hợp lệ trong [0,16)?

**Đáp án:** Từ 0 đến 15.

### Bài 2 — Cập nhật điểm

Gọi point_add(5, 7). Giá trị tại chỉ số 5 là bao nhiêu?

**Đáp án:** 7.

### Bài 3 — Truy vấn đoạn

Sau cập nhật trên, range_sum(0, 8) trả về bao nhiêu?

**Đáp án:** 7.

### Bài 4 — Cập nhật đoạn

Gọi range_add(4, 10, 3). Tổng trên [4,10) tăng bao nhiêu?

**Đáp án:** 6 vị trí × 3 = 18.

### Bài 5 — Hai cập nhật chồng lấp

Sau Bài 2 và Bài 4, giá trị tại chỉ số 5 là bao nhiêu?

**Đáp án:** 10, vì nhận 7 từ cập nhật điểm và thêm 3 từ cập nhật đoạn.

### Bài 6 — Tổng đoạn

Sau hai cập nhật trên, range_sum(4,10) bằng bao nhiêu?

**Đáp án:** 25: sáu vị trí nhận 3, riêng vị trí 5 nhận thêm 7.

### Bài 7 — Nhánh chưa cấp phát

Nếu root có lazy = 2 trên toàn [0,16) nhưng con trái chưa được tạo, tổng logic của [0,8) là bao nhiêu?

**Đáp án:** 2 × 8 = 16. Nhánh thiếu vẫn nhận lazy từ tổ tiên.

### Bài 8 — Query có tạo node không?

Trong cài đặt của bài, gọi range_sum trên vùng chưa cập nhật có tạo node mới không?

**Đáp án:** Không. Hàm query truyền carry và trả tổng của nhánh None trực tiếp.

### Bài 9 — Độ sâu

Miền có U = 1.024 vị trí. Chiều cao cây có bậc bao nhiêu?

**Đáp án:** O(log₂ 1.024) = O(10), tức khoảng 10 lần chia đôi từ root tới lá.

### Bài 10 — Bộ nhớ

Nếu có Q điểm cập nhật khác nhau, cận bộ nhớ thường dùng là gì?

**Đáp án:** O(Q log U) nút, đồng thời không vượt quá O(U) nút của cây đầy đủ.

### Bài 11 — Nén tọa độ

Có ba tọa độ 10, 1000, 1.000.000.000. Sau nén, khoảng cách giữa các chỉ số liên tiếp có bằng nhau không?

**Đáp án:** Không. Nén giữ thứ tự, không giữ khoảng cách thực.

### Bài 12 — Chọn cấu trúc

Nếu biết trước toàn bộ K tọa độ và K rất nhỏ, lựa chọn nào thường đơn giản?

**Đáp án:** Nén tọa độ rồi dùng Fenwick tree hoặc segment tree trên K chỉ số.

### Bài 13 — Persistence

Cây đoạn động mutable trong bài có tự giữ phiên bản trước mỗi cập nhật không?

**Đáp án:** Không. Muốn truy vấn nhiều phiên bản cần persistent segment tree hoặc cơ chế lưu phiên bản riêng.

### Bài 14 — Kiểm thử lazy

Vì sao cần kiểm thử cập nhật toàn miền rồi truy vấn một nửa miền?

**Đáp án:** Để kiểm tra query có mang lazy từ cha qua nhánh con chưa cấp phát chính xác hay không.

## 14. Quy trình chọn cây đoạn động

Trước khi chọn cấu trúc, hãy xác định:

1. **Miền chỉ số U:** Có quá lớn để cấp phát mảng hoặc cây đầy đủ không?
2. **Mức độ thưa:** Có bao nhiêu vị trí hoặc vùng thực sự được cập nhật?
3. **Tính trực tuyến:** Có biết trước mọi tọa độ hay cập nhật mới có thể xuất hiện bất kỳ lúc nào?
4. **Loại thao tác:** Point update, range update, range sum, min/max hay truy vấn khác?
5. **Giá trị mặc định:** Một nhánh chưa cấp phát đại diện cho dữ liệu nào?
6. **Lazy tag:** Cập nhật có thể được áp dụng lên aggregate mà không đi xuống từng lá không?
7. **Độ dài thực:** Nếu dùng nén tọa độ, khoảng cách giữa các tọa độ có ảnh hưởng kết quả không?
8. **Bộ nhớ:** O(Q log U) có nhỏ hơn cấp phát O(U) trong workload dự kiến không?
9. **Phiên bản:** Có cần giữ trạng thái cũ để truy vấn đồng thời không? Nếu có, cân nhắc persistence.
10. **Kiểm thử:** Cập nhật toàn miền, cập nhật một điểm, hai đoạn chồng lấp, truy vấn vùng chưa tạo, miền một phần tử và biên [lo,hi).

Quy tắc thực hành:

- Dùng **cây đoạn động** khi miền liên tục rất lớn, tọa độ có thể đến trực tuyến và chỉ một phần nhỏ vùng được chạm.
- Dùng **nén tọa độ + cây đoạn/Fenwick** khi biết trước tập tọa độ và số tọa độ phân biệt nhỏ.
- Dùng **cây đoạn cấp phát đầy đủ** khi miền vừa phải hoặc phần lớn miền được dùng.
- Dùng **Fenwick tree** cho các bài toán tổng tiền tố/điểm cập nhật đơn giản nếu miền sau nén vừa đủ.
- Dùng **persistent segment tree** khi cần giữ nhiều phiên bản.
- Định nghĩa rõ giá trị mặc định và cách lazy tác động lên đoạn thiếu trước khi thêm phép toán mới.

## 15. Tổng kết

**Cây đoạn động** biểu diễn một miền chỉ số lớn bằng các nút được tạo theo nhu cầu. Mỗi nút quản lý một đoạn; hai con quản lý hai nửa. Các nhánh chưa cấp phát đại diện cho vùng chưa có cập nhật riêng và được diễn giải bằng giá trị mặc định cùng lazy tag từ tổ tiên.

Với ví dụ range add/range sum, một cập nhật đoạn và một truy vấn đoạn đều mất O(log U). Nếu có Q cập nhật, số nút thường ở cỡ O(Q log U), thay vì phải cấp phát O(U) nút ngay từ đầu. Truy vấn có thể giữ nguyên cấu trúc bằng cách truyền lazy của tổ tiên qua biến carry, không cần tạo nút cho nhánh thiếu.

Cây đoạn động phù hợp khi miền lớn, dữ liệu thưa và cập nhật có thể đến trực tuyến. Nếu biết trước các tọa độ, nén tọa độ có thể đơn giản và tiết kiệm hơn; nếu miền nhỏ, cây đoạn đầy đủ thường ít overhead hơn; nếu cần nhiều phiên bản, hãy cân nhắc persistent segment tree.

Hãy nhớ ba điểm: **chỉ cấp phát vùng cần thiết, không bỏ qua lazy của tổ tiên ở nhánh thiếu, và chọn cây động khi lợi ích tiết kiệm bộ nhớ lớn hơn chi phí quản lý node**.
