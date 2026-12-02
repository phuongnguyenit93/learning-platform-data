# Xây cây đoạn, cập nhật điểm và truy vấn đoạn

**Cây đoạn** (*segment tree*) là cấu trúc dữ liệu dạng cây dùng để trả lời các truy vấn trên một đoạn liên tiếp của mảng, đồng thời hỗ trợ cập nhật phần tử. Với một phép kết hợp phù hợp như tổng, min, max hoặc gcd, cây đoạn có thể xây dựng trong O(n), cập nhật một phần tử trong O(log n) và truy vấn một đoạn trong O(log n).

Ý tưởng chính là chia mảng thành các đoạn con. Mỗi nút lưu kết quả tổng hợp của một đoạn; nút cha được tính bằng cách kết hợp kết quả của hai nút con. Khi một phần tử thay đổi, chỉ các nút trên đường từ lá tương ứng về gốc cần được tính lại. Khi truy vấn một đoạn, ta kết hợp các nút con phủ kín đoạn cần hỏi.

Bài này tập trung vào **cập nhật điểm** (*point update*) và **truy vấn đoạn** (*range query*), dùng quy ước đoạn nửa mở [l, r). Ta sẽ xây cây, truy vấn tổng/min, cập nhật một phần tử, chứng minh chi phí, rồi làm rõ điều kiện đại số để cây đoạn dùng được với nhiều phép tổng hợp khác nhau.

Bài thuộc chương **Truy vấn đoạn** của học phần cấu trúc dữ liệu. Cây đoạn là công cụ quan trọng khi cần duy trì thông tin trên mảng có cập nhật, đặc biệt khi truy vấn không chỉ là tổng tiền tố.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Mô tả cây đoạn và ý nghĩa đoạn mà mỗi nút quản lý.
- Xây dựng cây cho mảng có n phần tử, kể cả khi n không phải lũy thừa của 2.
- Cài đặt build, point update và range query.
- Dùng đoạn nửa mở [l, r) để tránh nhầm chỉ số biên.
- Giải thích vai trò của phép kết hợp kết hợp được và phần tử đơn vị.
- Phân tích thời gian O(n), O(log n) và bộ nhớ O(n).
- Xử lý đoạn rỗng, chỉ số không hợp lệ và mảng rỗng.
- Nhận biết khi nào cần lazy propagation cho cập nhật cả đoạn.
- So sánh cây đoạn với Fenwick tree và các cấu trúc truy vấn tĩnh.

## 1. Bài toán truy vấn đoạn

Cho mảng:

~~~text
A = [2, 1, 3, 4, 5, 2, 6, 7]
      0  1  2  3  4  5  6  7
~~~

Ta có thể cần thực hiện xen kẽ các thao tác:

- Tính tổng A[l] + A[l+1] + ... + A[r-1].
- Tìm giá trị nhỏ nhất hoặc lớn nhất trong đoạn.
- Cập nhật A[i] thành một giá trị mới.
- Tiếp tục truy vấn sau nhiều lần cập nhật.

Nếu mỗi truy vấn quét trực tiếp đoạn, một truy vấn có thể tốn O(n). Nếu có q truy vấn và u cập nhật, cách quét lại có thể tốn O(qn + u) hoặc hơn tùy độ dài đoạn.

Cây đoạn tiền xử lý các đoạn con để tái sử dụng kết quả. Nó giúp cả truy vấn và cập nhật điểm có chi phí logarithmic.

### Quy ước đoạn nửa mở

Trong toàn bài, đoạn [l, r) bao gồm l nhưng không bao gồm r:

\[
[l,r)=\{l,l+1,\ldots,r-1\}.
\]

Ví dụ:

- [0, 3) gồm các chỉ số 0, 1, 2.
- [2, 5) gồm các chỉ số 2, 3, 4.
- [4, 4) là đoạn rỗng.
- [0, n) là toàn bộ mảng.

