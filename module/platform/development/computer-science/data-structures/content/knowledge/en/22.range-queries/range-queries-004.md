# Mảng hiệu và cập nhật cả đoạn

Khi cần cộng một giá trị vào nhiều đoạn của mảng, cách cập nhật trực tiếp từng phần tử có thể tốn O(n) cho mỗi thao tác. Nếu có q lần cập nhật trên mảng n phần tử, tổng chi phí có thể lên tới O(nq). **Mảng hiệu** (*difference array*) biến mỗi cập nhật đoạn thành tối đa hai lần ghi, nhờ lưu mức thay đổi giữa các phần tử kề nhau thay vì lưu trực tiếp giá trị hiện tại.

Ý tưởng là biểu diễn mảng A bằng mảng D sao cho A được khôi phục bằng prefix sum của D. Khi cộng x vào đoạn đóng [l,r], chỉ có hai ranh giới của mảng hiệu thay đổi: bắt đầu tăng tại l và kết thúc mức tăng tại r+1. Sau khi xử lý nhiều cập nhật, một lượt prefix sum sẽ dựng lại toàn bộ mảng.

Bài thuộc chương **Truy vấn đoạn** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; trọng tâm là **bất biến, thao tác và độ phức tạp thời gian/bộ nhớ**. Bài này trình bày cách xây mảng hiệu, chứng minh cập nhật đoạn bằng hai biên, xử lý nhiều cập nhật, khôi phục mảng, các trường hợp biên và khi nào nên chuyển sang Fenwick tree hoặc segment tree.

## 1. Bài toán cập nhật cả đoạn

Cho mảng A có n phần tử, đánh chỉ số từ 0 đến n-1. Một thao tác cập nhật đoạn có dạng:

\[
add(l,r,x):\quad A[i]\leftarrow A[i]+x
\quad\text{với mọi }l\le i\le r.
\]

Bài dùng đoạn **đóng** [l,r], nghĩa là bao gồm cả hai đầu mút. Điều kiện hợp lệ:

\[
0\le l\le r<n.
\]

Ví dụ:

~~~text
A = [2, 5, 1, 4, 7, 3]

add(1, 4, 3)

A = [2, 8, 4, 7, 10, 3]
~~~

Cập nhật trực tiếp phải thay đổi bốn phần tử A[1] đến A[4]. Nếu có hàng nghìn hoặc hàng triệu cập nhật trên mảng lớn, việc lặp qua mọi phần tử của mỗi đoạn có thể quá tốn kém.

Mảng hiệu phù hợp khi ta cần thực hiện nhiều cập nhật đoạn trước, rồi mới đọc hoặc xuất mảng kết quả. Nó cũng có thể trả lời truy vấn điểm bằng prefix sum, nhưng mỗi truy vấn điểm trên mảng hiệu tĩnh cần O(n) trong trường hợp xấu nếu không có cấu trúc hỗ trợ.

## 2. Định nghĩa mảng hiệu

Với mảng A có n phần tử, định nghĩa D như sau:

\[
D[0]=A[0],
\]

và với \(1\le i<n\):

\[
D[i]=A[i]-A[i-1].
\]

Nói cách khác, D lưu phần thay đổi khi đi từ phần tử trước sang phần tử hiện tại.

Ví dụ:

~~~text
A = [2, 5, 1, 4, 7, 3]

D = [2, 3, -4, 3, 3, -4]
~~~

Kiểm tra:

- D[0] = 2.
- D[1] = 5 - 2 = 3.
- D[2] = 1 - 5 = -4.
- D[3] = 4 - 1 = 3.
- D[4] = 7 - 4 = 3.
- D[5] = 3 - 7 = -4.

Mảng hiệu có cùng số phần tử với A nếu chỉ cần lưu các sai phân nội bộ. Trong bài, ta sẽ dùng thêm một ô sentinel ở cuối để cập nhật đoạn chạm phần tử cuối thuận tiện hơn.

## 3. Khôi phục mảng bằng prefix sum

