# So sánh mảng tiền tố, bảng thưa, Fenwick và cây đoạn

Không có một cấu trúc truy vấn đoạn tốt nhất cho mọi bài toán. **Mảng tiền tố** trả lời tổng đoạn tĩnh trong O(1), **bảng thưa** trả lời min/max đoạn tĩnh trong O(1), **Fenwick Tree** cân bằng cập nhật điểm với truy vấn tổng trong O(log n), còn **cây đoạn** hỗ trợ nhiều phép gộp và cập nhật linh hoạt trong O(log n). Muốn chọn đúng, trước hết phải xác định dữ liệu có thay đổi không, phép truy vấn có tính chất gì và thao tác nào xuất hiện thường xuyên.

Bài thuộc chương **Truy vấn đoạn** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Ta sẽ xây dựng bốn cấu trúc từ cùng một bài toán, so sánh chi phí xây dựng/truy vấn/cập nhật/bộ nhớ, giải thích vì sao bảng thưa dùng được hai khối chồng lấn cho phép toán idempotent, vì sao Fenwick phù hợp với tổng tiền tố và vì sao segment tree tổng quát hơn. Các ví dụ Python dùng khoảng nửa mở [left, right) và chỉ số mảng 0-based để tránh nhầm lẫn.

## 1. Bài toán truy vấn đoạn

Cho mảng:

~~~text
A = [4, 2, 7, 1, 3, 6, 5]
index 0  1  2  3  4  5  6
~~~

Một truy vấn đoạn hỏi kết quả gộp các phần tử từ left tới trước right. Ví dụ:

- Tổng đoạn [1, 5): 2 + 7 + 1 + 3 = 13.
- Giá trị nhỏ nhất đoạn [1, 5): 1.
- Giá trị lớn nhất đoạn [0, 3): 7.
- GCD đoạn [2, 6): gcd(7, 1, 3, 6) = 1.

Ngoài truy vấn, ứng dụng có thể cập nhật một phần tử:

~~~text
set(3, 9)

A trước: [4, 2, 7, 1, 3, 6, 5]
A sau:   [4, 2, 7, 9, 3, 6, 5]
~~~

Hoặc cập nhật cả một đoạn, chẳng hạn cộng 5 vào mọi phần tử trong [2, 6). Loại cập nhật này làm thay đổi đáng kể cấu trúc phù hợp.

## 2. Bốn câu hỏi trước khi chọn cấu trúc

Hãy xác định bốn điều:

1. **Dữ liệu có thay đổi không?** Nếu mảng bất biến sau khi tiền xử lý, cấu trúc tĩnh thường cho truy vấn nhanh hơn.
2. **Phép gộp là gì?** Tổng, min, max, GCD, phép nối chuỗi, ma trận hay một phép toán kết hợp khác?
3. **Cần cập nhật kiểu nào?** Không cập nhật, cập nhật một điểm, hay cập nhật cả đoạn?
4. **Tần suất thao tác ra sao?** Một lần xây dựng rồi hàng triệu truy vấn khác với hàng triệu cập nhật xen kẽ truy vấn.

Hai bài toán cùng gọi là range query có thể cần hai cấu trúc khác nhau. Ví dụ, min trên mảng tĩnh phù hợp với sparse table; tổng trên mảng thường xuyên cập nhật điểm phù hợp với Fenwick.

## 3. Bảng so sánh tổng quan

Giả sử mảng có n phần tử:

| Cấu trúc | Xây dựng | Truy vấn đoạn | Cập nhật điểm | Bộ nhớ |
| --- | --- | --- | --- | --- |
| Mảng tiền tố (sum) | O(n) | O(1) | O(n) nếu cập nhật rồi dựng lại prefix | O(n) |
| Sparse table (min/max/GCD) | O(n log n) | O(1) | O(n log n) nếu dựng lại toàn bộ | O(n log n) |
| Fenwick (sum) | O(n) | O(log n) | O(log n) | O(n) |
| Segment tree | O(n) | O(log n) | O(log n) | O(n) |

Đây là chi phí cho các phiên bản cơ bản. Segment tree có lazy propagation có thể hỗ trợ một số cập nhật đoạn trong O(log n); sparse table biến thể như disjoint sparse table có thể mở rộng O(1) truy vấn cho phép toán kết hợp không idempotent.