Đoạn nửa mở giúp độ dài luôn bằng r-l và hai đoạn kề nhau [l,m), [m,r) ghép chính xác thành [l,r).

## 2. Cấu trúc cây đoạn

Với mảng có n phần tử, gốc đại diện cho toàn bộ đoạn [0,n). Mỗi nút nội bộ quản lý một đoạn [l,r) và chia thành hai đoạn con:

\[
m=\left\lfloor\frac{l+r}{2}\right\rfloor.
\]

- Con trái quản lý [l,m).
- Con phải quản lý [m,r).

Khi r-l=1, nút là lá và quản lý đúng một phần tử A[l].

Ví dụ với n=8:

~~~text
                         [0,8)
                    /             \
                [0,4)             [4,8)
               /     \           /     \
           [0,2)   [2,4)      [4,6)   [6,8)
           / \      / \       / \      / \
         [0,1)[1,2)[2,3)[3,4)[4,5)[5,6)[6,7)[7,8)
~~~

Mỗi lá tương ứng một vị trí mảng. Mỗi nút cha lưu kết quả kết hợp của hai nút con.

### Cây không phải cây tìm kiếm nhị phân

Cây đoạn chia **chỉ số mảng** thành các đoạn. Nó không sắp xếp giá trị và không có quy tắc “nhỏ bên trái, lớn bên phải” như BST. Giá trị trong các lá có thể bất kỳ và không theo thứ tự.

## 3. Nút lưu gì? Phép kết hợp và phần tử đơn vị

Một cây đoạn không chỉ dành cho tổng. Mỗi nút lưu kết quả tổng hợp của đoạn mà nó quản lý.

Gọi phép kết hợp là \(\oplus\). Nút cha được tính:

\[
tree[node]=tree[left]\oplus tree[right].
\]

Để chia và kết hợp kết quả theo nhiều cách khác nhau, phép toán nên có tính **kết hợp**:

\[
(a\oplus b)\oplus c=a\oplus(b\oplus c).
\]

Ta cũng cần phần tử đơn vị e sao cho:

\[
e\oplus a=a\oplus e=a.
\]

Một tập hợp gồm phép kết hợp và phần tử đơn vị được gọi là **monoid**.

| Truy vấn | Phép kết hợp \(\oplus\) | Phần tử đơn vị |
|---|---|---|
| Tổng | a + b | 0 |
| Min | min(a, b) | +∞ |
| Max | max(a, b) | −∞ |
| GCD | gcd(a, b) | 0 |
| Ghép chuỗi theo thứ tự | a + b | chuỗi rỗng |

Với phép min, +∞ bảo đảm khi một nhánh không giao với truy vấn, kết hợp nhánh đó không làm thay đổi kết quả. Với max dùng −∞.

### Có cần tính giao hoán không?

Không. Phép kết hợp **không nhất thiết giao hoán**. Ghép chuỗi, nhân ma trận hoặc một phép biến đổi có thứ tự có thể dùng được nếu phép toán kết hợp và ta giữ đúng thứ tự trái-phải khi gộp kết quả.

Tính kết hợp cho phép thay đổi cách đặt ngoặc, nhưng không cho phép đảo thứ tự phần tử. Vì vậy khi truy vấn, kết quả đoạn trái phải được kết hợp trước kết quả đoạn phải.

## 4. Cây đoạn biểu diễn tổng

Với truy vấn tổng, mỗi lá lưu giá trị mảng, còn nút cha lưu tổng hai con.

Cho:

~~~text
A = [2, 1, 3, 4]
~~~

Cây có các giá trị:

~~~text
                 10                 [0,4)
              /      \
             3        7
           /  \     /  \
          2    1   3    4
~~~

- Nút [0,2) lưu 2+1=3.
- Nút [2,4) lưu 3+4=7.
- Gốc [0,4) lưu 3+7=10.