Từ định nghĩa D:

\[
A[i]=\sum_{j=0}^{i}D[j].
\]

Vì các hiệu liên tiếp triệt tiêu:

\[
\begin{aligned}
D[0]+D[1]+\cdots+D[i]
&=A[0]\\
&\quad +(A[1]-A[0])\\
&\quad +(A[2]-A[1])+\cdots\\
&\quad +(A[i]-A[i-1])\\
&=A[i].
\end{aligned}
\]

Do đó, khôi phục A chỉ cần một lượt chạy từ trái sang phải, giữ tổng tích lũy:

~~~python
def materialize(diff, n):
    result = [0] * n
    running = 0

    for i in range(n):
        running += diff[i]
        result[i] = running

    return result
~~~

Thời gian khôi phục là O(n), bộ nhớ O(n) nếu tạo mảng kết quả mới. Nếu được phép ghi đè hoặc xuất tuần tự, có thể giảm bộ nhớ phụ xuống O(1).

### 3.1. Bất biến khi khôi phục

Trước khi ghi result[i], biến running bằng tổng D[0] đến D[i-1]. Sau khi cộng D[i], running bằng tổng D[0] đến D[i], tức A[i]. Vì vậy mỗi phần tử được khôi phục chính xác.

## 4. Vì sao một cập nhật đoạn chỉ đổi hai vị trí?

Xét cập nhật cộng x vào đoạn [l,r]:

\[
A'[i]=
\begin{cases}
A[i]+x & l\le i\le r,\\
A[i] & \text{ngoài đoạn}.
\end{cases}
\]

Mảng hiệu là hiệu giữa hai phần tử kề nhau. Khi cộng cùng một x cho mọi phần tử bên trong đoạn:

- Tại vị trí l, A[l] tăng x nhưng A[l-1] không đổi, nên D[l] tăng x.
- Với l < i <= r, cả A[i] và A[i-1] cùng tăng x, nên D[i] không đổi.
- Tại vị trí r+1, A[r+1] không đổi nhưng A[r] đã tăng x, nên D[r+1] giảm x.
- Các vị trí khác không đổi.

Vì vậy chỉ cần:

\[
D[l]\mathrel{+}=x,\qquad D[r+1]\mathrel{-}=x.
\]

Nếu r = n-1, vị trí r+1 bằng n nằm ngoài mảng hiệu độ dài n. Ta có thể kiểm tra biên trước khi ghi, hoặc cấp phát D dài n+1 để luôn có ô sentinel.

### 4.1. Trực giác bằng đường mức

Mảng hiệu mô tả các bước tăng/giảm giữa hai vị trí liên tiếp. Cộng x vào một đoạn giống như nâng toàn bộ phần nằm trong đoạn lên x:

- Ở đầu đoạn có một bước nhảy lên x.
- Bên trong đoạn không có thay đổi độ cao tương đối.
- Ở cuối đoạn có một bước nhảy xuống x.

Hai bước nhảy này đủ để biểu diễn toàn bộ cập nhật.

## 5. Dùng sentinel để xử lý đoạn kết thúc ở cuối mảng

Với n phần tử, tạo mảng hiệu có n+1 phần tử:

- D[0..n-1] chứa sai phân của mảng ban đầu.
- D[n] là ô sentinel, ban đầu bằng 0.
- Mọi cập nhật [l,r] đều ghi D[l] += x và D[r+1] -= x; vì r < n nên r+1 <= n.

Ví dụ n = 6, cập nhật add(2,5,4):

~~~text
Chỉ số:  0  1  2  3  4  5  6
D:       .  . +4  .  .  . -4
                  sentinel ở index 6
~~~

Khi khôi phục, chỉ đọc D[0] đến D[n-1]. Giá trị ở D[n] không tạo phần tử mới; nó biểu thị rằng mức tăng kết thúc ngay sau phần tử cuối.

Ô sentinel đặc biệt hữu ích khi xử lý nhiều cập nhật vì không cần viết nhánh kiểm tra r+1 < n trong vòng lặp.