## 4. Mảng tiền tố: truy vấn tổng tĩnh trong O(1)

Với phép cộng, tạo mảng prefix có n + 1 phần tử:

\[
prefix[0]=0,\qquad prefix[i+1]=prefix[i]+A[i].
\]

Khi đó:

\[
sum(left,right)=prefix[right]-prefix[left].
\]

Ví dụ:

~~~text
A      = [4, 2, 7, 1, 3, 6, 5]
prefix = [0, 4, 6, 13, 14, 17, 23, 28]

sum(1, 5) = prefix[5] - prefix[1]
          = 17 - 4
          = 13
~~~

Phần chung A[0:left] bị triệt tiêu khi lấy hiệu hai prefix, chỉ còn tổng đoạn cần hỏi.

## 5. Cài đặt mảng tiền tố

~~~python
class PrefixSums:
    def __init__(self, values):
        self.values = list(values)
        self._rebuild()

    def _rebuild(self):
        self.prefix = [0]
        for value in self.values:
            self.prefix.append(self.prefix[-1] + value)

    def range_sum(self, left, right):
        if not 0 <= left <= right <= len(self.values):
            raise IndexError("Cần 0 <= left <= right <= n")
        return self.prefix[right] - self.prefix[left]

    def set(self, index, value):
        if not 0 <= index < len(self.values):
            raise IndexError("Chỉ số nằm ngoài mảng")
        self.values[index] = value
        self._rebuild()


prefix = PrefixSums([4, 2, 7, 1, 3, 6, 5])
assert prefix.range_sum(1, 5) == 13
assert prefix.range_sum(0, 7) == 28
assert prefix.range_sum(3, 3) == 0

prefix.set(3, 9)
assert prefix.range_sum(1, 5) == 21
~~~

Mỗi truy vấn chỉ đọc hai ô prefix, nên O(1). Nhưng set ở ví dụ phải dựng lại toàn bộ prefix, tốn O(n). Nếu cập nhật A[i] thêm delta mà không dựng lại, mọi prefix có chỉ số lớn hơn i đều cần cộng delta.

**Khi phù hợp:** dữ liệu tĩnh, truy vấn tổng rất nhiều, gần như không có cập nhật.

## 6. Bảng thưa (sparse table): truy vấn min/max tĩnh

Sparse table tiền xử lý kết quả của các đoạn có độ dài là lũy thừa của 2:

\[
st[k][i]=\min(A[i],A[i+1],\ldots,A[i+2^k-1]).
\]

Với min, hàng k lưu min của các đoạn dài 2^k. Hàng 0 chính là từng phần tử:

~~~text
A = [4, 2, 7, 1, 3, 6, 5]

st[0]: [4, 2, 7, 1, 3, 6, 5]
st[1]: [2, 2, 1, 1, 3, 5]
st[2]: [1, 1, 1, 1]
~~~

Ví dụ st[1][2] là min của đoạn bắt đầu tại 2, dài 2: min(7,1) = 1.

Vì có O(log n) mức và tổng số ô O(n log n), sparse table cần O(n log n) thời gian xây dựng và O(n log n) bộ nhớ.

## 7. Vì sao sparse table truy vấn min trong O(1)?

Với đoạn không rỗng [left,right), đặt:

\[
length=right-left,\qquad k=\lfloor\log_2(length)\rfloor.
\]

Ta lấy hai đoạn dài 2^k:

- Đoạn đầu bắt đầu tại left.
- Đoạn cuối kết thúc tại right.

Kết quả min là:

\[
min(st[k][left],\ st[k][right-2^k]).
\]

Hai đoạn có thể chồng lấn. Điều này vẫn đúng với phép min vì:

\[
\min(x,x)=x.
\]

Một phần tử nằm trong phần giao bị lấy min hai lần, nhưng phép min lặp cùng một giá trị không làm đổi kết quả. Tính chất này gọi là **idempotent**.

~~~text
Truy vấn [2, 7), length = 5
k = floor(log2(5)) = 2
2^k = 4

Đoạn đầu: [2, 6)
Đoạn cuối: [3, 7)

       [2-----------6)
          [3-----------7)
          ^ phần giao