Nếu A[2] đổi từ 3 thành 8, chỉ lá [2,3), nút [2,4) và gốc cần cập nhật. Nhánh [0,2) không thay đổi.

## 5. Ba thao tác chính

Một cây đoạn cơ bản có ba thao tác:

1. **Build:** tạo cây từ mảng ban đầu.
2. **Point update:** gán A[i] bằng giá trị mới và cập nhật các nút tổ tiên.
3. **Range query:** kết hợp thông tin các nút phủ chính xác đoạn [l,r).

### Build

Chia đôi đoạn đệ quy tới các lá. Khi lá đã có giá trị, tính ngược lên các nút cha bằng phép kết hợp.

### Point update

Đi từ gốc xuống đúng một lá i. Gán giá trị mới ở lá, sau đó khi quay lên, tính lại mỗi nút cha từ hai con.

### Range query

Với một nút quản lý đoạn [L,R), có ba trường hợp:

- **Không giao:** đoạn nút không giao [l,r); trả về phần tử đơn vị.
- **Phủ hoàn toàn:** đoạn nút nằm trọn trong [l,r); trả về giá trị nút ngay.
- **Giao một phần:** truy vấn hai con rồi kết hợp kết quả trái trước, phải sau.

Ba trường hợp này là cốt lõi của truy vấn cây đoạn.

## 6. Cài đặt cây đoạn tổng quát bằng Python

Lớp sau nhận ba đầu vào:

- `values`: mảng ban đầu.
- `combine`: hàm kết hợp hai kết quả.
- `identity`: phần tử đơn vị của phép kết hợp.

Cây dùng chỉ số nút 1-based trong mảng nội bộ: root ở vị trí 1, con trái ở 2*node và con phải ở 2*node+1. Mảng có kích thước 4n đủ chứa cây đệ quy với n lá; nếu n=0, cấp một ô để biểu diễn cấu trúc rỗng.

~~~python
class SegmentTree:
    def __init__(self, values, combine, identity):
        self.n = len(values)
        self.combine = combine
        self.identity = identity
        self.tree = [identity] * max(1, 4 * self.n)

        if self.n > 0:
            self._build(1, 0, self.n, values)

    def _build(self, node, left, right, values):
        if right - left == 1:
            self.tree[node] = values[left]
            return

        mid = (left + right) // 2
        self._build(node * 2, left, mid, values)
        self._build(node * 2 + 1, mid, right, values)
        self.tree[node] = self.combine(
            self.tree[node * 2],
            self.tree[node * 2 + 1],
        )

    def update(self, index, value):
        if not 0 <= index < self.n:
            raise IndexError("index out of range")

        self._update(1, 0, self.n, index, value)

    def _update(self, node, left, right, index, value):
        if right - left == 1:
            self.tree[node] = value
            return

        mid = (left + right) // 2
        if index < mid:
            self._update(node * 2, left, mid, index, value)
        else:
            self._update(node * 2 + 1, mid, right, index, value)

        self.tree[node] = self.combine(
            self.tree[node * 2],
            self.tree[node * 2 + 1],
        )

    def query(self, ql, qr):
        if not 0 <= ql <= qr <= self.n:
            raise IndexError("invalid query interval")

        if ql == qr:
            return self.identity

        return self._query(1, 0, self.n, ql, qr)

    def _query(self, node, left, right, ql, qr):
        # Không giao nhau.
        if qr <= left or right <= ql:
            return self.identity

        # Nút được phủ hoàn toàn.
        if ql <= left and right <= qr:
            return self.tree[node]

        mid = (left + right) // 2
        result_left = self._query(
            node * 2, left, mid, ql, qr
        )
        result_right = self._query(
            node * 2 + 1, mid, right, ql, qr
        )

        # Giữ thứ tự trái trước, phải sau.
        return self.combine(result_left, result_right)


values = [2, 1, 3, 4, 5, 2, 6, 7]
sum_tree = SegmentTree(values, lambda a, b: a + b, 0)