## 6. Xây mảng hiệu từ mảng ban đầu

Nếu A đã có sẵn, xây D trong O(n):

~~~python
def build_difference_array(values):
    n = len(values)
    diff = [0] * (n + 1)

    if n == 0:
        return diff

    diff[0] = values[0]

    for i in range(1, n):
        diff[i] = values[i] - values[i - 1]

    # diff[n] là sentinel, khởi tạo bằng 0.
    return diff
~~~

Ví dụ:

~~~python
values = [2, 5, 1, 4, 7, 3]
diff = build_difference_array(values)

assert diff == [2, 3, -4, 3, 3, -4, 0]
assert materialize(diff, len(values)) == values
~~~

Nếu chỉ có các cập nhật trên mảng ban đầu toàn số 0, không cần xây từ values: chỉ cần tạo D = [0] * (n+1), rồi áp dụng từng cập nhật.

## 7. Thực hiện nhiều cập nhật đoạn

Mỗi cập nhật có hai phép ghi, không phụ thuộc độ dài đoạn:

~~~python
def range_add(diff, n, left, right, delta):
    if not (0 <= left <= right < n):
        raise IndexError("đoạn cập nhật không hợp lệ")

    diff[left] += delta
    diff[right + 1] -= delta
~~~

Sau q cập nhật, khôi phục mảng bằng prefix sum:

~~~python
def apply_range_updates(values, updates):
    n = len(values)
    diff = build_difference_array(values)

    for left, right, delta in updates:
        range_add(diff, n, left, right, delta)

    return materialize(diff, n)
~~~

Ví dụ:

~~~python
values = [2, 5, 1, 4, 7, 3]
updates = [
    (1, 4, 3),
    (0, 2, -2),
    (3, 5, 5),
]

result = apply_range_updates(values, updates)

assert result == [0, 6, 2, 12, 15, 8]
~~~

Ta có thể kiểm tra trực tiếp:

1. Sau add(1,4,3): [2,8,4,7,10,3].
2. Sau add(0,2,-2): [0,6,2,7,10,3].
3. Sau add(3,5,5): [0,6,2,12,15,8].

Mỗi cập nhật chỉ thay đổi hai ô trong D. Các cập nhật có thể chồng lấn, nằm rời nhau, có delta âm hoặc bằng 0; phép cộng dồn trong D vẫn giữ đúng kết quả.

## 8. Cài đặt lớp DifferenceArray

Có thể đóng gói các thao tác thành một lớp để giữ kích thước và trạng thái nhất quán:

~~~python
class DifferenceArray:
    def __init__(self, values_or_size):
        if isinstance(values_or_size, int) and not isinstance(values_or_size, bool):
            if values_or_size < 0:
                raise ValueError("size phải không âm")
            self.n = values_or_size
            self.diff = [0] * (self.n + 1)
        else:
            values = list(values_or_size)
            self.n = len(values)
            self.diff = build_difference_array(values)

    def range_add(self, left, right, delta):
        if not (0 <= left <= right < self.n):
            raise IndexError("đoạn cập nhật không hợp lệ")

        self.diff[left] += delta
        self.diff[right + 1] -= delta

    def materialize(self):
        return materialize(self.diff, self.n)

    def point_value(self, index):
        if not 0 <= index < self.n:
            raise IndexError("index nằm ngoài mảng")

        running = 0
        for i in range(index + 1):
            running += self.diff[i]
        return running
~~~

Khởi tạo bằng số nguyên n tạo mảng ban đầu toàn 0; khởi tạo bằng iterable xây sai phân từ các giá trị ban đầu.

point_value(i) tính prefix sum đến i nên O(i), worst-case O(n). Nếu cần nhiều truy vấn điểm xen kẽ cập nhật đoạn, nên dùng Fenwick tree trên mảng hiệu để giảm chi phí xuống O(log n).

## 9. Phân tích độ phức tạp

Gọi n là số phần tử và q là số cập nhật đoạn:

| Công việc | Cách trực tiếp | Mảng hiệu |
| --- | --- | --- |
| Xây từ mảng ban đầu | O(1) nếu dùng trực tiếp | O(n) |
| Một cập nhật [l,r] | O(r-l+1) | O(1) |
| q cập nhật | O(nq) worst-case | O(q) |
| Khôi phục toàn bộ mảng | Đã có sẵn | O(n) |
| Một truy vấn điểm | O(1) | O(n) nếu prefix trực tiếp |
| Bộ nhớ phụ | O(1) | O(n) |

Tổng thời gian với mảng ban đầu có sẵn và cần xuất mảng sau q cập nhật:

\[
O(n)+O(q)+O(n)=O(n+q).
\]

Nếu mảng ban đầu toàn 0, bỏ bước xây sai phân từ values; tổng vẫn O(n+q) vì cần khởi tạo D và khôi phục kết quả.

Mảng hiệu giúp giảm chi phí cập nhật đoạn từ phụ thuộc độ dài đoạn xuống O(1), đổi lại việc đọc một giá trị riêng lẻ từ D tĩnh cần tính prefix sum.

## 10. Chứng minh đúng đắn sau nhiều cập nhật

Ta chứng minh bằng quy nạp theo số thao tác.

**Cơ sở:** Trước cập nhật nào, D được xây theo định nghĩa sai phân. Prefix sum của D bằng A.

**Bước quy nạp:** Giả sử prefix sum hiện tại khôi phục đúng mảng A. Thực hiện add(l,r,x) bằng cách tăng D[l] và giảm D[r+1].

- Với i < l, prefix D[0..i] không chứa hai vị trí thay đổi, nên A'[i] = A[i].
- Với l <= i <= r, prefix chứa D[l] tăng x nhưng chưa chứa D[r+1], nên A'[i] = A[i]+x.
- Với i >= r+1, prefix chứa cả +x và -x; hai thay đổi triệt tiêu, nên A'[i] = A[i].

Đây chính xác là định nghĩa cập nhật đoạn. Do đó bất biến tiếp tục đúng sau một cập nhật. Theo quy nạp, sau bất kỳ chuỗi q cập nhật, prefix sum của D khôi phục đúng mảng kết quả.

## 11. Những trường hợp biên cần xử lý

### 11.1. Mảng rỗng

Nếu n = 0, không tồn tại đoạn [l,r] hợp lệ. Mảng hiệu có thể là [0] hoặc mảng rỗng tùy API; lớp trong bài chọn một sentinel nên diff = [0]. Không được gọi range_add.

### 11.2. Đoạn chỉ có một phần tử

Với l = r = p:

\[
D[p]\mathrel{+}=x,\qquad D[p+1]\mathrel{-}=x.
\]

Prefix sum chỉ tăng tại p; các vị trí sau p được triệt tiêu bởi bước giảm ở p+1.

### 11.3. Đoạn bao phủ toàn bộ mảng

Với [0,n-1]:

\[
D[0]\mathrel{+}=x,\qquad D[n]\mathrel{-}=x.
\]

Mọi phần tử thật tăng x. Sentinel chỉ đánh dấu kết thúc sau phần tử cuối.

### 11.4. Delta âm hoặc bằng 0

Delta âm làm giảm các phần tử trong đoạn; công thức không thay đổi. Delta bằng 0 không thay đổi kết quả và có thể bỏ qua để giảm hai phép ghi.

### 11.5. Nhiều cập nhật chồng lấn

Các cập nhật được cộng dồn tại từng biên D. Không cần xử lý riêng vùng giao nhau; prefix sum tự tổng hợp tất cả ảnh hưởng.

## 12. Cập nhật điểm và thay đổi giá trị ban đầu

Mảng hiệu tối ưu cho range add, nhưng không tự nhiên cho mọi loại cập nhật.

### 12.1. Cập nhật một điểm

Cập nhật A[p] += x tương đương một đoạn [p,p], nên:

\[
D[p]\mathrel{+}=x,\qquad D[p+1]\mathrel{-}=x.
\]