min của hai đoạn = min của toàn bộ [2,7)
~~~

Với max và GCD, lập luận chồng lấn tương tự cũng đúng. Với tổng, chồng lấn sẽ đếm phần tử giao hai lần, nên không thể dùng công thức hai khối này trực tiếp.

## 8. Cài đặt sparse table cho truy vấn min

~~~python
class SparseTableMin:
    def __init__(self, values):
        self.n = len(values)
        self.logs = [0] * (self.n + 1)

        for i in range(2, self.n + 1):
            self.logs[i] = self.logs[i // 2] + 1

        self.table = []
        if self.n == 0:
            return

        self.table.append(list(values))
        k = 1
        while (1 << k) <= self.n:
            previous = self.table[k - 1]
            half = 1 << (k - 1)
            width = self.n - (1 << k) + 1
            current = [
                min(previous[i], previous[i + half])
                for i in range(width)
            ]
            self.table.append(current)
            k += 1

    def range_min(self, left, right):
        if not 0 <= left < right <= self.n:
            raise IndexError("Min cần đoạn không rỗng [left, right)")

        length = right - left
        k = self.logs[length]
        width = 1 << k
        return min(
            self.table[k][left],
            self.table[k][right - width],
        )


st = SparseTableMin([4, 2, 7, 1, 3, 6, 5])
assert st.range_min(1, 5) == 1
assert st.range_min(0, 3) == 2
assert st.range_min(4, 7) == 3
~~~

Mảng logs giúp tìm k trong O(1) sau tiền xử lý. Truy vấn chỉ đọc hai ô sparse table rồi gọi min, nên O(1). Phiên bản này không cung cấp cập nhật điểm; nếu giá trị mảng thay đổi, các ô sparse table liên quan có thể phải tính lại ở nhiều mức.

## 9. Idempotent và associative: hai tính chất không giống nhau

Để hiểu giới hạn sparse table, cần phân biệt:

- **Associative (kết hợp):** op(op(a,b),c) = op(a,op(b,c)).
- **Idempotent (lũy đẳng):** op(a,a) = a.

Ví dụ:

| Phép toán | Kết hợp? | Idempotent? |
| --- | --- | --- |
| min | Có | Có |
| max | Có | Có |
| gcd | Có | Có |
| AND bit | Có | Có |
| OR bit | Có | Có |
| sum | Có | Không |
| product | Có | Không (nói chung) |
| nối chuỗi | Có | Không (nói chung) |

Sparse table chồng lấn hai khối để truy vấn O(1) dựa vào tính idempotent. Phép toán không cần giao hoán; tính kết hợp và idempotent là đủ cho công thức hai khối theo đúng thứ tự.

Với phép cộng, sparse table thông thường vẫn có thể trả lời bằng cách phân rã đoạn thành các khối rời nhau, nhưng có thể cần O(log n) khối. Nếu muốn O(1) cho phép toán kết hợp tổng quát trên mảng tĩnh, có thể dùng **disjoint sparse table**, một cấu trúc khác với sparse table chồng lấn chuẩn.

## 10. Fenwick Tree: cập nhật điểm và tổng đoạn

Fenwick Tree (Binary Indexed Tree) chia mảng thành các khối theo bit thấp nhất:

\[
lowbit(i)=i\ \&\ (-i).
\]

Với chỉ số nội bộ 1-based, bit[i] lưu tổng của lowbit(i) phần tử kết thúc tại i. Truy vấn tiền tố đi xuống bằng i -= lowbit(i); cập nhật điểm đi lên bằng i += lowbit(i).

| Thao tác | Chi phí |
| --- | --- |
| Xây dựng tuyến tính | O(n) |
| Cập nhật điểm bằng delta | O(log n) |
| Gán điểm nếu giữ giá trị cũ | O(log n) |
| Tổng tiền tố | O(log n) |
| Tổng đoạn | O(log n) |
| Bộ nhớ | O(n) |

Fenwick rất phù hợp khi phép gộp là tổng (hoặc một phép toán có cấu trúc phù hợp), cập nhật điểm thường xuyên và truy vấn tiền tố/đoạn cần nhanh.

## 11. Cài đặt Fenwick rút gọn

~~~python
class FenwickTree:
    def __init__(self, values):
        self.values = list(values)
        self.n = len(self.values)
        self.bit = [0] + self.values.copy()

        # Xây BIT trong O(n).
        for i in range(1, self.n + 1):
            parent = i + (i & -i)
            if parent <= self.n:
                self.bit[parent] += self.bit[i]

    def add(self, index, delta):
        if not 0 <= index < self.n:
            raise IndexError("Chỉ số nằm ngoài Fenwick Tree")
        self.values[index] += delta
        i = index + 1
        while i <= self.n:
            self.bit[i] += delta
            i += i & -i

    def set(self, index, value):
        if not 0 <= index < self.n:
            raise IndexError("Chỉ số nằm ngoài Fenwick Tree")
        self.add(index, value - self.values[index])

    def prefix_sum(self, end):
        if not 0 <= end <= self.n:
            raise IndexError("end phải nằm trong [0, n]")
        total = 0
        i = end
        while i > 0:
            total += self.bit[i]
            i -= i & -i
        return total

    def range_sum(self, left, right):
        if not 0 <= left <= right <= self.n:
            raise IndexError("Cần 0 <= left <= right <= n")
        return self.prefix_sum(right) - self.prefix_sum(left)


fenwick = FenwickTree([4, 2, 7, 1, 3, 6, 5])
assert fenwick.range_sum(1, 5) == 13
fenwick.add(3, 8)  # A[3]: 1 -> 9
assert fenwick.range_sum(1, 5) == 21
fenwick.set(0, 10)
assert fenwick.prefix_sum(2) == 12
~~~

Fenwick hỗ trợ tổng đoạn bằng hiệu hai prefix. Nó không thể dùng cùng công thức cho min/max vì không có phép trừ tương ứng để loại phần prefix chung.

## 12. Cây đoạn (segment tree): truy vấn và cập nhật tổng quát

**Segment tree** lưu kết quả gộp của các đoạn trong một cây nhị phân. Mỗi nút đại diện một đoạn; hai con đại diện hai nửa của đoạn đó. Nút lá lưu phần tử mảng, nút cha lưu kết quả gộp của hai con.

~~~text
                 sum[0,8)
                /        \
          sum[0,4)       sum[4,8)
           /   \          /   \
       [0,2)  [2,4)    [4,6) [6,8)
         ...    ...      ...   ...
~~~

Một truy vấn đoạn đi qua O(log n) nút biên và lấy nguyên kết quả ở các nút nằm trọn trong đoạn. Một cập nhật điểm đi từ lá lên root, cập nhật O(log n) tổ tiên.

Segment tree hỗ trợ mọi phép gộp **kết hợp** có phần tử đơn vị phù hợp (monoid), chẳng hạn sum, min, max, gcd, AND/OR hoặc nối ma trận/chuỗi theo thứ tự. Tính idempotent không bắt buộc.

## 13. Cài đặt segment tree lặp cho tổng

Phiên bản dưới đây dùng mảng lặp, kích thước lá là lũy thừa hai gần nhất. Hàm truy vấn dùng hai bộ tích lũy để giữ đúng thứ tự phép gộp; với phép cộng, thứ tự không ảnh hưởng nhưng cách viết này cũng phù hợp với phép toán kết hợp không giao hoán.

~~~python
class SegmentTreeSum:
    def __init__(self, values):
        self.n = len(values)
        self.size = 1
        while self.size < self.n:
            self.size *= 2

        self.tree = [0] * (2 * self.size)
        for i, value in enumerate(values):
            self.tree[self.size + i] = value

        for i in range(self.size - 1, 0, -1):
            self.tree[i] = self.tree[2 * i] + self.tree[2 * i + 1]

    def set(self, index, value):
        if not 0 <= index < self.n:
            raise IndexError("Chỉ số nằm ngoài segment tree")

        pos = self.size + index
        self.tree[pos] = value
        pos //= 2

        while pos:
            self.tree[pos] = (
                self.tree[2 * pos] + self.tree[2 * pos + 1]
            )
            pos //= 2

    def range_sum(self, left, right):
        if not 0 <= left <= right <= self.n:
            raise IndexError("Cần 0 <= left <= right <= n")

        left += self.size
        right += self.size
        sum_left = 0
        sum_right = 0

        while left < right:
            if left & 1:
                sum_left += self.tree[left]
                left += 1

            if right & 1:
                right -= 1
                sum_right += self.tree[right]

            left //= 2
            right //= 2

        return sum_left + sum_right


segment = SegmentTreeSum([4, 2, 7, 1, 3, 6, 5])
assert segment.range_sum(1, 5) == 13
segment.set(3, 9)
assert segment.range_sum(1, 5) == 21
assert segment.range_sum(3, 3) == 0
~~~

Với n phần tử, size là lũy thừa hai nhỏ nhất không nhỏ hơn n; do đó size < 2n khi n > 0. Mảng cây có 2·size ô, nên bộ nhớ O(n). Xây cây O(n), truy vấn đoạn và cập nhật điểm O(log n).

## 14. Vì sao segment tree tổng quát hơn Fenwick?

Fenwick khai thác cấu trúc prefix và phép cộng delta để cập nhật một số khối. Segment tree lưu kết quả gộp cho các đoạn phân cấp, nên không cần phép toán có nghịch đảo như phép trừ hai prefix.

Ví dụ:

- Tổng đoạn: cả Fenwick và segment tree đều hỗ trợ O(log n).
- Min đoạn với cập nhật điểm: segment tree hỗ trợ trực tiếp; Fenwick chuẩn không hỗ trợ min đoạn tùy ý bằng hiệu hai prefix.
- GCD đoạn: segment tree hỗ trợ bằng phép gộp gcd; sparse table cũng hỗ trợ O(1) nếu dữ liệu tĩnh.
- Nối ma trận theo thứ tự: segment tree hỗ trợ phép nhân ma trận kết hợp, trong khi Fenwick không phải lựa chọn tự nhiên.

Fenwick thường ngắn và tiết kiệm hệ số bộ nhớ hơn cho tổng; segment tree linh hoạt hơn khi phép gộp hoặc kiểu cập nhật phức tạp.

## 15. Cập nhật đoạn: khi nào cần lazy propagation?

Các cấu trúc cơ bản ở trên chủ yếu nói về cập nhật điểm. Nếu cần cộng một giá trị vào mọi phần tử của đoạn [l,r) rồi truy vấn tổng/min/max, cập nhật từng phần tử sẽ tốn O(r − l).

**Lazy propagation** cho phép segment tree hoãn cập nhật xuống các nút con:

1. Nếu đoạn nút nằm hoàn toàn trong đoạn cập nhật, cập nhật giá trị tổng hợp tại nút và ghi lazy tag.
2. Khi truy vấn hoặc cập nhật đi sâu hơn, đẩy tag xuống hai con.
3. Sau khi xử lý con, gộp kết quả trở lại cha.

Với range add + range sum, một segment tree có lazy propagation hỗ trợ cập nhật đoạn và truy vấn đoạn trong O(log n). Với các phép gộp/cập nhật khác, phải thiết kế cách biến đổi giá trị nút và cách kết hợp lazy tag tương ứng; không phải mọi phép toán đều có thể dùng chung một tag.

Fenwick cũng có biến thể hai BIT để hỗ trợ range add/range sum, nhưng đó là công thức chuyên biệt cho phép cộng. Nếu yêu cầu nhiều kiểu cập nhật đoạn hoặc min/max, lazy segment tree thường dễ mở rộng hơn.

## 16. So sánh theo tính chất đại số

Tính chất của phép toán quyết định cấu trúc có thể khai thác những tối ưu nào:

| Phép gộp | Prefix sum | Sparse table chồng lấn O(1) | Fenwick chuẩn | Segment tree |
| --- | --- | --- | --- | --- |
| Sum | Có, nhờ phép trừ | Không dùng hai khối chồng lấn; có thể O(log n) hoặc disjoint sparse table | Rất phù hợp | Rất phù hợp |
| Min/Max | Không suy ra đoạn bằng hiệu | Rất phù hợp (idempotent) | Chỉ một số biến thể hạn chế | Rất phù hợp |
| GCD | Không suy ra đoạn bằng hiệu | Rất phù hợp (idempotent) | Không tự nhiên cho đoạn tùy ý | Rất phù hợp |
| AND/OR bit | Không suy ra đoạn bằng hiệu | Rất phù hợp (idempotent) | Hạn chế theo kiểu truy vấn/cập nhật | Rất phù hợp |
| Phép kết hợp bất kỳ | Không nhất thiết | Disjoint sparse table có thể hỗ trợ tĩnh O(1) | Phụ thuộc cấu trúc phép toán | Rất phù hợp |

Segment tree tổng quát thường cần phép gộp kết hợp và phần tử đơn vị (identity) để xử lý đoạn rỗng. Ví dụ sum dùng 0, min trên số nguyên có thể dùng +∞, max có thể dùng −∞.

## 17. Cách chọn theo workload

| Workload | Lựa chọn thường tốt |
| --- | --- |
| Mảng không đổi, hỏi tổng rất nhiều | Prefix sum |
| Mảng không đổi, hỏi min/max/GCD rất nhiều | Sparse table |
| Cập nhật điểm và hỏi tổng tiền tố/đoạn | Fenwick |
| Cập nhật điểm và hỏi min/max/GCD/tổng | Segment tree |
| Cập nhật đoạn và hỏi tổng đoạn | Lazy segment tree hoặc hai Fenwick chuyên biệt |
| Phép gộp kết hợp tùy chỉnh | Segment tree |
| Cần O(1) query tĩnh cho phép toán kết hợp không idempotent | Disjoint sparse table |

Ví dụ:

- Báo cáo tổng doanh thu lịch sử đã chốt: prefix sum.
- Hỏi nhiệt độ thấp nhất trong từng khoảng của một bản ghi không thay đổi: sparse table.
- Bảng tần suất thay đổi liên tục và cần đếm số phần tử đến trước một hạng: Fenwick.
- Bảng điểm cập nhật và cần min/max trên mọi đoạn: segment tree.

## 18. Những chi phí thường bị bỏ sót

Độ phức tạp Big-O chưa phải toàn bộ quyết định:

- **Tiền xử lý:** sparse table tốn O(n log n); nếu chỉ có vài truy vấn, chi phí dựng có thể không đáng.
- **Bộ nhớ:** sparse table có O(n log n) ô; segment tree/Fenwick thường O(n).
- **Hệ số hằng:** Fenwick thường có code và bộ nhớ gọn; segment tree có nhiều nút và nhánh hơn.
- **Cache locality:** mảng phẳng của Fenwick/segment tree thường có locality tốt; object tree có thể tốn nhiều pointer.
- **Tần suất cập nhật:** sparse table phù hợp dữ liệu tĩnh; cập nhật làm mất lợi thế vì phải dựng lại.
- **Độ phức tạp triển khai:** prefix sum đơn giản nhất; sparse table cần hiểu tính idempotent; segment tree linh hoạt nhưng dễ sai ở biên và phép gộp.

Nếu n nhỏ, một vòng lặp trực tiếp O(n) đôi khi nhanh và dễ bảo trì hơn một cấu trúc phức tạp. Hãy chọn theo giới hạn dữ liệu và workload thực tế.

## 19. Lỗi thường gặp và cách kiểm tra

| Sai lầm | Hậu quả | Cách tránh |
| --- | --- | --- |
| Dùng prefix sum sau khi dữ liệu thay đổi mà không cập nhật prefix | Trả tổng cũ | Dựng lại hoặc dùng cấu trúc động |
| Nhầm [l,r) với [l,r] | Thừa/thiếu phần tử ở biên | Dùng thống nhất khoảng nửa mở |
| Dùng hai khối sparse table chồng lấn cho sum | Đếm phần giao hai lần | Chỉ dùng mẹo chồng lấn cho phép toán idempotent |
| Dùng sparse table cho dữ liệu cập nhật liên tục | Phải sửa nhiều ô | Chọn Fenwick hoặc segment tree |
| Cho rằng Fenwick hỗ trợ min đoạn như sum | Không có phép trừ hai prefix tương ứng | Dùng sparse table tĩnh hoặc segment tree |
| Gán điểm trong Fenwick mà không tính delta | Cộng nhầm giá trị mới thay vì phần chênh | delta = new − old |
| Gộp hai con segment tree sai thứ tự | Sai với phép toán không giao hoán | Giữ bộ tích lũy trái/phải đúng thứ tự |
| Quên phần tử đơn vị của phép gộp | Sai khi đoạn rỗng hoặc một phía không có nút | Chọn identity phù hợp |
| Dùng lazy tag không tương thích phép gộp | Cập nhật nút sai | Chứng minh cách tag biến đổi kết quả nút |
| Chỉ nhìn O(log n) mà bỏ qua tiền xử lý/bộ nhớ | Chọn cấu trúc quá nặng | So sánh toàn bộ workload |

Các trường hợp nên kiểm thử:

- Mảng rỗng và mảng một phần tử.
- Truy vấn toàn mảng [0,n).
- Truy vấn đoạn rỗng [i,i) (với min cần quy định riêng hoặc từ chối).
- Cập nhật phần tử đầu và cuối.
- Giá trị âm, số 0 và giá trị trùng nhau.
- Nhiều cập nhật liên tiếp trước truy vấn.
- Truy vấn chạm đúng ranh giới khối 2^k của sparse table/Fenwick.

## 20. Quy trình chọn cấu trúc và câu hỏi tự kiểm tra

Khi gặp bài toán truy vấn đoạn:

1. **Liệt kê phép toán:** sum, min, max, GCD hay phép gộp tùy chỉnh?
2. **Xác định tính chất:** phép toán có kết hợp không, có idempotent không, có phần tử đơn vị không?
3. **Xác định cập nhật:** không đổi, cập nhật điểm hay cập nhật đoạn?
4. **Ước lượng workload:** số lần build, query, update và kích thước n.
5. **Chọn cấu trúc tĩnh:** prefix sum cho tổng; sparse table cho min/max/GCD tĩnh.
6. **Chọn cấu trúc động:** Fenwick cho tổng với cập nhật điểm; segment tree cho phép gộp tổng quát và cập nhật linh hoạt.
7. **Chốt quy ước biên:** API dùng [left,right), kiểm tra đoạn rỗng và chỉ số ngoài miền.
8. **So sánh chi phí thực:** thời gian tiền xử lý, O(n) hay O(n log n) bộ nhớ, cache và độ phức tạp mã.
9. **Kiểm thử sau cập nhật:** đối chiếu với cách duyệt mảng trực tiếp trên các đoạn ngẫu nhiên trong bộ kiểm thử của dự án.

### Câu hỏi tự kiểm tra

1. Vì sao prefix sum trả tổng đoạn trong O(1)?
2. Vì sao cập nhật một điểm làm prefix array tĩnh phải sửa O(n) giá trị?
3. Sparse table lưu kết quả cho những độ dài đoạn nào?
4. Vì sao sparse table có thể dùng hai khối chồng lấn để trả min trong O(1)?
5. Idempotent khác associative ở điểm nào?
6. Vì sao công thức sparse table hai khối chồng lấn không dùng trực tiếp cho sum?
7. Fenwick dùng lowbit để chọn khối truy vấn và khối cập nhật như thế nào?
8. Vì sao Fenwick phù hợp với tổng nhưng không tổng quát cho min đoạn?
9. Segment tree cần tính chất nào của phép gộp?
10. Vì sao truy vấn và cập nhật điểm của segment tree đều O(log n)?
11. Lazy propagation giải quyết loại cập nhật nào?
12. Khi nào disjoint sparse table hữu ích?
13. Nếu dữ liệu tĩnh và chỉ hỏi min rất nhiều, nên chọn cấu trúc nào?
14. Nếu dữ liệu thay đổi điểm và cần tổng đoạn, nên chọn cấu trúc nào?
15. Nếu cần cập nhật đoạn và truy vấn min, vì sao lazy segment tree thường phù hợp?

**Ghi nhớ:** chọn cấu trúc theo **phép toán + kiểu cập nhật + workload**. Prefix sum cho tổng tĩnh O(1); sparse table cho phép toán idempotent như min/max/GCD tĩnh O(1); Fenwick cho cập nhật điểm và tổng tiền tố/đoạn O(log n); segment tree cho phép gộp kết hợp tổng quát, cập nhật điểm O(log n) và có thể mở rộng cập nhật đoạn bằng lazy propagation. Đừng chỉ nhìn tốc độ truy vấn: hãy tính cả thời gian xây dựng, chi phí cập nhật, bộ nhớ và tính chất đại số của phép gộp.