assert sum_tree.query(0, 8) == 30
assert sum_tree.query(2, 6) == 14
assert sum_tree.query(1, 4) == 8
assert sum_tree.query(4, 4) == 0

sum_tree.update(3, 10)
values[3] = 10
assert sum_tree.query(2, 6) == 20
assert sum_tree.query(0, 8) == 36


min_tree = SegmentTree(
    [7, 2, 9, 4, 1],
    min,
    float("inf"),
)
assert min_tree.query(1, 4) == 2
min_tree.update(1, 8)
assert min_tree.query(0, 3) == 7

empty_tree = SegmentTree([], lambda a, b: a + b, 0)
assert empty_tree.query(0, 0) == 0
~~~

### Vì sao mảng cây có 4n ô?

Cây nhị phân cân bằng có n lá có ít hơn 2n nút nếu biểu diễn bằng node object. Khi lưu bằng chỉ số heap-style trên mảng, các vị trí có thể không liên tục được lấp đầy nếu n không phải lũy thừa của 2. Cấp 4n là cận đơn giản, an toàn và dễ dùng cho cách đệ quy này.

Một cách khác là làm tròn kích thước lên lũy thừa của 2 rồi dùng mảng 2S; phần sau sẽ so sánh. Ở đây 4n là dung lượng cấp phát, không có nghĩa mọi ô đều là một nút có ý nghĩa.

### Tại sao query dùng identity khi không giao?

Một nhánh nằm hoàn toàn ngoài đoạn hỏi không đóng góp phần tử nào. Trả identity giúp công thức kết hợp không cần thêm trường hợp đặc biệt ở cha:

\[
combine(resultLeft,resultRight).
\]

Với tổng, nhánh ngoài trả 0; với min, trả +∞. Đoạn rỗng [l,l) cũng trả identity.

## 7. Truy vấn đoạn diễn ra như thế nào?

Giả sử truy vấn tổng [2,7) trên mảng có 8 phần tử. Cây phân rã đoạn hỏi thành một số đoạn nút phủ kín, chẳng hạn:

~~~text
[2,7) = [2,4) + [4,6) + [6,7)
~~~

Ta không cần đi xuống từng lá. Mỗi đoạn con phủ kín được lấy ngay từ giá trị đã lưu ở nút tương ứng.

Với mỗi nút:

1. Nếu đoạn nút không giao đoạn hỏi, bỏ qua bằng identity.
2. Nếu đoạn nút nằm trọn trong đoạn hỏi, lấy giá trị của nút ngay.
3. Nếu giao một phần, truy vấn hai con và kết hợp kết quả trái trước, phải sau.

Một truy vấn chỉ phải đi sâu dọc các biên trái/phải của đoạn hỏi; các nhánh nằm trọn được gom thành các nút lớn. Vì chiều cao cây O(log n), số nút cần xét là O(log n) theo cận chuẩn.

### Ví dụ tổng

~~~text
A = [2, 1, 3, 4, 5, 2, 6, 7]
Query [2, 7)

Các phần tử: 3 + 4 + 5 + 2 + 6 = 20
~~~

Nếu truy vấn trực tiếp, ta cộng 5 phần tử. Cây đoạn có thể lấy kết quả từ một số nút đã tính trước, và lợi ích rõ hơn khi mảng lớn cùng nhiều truy vấn.

## 8. Cập nhật điểm diễn ra như thế nào?

Giả sử cập nhật A[5] từ 2 thành 9.

1. Bắt đầu tại root [0,n).
2. So sánh chỉ số 5 với điểm giữa để chọn con chứa nó.
3. Lặp lại cho đến lá [5,6).
4. Gán giá trị mới ở lá.
5. Khi quay ngược lên, tính lại mỗi nút cha từ hai con.

~~~text
Trước:
          root
         /    \
       ...    [4,8)
              /   \
           [4,6) [6,8)
            / \
         [4,5)[5,6)  <- đổi lá này