Đây cũng là trường hợp đặc biệt của range add.

### 12.2. Gán A[p] = value

Muốn gán giá trị tuyệt đối, cần biết giá trị hiện tại A[p] để tính delta:

\[
delta=value-A[p].
\]

Sau đó áp dụng range_add(p,p,delta). Với mảng hiệu thuần, tìm A[p] cần prefix sum O(n) worst-case. Nếu có Fenwick tree hỗ trợ prefix sum trên D, có thể lấy A[p] trong O(log n), rồi cập nhật hai vị trí D cũng trong O(log n) mỗi điểm.

### 12.3. Thay đổi một phần tử trong mảng gốc trước khi xây D

Nếu đang ở giai đoạn chuẩn bị dữ liệu và chưa có cập nhật nào, có thể thay A[p] rồi xây lại D trong O(n). Không nên sửa trực tiếp một ô D mà không suy ra ảnh hưởng tới hai sai phân kề nhau.

Nếu thay A[p] += x trên biểu diễn D, đúng là chỉ cần D[p] += x và D[p+1] -= x; điều này giống point range-add.

## 13. Mảng hiệu kết hợp Fenwick tree

Nếu cần cập nhật đoạn và truy vấn điểm xen kẽ, ta có thể lưu mảng hiệu trong Fenwick tree (Binary Indexed Tree).

- Range add [l,r] bằng hai cập nhật điểm trên D: D[l] += x và D[r+1] -= x.
- Giá trị A[p] là prefix sum D[0..p].
- Fenwick tree hỗ trợ cập nhật điểm và prefix sum trong O(log n).

Vì vậy:

| Thao tác | Mảng hiệu thuần | Fenwick trên D |
| --- | --- | --- |
| Range add | O(1) | O(log n) |
| Point query | O(n) | O(log n) |
| Bộ nhớ | O(n) | O(n) |

Cài đặt Fenwick tree 0-based:

~~~python
class Fenwick:
    def __init__(self, n):
        self.n = n
        self.bit = [0] * (n + 1)

    def add(self, index, delta):
        # Chuyển index 0-based sang vị trí 1-based.
        i = index + 1
        while i <= self.n:
            self.bit[i] += delta
            i += i & -i

    def prefix_sum(self, index):
        # Tổng từ 0 tới index, inclusive.
        total = 0
        i = index + 1

        while i > 0:
            total += self.bit[i]
            i -= i & -i

        return total


class RangeAddPointQuery:
    def __init__(self, values):
        self.n = len(values)
        diff = build_difference_array(values)
        self.bit = Fenwick(self.n + 1)

        # Dùng n+1 vị trí, bao gồm sentinel.
        for i, delta in enumerate(diff):
            self.bit.add(i, delta)

    def range_add(self, left, right, delta):
        if not (0 <= left <= right < self.n):
            raise IndexError("đoạn cập nhật không hợp lệ")

        self.bit.add(left, delta)
        self.bit.add(right + 1, -delta)

    def point_query(self, index):
        if not 0 <= index < self.n:
            raise IndexError("index nằm ngoài mảng")
        return self.bit.prefix_sum(index)
~~~

Khởi tạo Fenwick bằng cách gọi add cho từng phần tử D mất O(n log n) trong ví dụ đơn giản. Có thể xây Fenwick tuyến tính từ mảng D nếu cần tối ưu khởi tạo; điều đó không thay đổi chi phí cập nhật/truy vấn sau đó.

### 13.1. Nếu cần cả range sum

Mảng hiệu đơn hoặc một Fenwick tree trên D giải quyết range add và point query. Nếu cần cả **range add** lẫn **range sum**, có thể dùng hai Fenwick tree với công thức prefix sum có trọng số.

Với mảng 0-based và cập nhật [l,r] += x, một cách cài đặt chuẩn dùng hai BIT trên biểu diễn 1-based. Gọi B1 và B2 là hai Fenwick tree, ta cập nhật tại L=l+1 và R=r+1:

- B1[L] += x; B1[R+1] -= x.
- B2[L] += x·(L-1); B2[R+1] -= x·R.

Prefix sum của k phần tử đầu tiên (tương ứng các vị trí 0 đến k-1) được tính từ hai BIT theo công thức:

\[
prefix(k)=k\cdot query(B1,k)-query(B2,k),
\]

trong đó query(B,k) là tổng BIT trên các chỉ số 1-based từ 1 đến k. Range sum [l,r] là prefix(r+1)-prefix(l).

Nếu workload cần range add + range sum online, nên dùng cấu trúc hai BIT hoặc segment tree lazy propagation thay vì quét prefix trên mảng hiệu thuần.

## 14. Khi nào dùng mảng hiệu, Fenwick tree hay segment tree?

| Nhu cầu | Cấu trúc phù hợp |
| --- | --- |
| Nhiều range add, cuối cùng chỉ cần toàn bộ mảng | Mảng hiệu |
| Range add, thỉnh thoảng materialize | Mảng hiệu |
| Range add và point query online | Fenwick tree trên mảng hiệu |
| Range add và range sum online | Hai Fenwick tree hoặc segment tree lazy |
| Range assignment, min/max, sum và nhiều loại lazy update | Segment tree với lazy propagation |
| Cập nhật điểm và range sum | Fenwick tree hoặc segment tree |
| Cần cập nhật/query linh hoạt theo nhiều phép kết hợp | Segment tree |

Mảng hiệu là giải pháp đơn giản nhất khi cập nhật theo lô. Không nên ép nó làm cấu trúc online nếu mỗi thao tác đều cần truy vấn kết quả ngay.

## 15. Mở rộng sang cập nhật đoạn hai chiều

Ý tưởng sai phân có thể mở rộng cho ma trận. Với cập nhật cộng x vào hình chữ nhật [r1,r2] × [c1,c2], có thể thay đổi bốn góc của ma trận sai phân hai chiều:

~~~text
D[r1][c1]       += x
D[r1][c2 + 1]   -= x
D[r2 + 1][c1]   -= x
D[r2 + 1][c2 + 1] += x
~~~

Sau đó khôi phục ma trận bằng prefix sum hai chiều. Cần cấp phát thêm một hàng và một cột sentinel để các tọa độ r2+1, c2+1 luôn hợp lệ.

Ví dụ, cập nhật một hình chữ nhật làm tăng mọi ô bên trong x; bốn góc sai phân tạo hai lần triệt tiêu theo hàng và cột để phần bên ngoài không bị ảnh hưởng.

Đây là mở rộng cùng nguyên lý ranh giới, nhưng cần cẩn thận hơn với thứ tự prefix sum và chỉ số sentinel.

## 16. Những lỗi thường gặp

1. **Quên định nghĩa đoạn đóng hay nửa mở.** Công thức r+1 phụ thuộc quy ước đầu mút.
2. **Chỉ cập nhật D[l].** Không có D[r+1] -= x thì mọi phần tử sau r cũng bị tăng.
3. **Dùng r thay vì r+1 cho điểm kết thúc.** Phần tử A[r] sẽ không nhận đủ cập nhật hoặc triệt tiêu sai.
4. **Không cấp phát sentinel.** Cập nhật đoạn kết thúc tại n-1 có thể ghi ngoài mảng.
5. **Khôi phục bằng cách cộng D[i] với A[i-1] chưa cập nhật đúng.** Cần dùng prefix sum tích lũy.
6. **Đọc D[i] như A[i].** Giá trị A[i] là tổng D[0..i].
7. **Truy vấn điểm quá thường xuyên trên mảng hiệu thuần.** Mỗi lần prefix có thể O(n); cân nhắc Fenwick.
8. **Gán điểm mà không biết delta.** Muốn gán tuyệt đối cần biết giá trị hiện tại.
9. **Quên kiểm tra l <= r và r < n.** Có thể cập nhật vùng không hợp lệ hoặc sentinel sai.
10. **Xử lý mảng rỗng như có đoạn hợp lệ.** Với n=0 không tồn tại [l,r].
11. **Nhầm hai BIT cho range sum với một BIT trên D.** Một BIT trên D chỉ đủ cho range add/point query.
12. **Bỏ qua overflow số nguyên.** Ngôn ngữ dùng số nguyên độ rộng cố định có thể tràn khi nhiều delta lớn cộng dồn.
13. **Dùng sai thứ tự công thức hai chiều.** Cập nhật hình chữ nhật cần bốn góc với dấu +,-,-,+.
14. **Khởi tạo D sai từ A.** D[i] phải là A[i]-A[i-1], không phải A[i]-A[i+1].
15. **Cộng dồn cập nhật nhưng không materialize khi cần xuất kết quả.** D là biểu diễn chênh lệch, không phải mảng kết quả trực tiếp.

## 17. Kiểm thử với mô hình cập nhật trực tiếp

Một cách kiểm thử đáng tin cậy là duy trì hai bản:

- Mảng tham chiếu cập nhật trực tiếp từng phần tử.
- Mảng hiệu chỉ cập nhật hai biên.

Sau mỗi batch hoặc mỗi lần materialize, so sánh hai kết quả.

~~~python
def test_difference_array():
    initial = [2, 5, 1, 4, 7, 3]
    reference = initial.copy()

    diff = build_difference_array(initial)

    operations = [
        (1, 4, 3),
        (0, 2, -2),
        (3, 5, 5),
        (2, 2, -7),
        (0, 5, 0),
    ]

    for left, right, delta in operations:
        range_add(diff, len(reference), left, right, delta)

        # Mô hình tham chiếu: cập nhật từng phần tử.
        for i in range(left, right + 1):
            reference[i] += delta

        assert materialize(diff, len(reference)) == reference

    # Kiểm tra đoạn bao phủ toàn mảng và điểm cuối.
    range_add(diff, len(reference), 0, 5, 4)
    for i in range(6):
        reference[i] += 4

    assert materialize(diff, len(reference)) == reference
~~~

Các ca nên bổ sung:

- n = 0, n = 1.
- Cập nhật [0,0].
- Cập nhật [n-1,n-1].
- Cập nhật [0,n-1].
- Delta âm lớn.
- Nhiều đoạn chồng lấn hoàn toàn hoặc một phần.
- Cập nhật cùng đoạn nhiều lần.
- Nhiều cập nhật có tổng delta bằng 0.
- Giá trị ban đầu âm và trùng nhau.
- Giá trị lớn để phát hiện overflow trong ngôn ngữ số nguyên cố định.

## 18. Độ phức tạp bộ nhớ và lựa chọn kiểu số

Mảng hiệu cần n+1 phần tử. So với mảng gốc n phần tử, overhead chỉ là một ô. Nếu lưu cả A và D, bộ nhớ tổng O(n); sau khi chuyển đổi có thể bỏ A nếu không cần giữ bản gốc.

Giá trị D có thể âm ngay cả khi mọi giá trị A đều không âm. Ví dụ A giảm từ 100 xuống 2 thì sai phân là -98. Vì vậy kiểu dữ liệu của D phải hỗ trợ số âm.

Nếu dùng số nguyên độ rộng cố định, cần bảo đảm kiểu đủ rộng cho:
- Hiệu giữa hai giá trị ban đầu.
- Tổng của nhiều delta chồng lấn.
- Prefix sum khi khôi phục.

Với số thực, sai số dấu phẩy động có thể tích lũy khi cộng nhiều cập nhật. Nếu bài toán yêu cầu chính xác tuyệt đối, dùng số nguyên scaled hoặc kiểu decimal/rational phù hợp.

## 19. Bài tập tự luyện và gợi ý

**Bài 1.** Với A = [4, 9, 6, 8], hãy xây D có sentinel.

*Gợi ý:* D = [4, 5, -3, 2, 0].

**Bài 2.** D = [3, 2, -5, 4, -1, 0]. Khôi phục năm phần tử A.