Sau:
- cập nhật lá [5,6)
- tính lại [4,6)
- tính lại [4,8)
- tính lại các tổ tiên tới root
~~~

Chỉ có một đường từ gốc tới lá được cập nhật. Các nhánh khác không thay đổi.

### Gán giá trị hay cộng thêm?

Hàm `update(index, value)` trong mã là **gán** A[index] = value. Nếu muốn tăng thêm delta, ta cần biết giá trị hiện tại hoặc lưu riêng mảng gốc:

~~~python
current = values[index]
delta = 3
new_value = current + delta
sum_tree.update(index, new_value)
values[index] = new_value
~~~

Lớp cây chỉ lưu aggregate trong các nút, không tự cập nhật danh sách `values` mà caller truyền vào. Vì vậy caller phải đồng bộ mảng gốc nếu còn dùng nó để tính delta. Nếu không lưu mảng gốc, vẫn có thể lấy giá trị hiện tại bằng truy vấn đoạn đơn [index,index+1), nhưng đó là thêm một thao tác truy vấn.

## 9. Chứng minh và phân tích độ phức tạp

Gọi n là số phần tử.

### Build: O(n)

Mỗi lá được tạo đúng một lần. Mỗi nút nội bộ kết hợp hai con đúng một lần. Một cây nhị phân đầy đủ với n lá có O(n) nút, vì vậy tổng thời gian build là O(n).

Không phải O(n log n): ta không gọi query riêng cho từng nút; mỗi nút chỉ được tính một lần từ hai con.

### Point update: O(log n)

Cây chia đoạn gần một nửa ở mỗi mức. Chiều cao là O(log n). Một cập nhật đi từ root tới đúng một lá rồi tính lại các nút trên đường về; số nút cần xử lý tỉ lệ với chiều cao.

### Range query: O(log n)

Một đoạn truy vấn liên tục có nhiều nhất hai biên. Ở mỗi mức, chỉ các nút giao một phần với hai biên cần tiếp tục chia; các nút nằm trọn trong đoạn được trả ngay. Vì thế số nút được thăm là O(log n), không phải O(n).

### Bộ nhớ: O(n)

Cây lưu O(n) nút. Mảng 4n trong implementation có kích thước tuyến tính theo n. Đệ quy build/update/query dùng stack sâu O(log n).

| Thao tác | Độ phức tạp |
|---|---:|
| Build | O(n) |
| Query [l,r) | O(log n) |
| Point assignment update | O(log n) |
| Đọc kết quả toàn đoạn | O(1) tại root |
| Bộ nhớ cây | O(n) |

Các cận trên giả định mỗi lần gọi `combine` tốn O(1). Nếu phép kết hợp có chi phí T_combine, thời gian build là O(n·T_combine), còn query/update là O(log n·T_combine).

## 10. Chọn phép kết hợp cho từng bài toán

Cùng một cấu trúc cây có thể phục vụ nhiều kiểu truy vấn bằng cách thay `combine` và `identity`.

~~~python
# Tổng đoạn
sum_tree = SegmentTree([4, 1, 7], lambda a, b: a + b, 0)

# Giá trị nhỏ nhất
min_tree = SegmentTree([4, 1, 7], min, float("inf"))

# Giá trị lớn nhất
max_tree = SegmentTree([4, 1, 7], max, float("-inf"))

# Ước chung lớn nhất
from math import gcd
gcd_tree = SegmentTree([12, 18, 30], gcd, 0)
~~~

Phép kết hợp phải nhất quán với phần tử đơn vị. Ví dụ, dùng min nhưng đặt identity=0 là sai nếu mảng có số dương: truy vấn một đoạn có thể trả 0 dù không có phần tử nào bằng 0.

### Phép kết hợp không giao hoán vẫn dùng được

Ví dụ ghép chuỗi theo đúng thứ tự:

~~~python
text_tree = SegmentTree(
    list("abcde"),
    lambda left, right: left + right,
    "",
)
assert text_tree.query(1, 4) == "bcd"
~~~

Không được kết hợp đoạn phải trước đoạn trái. Với tổng hoặc min, lỗi đảo thứ tự có thể khó nhận ra vì các phép toán này giao hoán; với ghép chuỗi hoặc nhân ma trận, kết quả sẽ khác.

### Không phải phép toán nào cũng dùng được

Nếu phép toán không kết hợp, việc gom các đoạn theo hình dạng cây có thể cho kết quả khác với phép tính tuần tự trên mảng. Segment tree chuẩn cần một phép kết hợp có tính associative và một identity phù hợp.

## 11. Mảng có kích thước không phải lũy thừa của 2

Không cần đệm mảng đầu vào thành lũy thừa của 2 trong implementation đệ quy ở phần 6. Gốc quản lý [0,n), rồi chia tại mid=floor((l+r)/2) cho đến khi mỗi đoạn còn một phần tử.

Ví dụ n=5:

~~~text
                 [0,5)
               /       \
           [0,2)       [2,5)
           /  \        /    \
        [0,1)[1,2)  [2,3)  [3,5)
                            /  \
                         [3,4)[4,5)
~~~

Các lá vẫn đại diện đúng các chỉ số 0 tới 4. Cây có thể không hoàn toàn cân bằng theo số nút ở từng nhánh, nhưng chiều cao vẫn O(log n) vì mỗi lần chia kích thước đoạn gần một nửa.

### Cách iterative với lũy thừa hai

Một implementation khác chọn S là lũy thừa hai nhỏ nhất không nhỏ hơn n, đặt các phần tử ở các lá từ S tới S+n-1, rồi tính ngược các nút cha. Các lá còn lại được đệm bằng identity. Cách này thuận tiện cho cây mảng iterative, nhưng có thể cấp tới gần 2S ô; nó không thay đổi bản chất phép kết hợp.

## 12. Segment tree và Fenwick tree

**Fenwick tree** (*Binary Indexed Tree*) cũng hỗ trợ cập nhật điểm và truy vấn tổng tiền tố trong O(log n). Với tổng đoạn, ta lấy prefix(r) − prefix(l).

| Tiêu chí | Segment tree | Fenwick tree |
|---|---|---|
| Point update | O(log n) | O(log n) |
| Range sum | O(log n) trực tiếp | O(log n) qua hai prefix sum |
| Range min/max | Hỗ trợ trực tiếp với phép kết hợp phù hợp và identity | Không hỗ trợ tổng quát như segment tree; có các biến thể với điều kiện riêng |
| Phép kết hợp | Monoid, kể cả không giao hoán nếu giữ thứ tự | Cách dùng phổ biến dựa trên phép cộng/nhóm và các biến thể |
| Bộ nhớ | Thường O(4n) trong bản đệ quy | O(n) |
| Cài đặt | Linh hoạt hơn, nhiều trường hợp biên | Thường ngắn gọn hơn cho prefix sum |

Nếu bài toán chỉ cần cộng điểm và hỏi tổng đoạn, Fenwick tree thường nhỏ gọn. Nếu cần min/max, gcd, ghép chuỗi hoặc một phép kết hợp tổng quát, segment tree linh hoạt hơn.

Không nên kết luận segment tree luôn tốt hơn: nó có nhiều nút và thao tác phức tạp hơn. Hãy chọn cấu trúc theo đúng loại truy vấn.

## 13. Cập nhật điểm khác cập nhật đoạn

Implementation trong bài chỉ hỗ trợ gán một phần tử A[i]. Nếu cần cộng delta vào mọi phần tử trong [l,r), việc cập nhật từng lá sẽ tốn O((r-l)log n) với cách gọi update lặp lại.