*Gợi ý:* Prefix sum lần lượt là [3, 5, 0, 4, 3].

**Bài 3.** Với n = 5, cập nhật add(1,4,7) cần thay đổi những ô D nào?

*Gợi ý:* D[1] += 7 và D[5] -= 7; index 5 là sentinel.

**Bài 4.** Vì sao mọi D[i] trong l < i <= r không cần thay đổi khi cộng x vào [l,r]?

*Gợi ý:* Cả A[i] và A[i-1] cùng tăng x, hiệu của chúng không đổi.

**Bài 5.** Một mảng có n phần tử và q cập nhật đoạn. Chi phí trực tiếp worst-case và chi phí dùng mảng hiệu rồi materialize là bao nhiêu?

*Gợi ý:* Trực tiếp O(nq) nếu mọi đoạn có thể dài O(n); mảng hiệu O(n+q).

**Bài 6.** Mảng hiệu thuần có phù hợp nếu cần 100.000 truy vấn điểm xen kẽ 100.000 range update không?

*Gợi ý:* Không tối ưu; mỗi point query có thể O(n). Dùng Fenwick tree trên D để có O(log n) cho cả range update và point query.

**Bài 7.** Muốn gán A[3] = 10 trên mảng hiệu, cần biết gì trước?

*Gợi ý:* Cần giá trị hiện tại A[3] để tính delta = 10-A[3], rồi áp dụng cập nhật điểm [3,3].

**Bài 8.** Nếu r = n-1, vì sao D[n] vẫn cần được cập nhật dù không có A[n]?

*Gợi ý:* Sentinel ghi nhận điểm kết thúc của mức tăng để biểu diễn sai phân đúng; khi khôi phục n phần tử đầu, sentinel không được đọc thành phần tử mới.

**Bài 9.** Cập nhật hai chiều hình chữ nhật cần bao nhiêu điểm thay đổi trong ma trận sai phân?

*Gợi ý:* Bốn góc với dấu +x, -x, -x, +x.

**Bài 10.** Vì sao một Fenwick tree trên D chưa đủ cho range add và range sum?

*Gợi ý:* Một BIT cho prefix sum của D, tức point value của A; range sum của A cần tổng có trọng số của prefix D, thường dùng hai BIT hoặc segment tree.

## 20. Ghi nhớ trọng tâm

- Mảng hiệu lưu mức thay đổi giữa hai phần tử liên tiếp: D[0]=A[0], D[i]=A[i]-A[i-1].
- Khôi phục A bằng prefix sum: A[i]=D[0]+...+D[i].
- Với đoạn đóng [l,r], cộng x vào cả đoạn chỉ cần D[l] += x và D[r+1] -= x.
- D dài n+1 có ô sentinel D[n], giúp cập nhật đoạn chạm phần tử cuối an toàn.
- Mỗi range update O(1); q cập nhật và một lần materialize tốn O(n+q).
- Mảng hiệu thuần phù hợp batch update; point query trực tiếp cần O(n).
- Fenwick tree trên D hỗ trợ range add và point query O(log n); hai BIT hỗ trợ range add và range sum.
- Segment tree lazy phù hợp khi cần nhiều loại cập nhật/truy vấn đoạn linh hoạt.
- Mảng hiệu có thể chứa số âm dù mảng gốc không âm; cần chọn kiểu số đủ rộng.
- Trong mở rộng hai chiều, cập nhật hình chữ nhật dùng bốn góc sai phân với dấu +,-,-,+.

Mảng hiệu phát huy tác dụng khi nhiều cập nhật đoạn được gom lại trước khi cần đọc kết quả: mỗi lần cập nhật chỉ ghi hai biên, rồi một lượt prefix sum khôi phục toàn bộ mảng. Nếu cần truy vấn xen kẽ thường xuyên, hãy đặt Fenwick tree lên mảng hiệu hoặc chọn segment tree theo loại truy vấn thay vì quét prefix từ đầu mỗi lần.