Để hỗ trợ cập nhật đoạn hiệu quả, thường cần **lazy propagation**: lưu cập nhật đang chờ ở nút cha và đẩy xuống con khi cần. Đây là một kỹ thuật bổ sung, cần định nghĩa rõ cách cập nhật và cách biến đổi kết quả nút.

Ví dụ với range add và range sum, khi cộng delta cho toàn bộ đoạn của một nút có độ dài len, tổng nút tăng delta*len. Một lazy tag lưu delta chưa đẩy xuống con. Khi truy vấn hoặc cập nhật đi sâu, tag được truyền cho hai con trước khi xử lý tiếp.

Lazy propagation không tự động áp dụng cho mọi phép toán; phải suy ra được cách một cập nhật đoạn biến đổi aggregate của nút.

## 14. Ứng dụng thực tế

Cây đoạn phù hợp khi dữ liệu là một dãy có thứ tự và cần truy vấn các đoạn liên tục:

- Tổng doanh thu trong khoảng ngày, đồng thời có điều chỉnh số liệu từng ngày.
- Min/max nhiệt độ hoặc giá trong một cửa sổ chỉ số.
- Tổng số sự kiện, số lượng hoặc điểm số trên một đoạn.
- GCD của các giá trị trong đoạn.
- Truy vấn thống kê trên một mảng sau nhiều cập nhật điểm.
- Duy trì các phép tổng hợp có thứ tự như ghép chuỗi hoặc nhân ma trận.

Nếu dữ liệu thay đổi kích thước liên tục, cần thêm cơ chế mở rộng hoặc cấu trúc khác. Cây đoạn trong bài giả định số vị trí n cố định sau khi build.

## 15. Các lỗi thường gặp

1. **Nhầm cây đoạn với BST:** cây đoạn chia khoảng chỉ số, không sắp xếp giá trị.
2. **Dùng lẫn đoạn đóng và đoạn nửa mở:** phải nhất quán [l,r) ở build/query/update.
3. **Cho rằng r được bao gồm:** query(l,r) không đọc A[r].
4. **Chia đoạn sai:** con trái là [l,mid), con phải là [mid,r); không để hai con chồng lấn hoặc bỏ sót phần tử.
5. **Quên trường hợp lá:** khi r-l=1 phải dừng đệ quy.
6. **Cập nhật lá nhưng không tính lại tổ tiên:** kết quả các nút cha sẽ cũ.
7. **Kết hợp nhánh sai thứ tự:** với phép toán không giao hoán, phải combine trái trước phải.
8. **Chọn identity sai:** identity không đúng có thể làm truy vấn đoạn rỗng hoặc nhánh ngoài trả kết quả sai.
9. **Dùng phép toán không kết hợp:** segment tree không bảo đảm kết quả bằng phép tính tuần tự.
10. **Dùng 0 làm identity cho min:** 0 không phải identity của min trên số thực; dùng +∞.
11. **Quên kiểm tra biên:** index phải thuộc [0,n), query phải thỏa 0≤l≤r≤n.
12. **Không xử lý mảng rỗng:** không được gọi build đệ quy trên [0,0); đoạn rỗng trả identity.
13. **Nghĩ mọi truy vấn đều O(1):** chỉ truy vấn toàn đoạn ở root mới đọc O(1); đoạn bất kỳ là O(log n).
14. **Nghĩ range update đã được hỗ trợ:** cập nhật nhiều điểm lặp lại không tương đương lazy propagation.
15. **Không phân biệt assignment và increment:** update(index,value) trong ví dụ là gán giá trị mới.
16. **Cho rằng n phải là lũy thừa của 2:** cách đệ quy xử lý trực tiếp mọi n dương.
17. **Cấp phát quá ít ô cho mảng cây:** cách đánh chỉ số heap-style đệ quy dùng 4n để an toàn.
18. **Nhầm dist hoặc aggregate với dữ liệu gốc:** cây lưu kết quả đoạn; nếu cần increment, phải biết giá trị hiện tại hoặc lưu mảng riêng.

## 16. Bài tập tự kiểm tra

Cho mảng:

~~~text
A = [5, 2, 8, 6, 1, 4]
      0  1  2  3  4  5
~~~

**Câu 1.** Với quy ước [l,r), tổng đoạn [1,4) bằng bao nhiêu?

**Câu 2.** Min của đoạn [2,6) bằng bao nhiêu?

**Câu 3.** Sau khi gán A[3]=10, tổng đoạn [1,5) là bao nhiêu?

**Câu 4.** Với n=6, gốc của cây đệ quy quản lý đoạn nào? Các lá đại diện cho những đoạn nào?

**Câu 5.** Vì sao build có thời gian O(n), không phải O(n log n)?

**Câu 6.** Vì sao point update chỉ cần tính lại O(log n) nút?

**Câu 7.** Một query [2,2) nên trả về gì với cây tổng và cây min?

**Câu 8.** Identity của max và gcd lần lượt là gì?

**Câu 9.** Phép ghép chuỗi có thể dùng trong segment tree không? Vì sao query phải kết hợp trái trước phải?

**Câu 10.** Nếu dùng min với identity=0 cho mảng toàn số dương, lỗi gì có thể xảy ra?

**Câu 11.** Segment tree chuẩn trong bài có hỗ trợ cộng delta cho cả đoạn [l,r) trong O(log n) không? Cần kỹ thuật gì?

**Câu 12.** Khi nào Fenwick tree có thể là lựa chọn gọn hơn segment tree?

### Gợi ý đáp án

1. [1,4) gồm A[1], A[2], A[3]: 2+8+6 = **16**.
2. [2,6) gồm 8, 6, 1, 4; min là **1**.
3. Sau update, đoạn [1,5) là 2+8+10+1 = **21**.
4. Root quản lý [0,6); các lá lần lượt là [0,1), [1,2), ..., [5,6).
5. Mỗi lá và mỗi nút nội bộ được tạo/tính đúng một lần; tổng số nút là O(n).
6. Một chỉ số thuộc đúng một đường từ root tới lá; chiều cao cây O(log n).
7. Identity: cây tổng trả 0; cây min trả +∞.
8. Identity của max là −∞; identity của gcd là 0 vì gcd(a,0)=|a|.
9. Có, vì phép ghép chuỗi kết hợp được và chuỗi rỗng là identity. Giữ thứ tự trái-phải để chuỗi kết quả không bị đảo.
10. Nhánh không giao trả 0; min(0,x)=0 nên query có thể trả 0 dù không có phần tử 0.
11. Không. Cần lazy propagation và metadata phù hợp với phép cập nhật đoạn.
12. Khi chủ yếu cần point add và prefix/range sum; Fenwick tree thường ít bộ nhớ và cài đặt ngắn hơn.

## Ghi nhớ

Cây đoạn lưu aggregate của các đoạn con. Với mảng n phần tử, build mất O(n), point assignment update mất O(log n), range query [l,r) mất O(log n), bộ nhớ O(n). Gốc quản lý [0,n), nút nội bộ chia thành [l,mid) và [mid,r), lá quản lý một phần tử.

Một cây đoạn tổng quát cần phép kết hợp có tính associative và identity phù hợp. Khi query, nhánh không giao trả identity, nhánh phủ hoàn toàn trả giá trị nút, nhánh giao một phần kết hợp kết quả trái trước phải. Điều này cho phép dùng tổng, min, max, gcd và cả phép kết hợp không giao hoán.

Implementation này hỗ trợ cập nhật điểm. Cập nhật cả đoạn cần lazy propagation. Fenwick tree thường gọn hơn nếu chỉ cần tổng tiền tố/tổng đoạn, còn segment tree phù hợp khi cần nhiều phép tổng hợp và truy vấn đoạn linh hoạt.
