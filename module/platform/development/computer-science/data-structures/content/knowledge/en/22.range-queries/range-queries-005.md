# Phân rã căn bậc hai và cân bằng kích thước khối

Trong chương **Truy vấn đoạn** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**, phân rã căn bậc hai (square-root decomposition) là kỹ thuật chia một dãy thành các khối liên tiếp có kích thước gần bằng nhau. Thay vì xử lý từng phần tử trong mọi truy vấn, ta lưu thêm thông tin tổng hợp cho mỗi khối để có thể bỏ qua nhanh những đoạn nằm trọn trong khối.

Ý tưởng có hai phần:

- Chia `n` phần tử thành khoảng `n/B` khối, mỗi khối có khoảng `B` phần tử.
- Với truy vấn đoạn, quét trực tiếp hai phần biên chưa trọn khối và dùng giá trị tổng hợp đã lưu cho các khối nằm hoàn toàn bên trong.

Vì một truy vấn chỉ phải quét tối đa hai phần biên, chi phí điển hình là:

\[
T(B)=O\left(B+\frac{n}{B}\right)
\]

Chọn `B` cân bằng hai thành phần này. Khi chi phí mỗi phần tử biên và mỗi khối được xử lý tương đương, ta có `B\approx\sqrt n`, nên truy vấn tốn O(√n). Nhưng `√n` chỉ là điểm bắt đầu: khi chi phí hai loại công việc khác nhau hoặc workload có tần suất truy vấn khác nhau, kích thước khối tối ưu có thể lệch khỏi căn bậc hai.

Bài học xây dựng cấu trúc khối cho truy vấn tổng và cập nhật điểm, suy ra công thức chọn kích thước khối, mở rộng sang cập nhật cộng cả đoạn bằng lazy tag, rồi so sánh với prefix sum, Fenwick tree và segment tree. Các ví dụ dùng chỉ số 0-based và đoạn đóng `[l,r]` để thống nhất cách tính biên.

Trong hệ thống cấu trúc dữ liệu rộng hơn, mảng và danh sách liên kết lưu phần tử; stack và queue tổ chức thứ tự truy cập; bảng băm tra cứu theo khóa; cây và heap hỗ trợ dữ liệu phân cấp hoặc ưu tiên; đồ thị biểu diễn quan hệ giữa các đỉnh. Phân rã khối là một kỹ thuật bổ sung cho các cấu trúc này khi bài toán cần tổng hợp thông tin trên các đoạn liên tiếp của mảng.

## 1. Vì sao cần phân rã khối?

Xét mảng có `n` phần tử. Ta cần trả lời nhiều truy vấn như:

- Tính tổng các phần tử từ vị trí `l` đến `r`.
- Tính giá trị lớn nhất hoặc nhỏ nhất trong một đoạn.
- Đếm số phần tử thỏa điều kiện trong đoạn.
- Cập nhật một phần tử rồi tiếp tục truy vấn.

Nếu mỗi truy vấn tổng quét toàn đoạn, một truy vấn dài có thể tốn O(n). Nếu có `q` truy vấn, tổng chi phí có thể lên tới O(qn).

Một cách khác là lưu trước tổng tiền tố:

\[
prefix[i+1]=a_0+a_1+\cdots+a_i
\]

Để xử lý thống nhất cả đoạn bắt đầu ở vị trí 0, ta dùng mảng tiền tố có thêm phần tử đầu: `prefix[0] = 0` và `prefix[i+1] = prefix[i] + a[i]`. Khi đó tổng đoạn đóng tính trong O(1):

\[
sum(l,r)=prefix[r+1]-prefix[l]
\]

Nhưng nếu một phần tử thay đổi, nhiều giá trị prefix phía sau nó phải được cập nhật. Cập nhật điểm khi đó có thể tốn O(n).

Phân rã căn bậc hai tạo ra một điểm cân bằng:

- Cập nhật một phần tử chỉ cần sửa dữ liệu và tổng của một khối: O(1).
- Truy vấn đoạn chỉ quét phần biên và đọc tổng các khối trọn vẹn: O(B+n/B).

Kỹ thuật này đặc biệt dễ triển khai khi dữ liệu thay đổi và truy vấn có phạm vi tùy ý.

## 2. Chia mảng thành các khối

Chọn kích thước khối `B`, với `B\ge 1`. Khối thứ `k` chứa các chỉ số:

\[
[kB,\ \min((k+1)B,n)-1]
\]

Số khối là:

\[
K=\left\lceil\frac{n}{B}\right\rceil
\]

Với chỉ số `i`, khối chứa phần tử đó là:

\[
block(i)=\left\lfloor\frac{i}{B}\right\rfloor
\]

Ví dụ `n=17` và `B=4`:

~~~text
Chỉ số:
 0  1  2  3 | 4  5  6  7 | 8  9 10 11 | 12 13 14 15 | 16
 └─ khối 0 ─┘ └─ khối 1 ─┘ └─ khối 2 ─┘ └── khối 3 ──┘ └k4┘

Số khối = ceil(17 / 4) = 5
Kích thước: 4, 4, 4, 4, 1
~~~

Khối cuối có thể ngắn hơn các khối còn lại. Không cần thêm phần tử giả vào mảng; khi tính biên khối, luôn chặn điểm cuối bằng `n-1`.

### 2.1. Thông tin lưu cho mỗi khối

Với bài toán tổng đoạn, ta lưu:

- Mảng dữ liệu gốc `data`.
- Mảng `block_sum`, trong đó `block_sum[k]` là tổng các phần tử thuộc khối `k`.
- Kích thước khối `B` và số khối `K`.

Bất biến quan trọng:

\[
block\_sum[k]=\sum_{i=kB}^{\min((k+1)B,n)-1}data[i]
\]

Sau mỗi cập nhật, tổng khối tương ứng phải tiếp tục bằng tổng các phần tử hiện tại trong khối.

### 2.2. Khởi tạo

Tính tổng các khối bằng một lượt duyệt mảng:

~~~text
BUILD(data, B):
    K = ceil(n / B)
    block_sum = mảng K phần tử 0

    for i từ 0 tới n-1:
        block_sum[i // B] += data[i]
~~~

Thời gian khởi tạo là O(n), bộ nhớ phụ cho tổng khối là O(n/B).

## 3. Truy vấn tổng đoạn bằng khối

Xét truy vấn tổng trên đoạn đóng `[l,r]`, với `0\le l\le r<n`.

Đoạn truy vấn có thể gồm ba phần:

1. **Biên trái:** phần tử từ `l` tới hết khối chứa `l`, nếu `l` chưa ở đầu khối.
2. **Các khối đầy đủ:** những khối nằm trọn bên trong đoạn truy vấn.
3. **Biên phải:** các phần tử còn lại ở cuối đoạn.

Ví dụ `B=4`, truy vấn `[2,14]`:

~~~text
Khối:
[0  1  2  3] [4  5  6  7] [8  9 10 11] [12 13 14 15] [16]

Truy vấn:
       [2  3] [4  5  6  7] [8  9 10 11] [12 13 14]

Xử lý:
       quét       block_sum[1]  block_sum[2]   quét
       2 phần tử                                3 phần tử
~~~

Ta quét 2 phần tử biên trái, cộng tổng hai khối đầy đủ, rồi quét 3 phần tử biên phải.

### 3.1. Pseudocode

~~~text
RANGE_SUM(l, r):
    total = 0

    while l <= r:
        b = l // B
        block_start = b * B
        block_end = min(n, block_start + B) - 1

        if l == block_start and block_end <= r:
            total += block_sum[b]
            l = block_end + 1
        else:
            total += data[l]
            l += 1

    return total
~~~

Điều kiện `l == block_start` bảo đảm phần còn lại bắt đầu đúng đầu khối. Điều kiện `block_end <= r` bảo đảm toàn bộ khối nằm trong đoạn truy vấn. Nếu một trong hai điều kiện sai, ta chỉ cộng phần tử hiện tại rồi tiến lên.

Cách viết vòng lặp này xử lý đúng cả khối cuối có kích thước nhỏ hơn `B`.

### 3.2. Phân tích số công việc

- Hai phần biên có tổng cộng tối đa khoảng `2B` phần tử.
- Số khối đầy đủ được đọc không vượt quá `K=\lceil n/B\rceil`.

Do đó:

\[
T_{query}(B)=O\left(B+\frac{n}{B}\right)
\]

Cận này vẫn đúng khi truy vấn bắt đầu và kết thúc trong cùng một khối: khi đó chỉ quét các phần tử trong khối, tối đa `B` phần tử.

## 4. Cập nhật điểm

Khi thay giá trị tại chỉ số `i` từ `old` thành `new`, chỉ tổng của một khối thay đổi.

Gọi `b=i//B`. Độ lệch là:

\[
\Delta=new-old
\]

Cập nhật:

\[
data[i]\leftarrow new
\]

\[
block\_sum[b]\leftarrow block\_sum[b]+\Delta
\]

Chỉ cần hai phép gán/cộng, nên:

\[
T_{update}=O(1)
\]

Nếu thao tác là cộng thêm `delta` vào phần tử, ta cũng có thể cập nhật trực tiếp:

\[
data[i]\leftarrow data[i]+delta
\]

\[
block\_sum[b]\leftarrow block\_sum[b]+delta
\]

Không phải xây lại toàn bộ khối vì tổng khối thay đổi đúng bằng độ lệch của một phần tử.

## 5. Cài đặt Python: cập nhật điểm và truy vấn tổng

Lớp sau dùng đoạn đóng `[left,right]`, chỉ số bắt đầu từ 0. `block_size` có thể được truyền vào để thử các cách chia khối; nếu bỏ qua, lớp chọn gần `√n`.

~~~python
from math import isqrt


class SqrtRangeSum:
    def __init__(self, values, block_size=None):
        self.data = list(values)
        self.n = len(self.data)

        if block_size is None:
            block_size = max(1, isqrt(self.n))

        if (
            not isinstance(block_size, int)
            or isinstance(block_size, bool)
            or block_size <= 0
        ):
            raise ValueError("block_size phải là số nguyên dương")

        self.block_size = block_size
        self.block_count = (
            (self.n + block_size - 1) // block_size
        )
        self.block_sum = [0] * self.block_count

        for index, value in enumerate(self.data):
            block = index // self.block_size
            self.block_sum[block] += value

    def _check_index(self, index):
        if not isinstance(index, int) or isinstance(index, bool):
            raise TypeError("Chỉ số phải là số nguyên")
        if index < 0 or index >= self.n:
            raise IndexError("Chỉ số nằm ngoài mảng")

    def _check_range(self, left, right):
        if (
            not isinstance(left, int)
            or isinstance(left, bool)
            or not isinstance(right, int)
            or isinstance(right, bool)
        ):
            raise TypeError("Biên đoạn phải là số nguyên")

        if left < 0 or right >= self.n or left > right:
            raise IndexError("Đoạn truy vấn không hợp lệ")

    def set(self, index, value):
        """Gán data[index] = value trong O(1)."""
        self._check_index(index)

        block = index // self.block_size
        delta = value - self.data[index]

        self.data[index] = value
        self.block_sum[block] += delta

    def add(self, index, delta):
        """Cộng delta vào một phần tử trong O(1)."""
        self._check_index(index)

        block = index // self.block_size
        self.data[index] += delta
        self.block_sum[block] += delta

    def range_sum(self, left, right):
        """Tính tổng đoạn đóng [left, right]."""
        self._check_range(left, right)

        total = 0
        index = left

        while index <= right:
            block = index // self.block_size
            block_start = block * self.block_size
            block_end = min(
                self.n,
                block_start + self.block_size,
            ) - 1

            if index == block_start and block_end <= right:
                total += self.block_sum[block]
                index = block_end + 1
            else:
                total += self.data[index]
                index += 1

        return total

    def validate(self):
        """Đối chiếu tổng lưu ở khối với dữ liệu gốc."""
        expected = [0] * self.block_count

        for index, value in enumerate(self.data):
            expected[index // self.block_size] += value

        return expected == self.block_sum

    def __len__(self):
        return self.n
~~~

### 5.1. Ví dụ sử dụng

~~~python
values = [2, 1, 3, 4, 5, 2, 6, 1, 7, 3, 2]
ranges = SqrtRangeSum(values, block_size=3)

assert ranges.range_sum(0, 2) == 6
assert ranges.range_sum(2, 7) == 21
assert ranges.range_sum(4, 10) == 26
assert ranges.validate()

# Gán một phần tử: chỉ cập nhật một tổng khối.
ranges.set(4, 10)
assert ranges.range_sum(2, 7) == 26
assert ranges.validate()

# Cộng vào một phần tử.
ranges.add(0, 5)
assert ranges.range_sum(0, 2) == 11
assert ranges.validate()
~~~

### 5.2. Khối cuối không đủ B phần tử

Với 11 phần tử và `B=3`, số khối là 4, có kích thước:

~~~text
Khối 0: [0, 1, 2]
Khối 1: [3, 4, 5]
Khối 2: [6, 7, 8]
Khối 3: [9, 10]
~~~

Khối cuối chỉ có hai phần tử. `block_end` được tính bằng `min(n, start+B)-1` nên không truy cập ra ngoài mảng và vẫn có thể dùng tổng khối khi truy vấn bao trọn nó.

### 5.3. Mảng rỗng và đoạn không hợp lệ

Mảng rỗng có `block_count = 0`; không thể có truy vấn đoạn hợp lệ. `range_sum` từ chối mọi đoạn vì điều kiện biên không thỏa. Cập nhật điểm cũng bị từ chối.

API ở đây chủ động yêu cầu đoạn không rỗng và biên hợp lệ. Nếu ứng dụng muốn coi `left > right` là đoạn rỗng có tổng 0, hãy thay đổi hợp đồng và kiểm tra trường hợp đó trước `_check_range`, thay vì để hành vi không rõ ràng.

## 6. Chọn kích thước khối bằng cân bằng chi phí

Truy vấn đoạn có hai loại công việc:

- Quét từng phần tử ở biên: số lượng tỷ lệ với `B`.
- Đọc tổng của từng khối đầy đủ: số lượng tỷ lệ với `n/B`.

Mô hình chi phí đơn giản:

\[
T(B)=aB+b\frac{n}{B}
\]

Trong đó:

- `a` là chi phí trung bình cho một phần tử biên.
- `b` là chi phí trung bình để xử lý một khối đầy đủ.
- `n` là số phần tử.
- `B` là kích thước khối.

Ta cần chọn `B` để tổng chi phí nhỏ nhất.

### 6.1. Trường hợp chi phí hai phần bằng nhau

Nếu `a=b=1`:

\[
T(B)=B+\frac{n}{B}
\]

Dùng bất đẳng thức AM-GM:

\[
B+\frac{n}{B}\ge 2\sqrt{B\frac{n}{B}}=2\sqrt n
\]

Dấu bằng xảy ra khi:

\[
B=\frac{n}{B}
\]

Suy ra:

\[
B^2=n
\]

\[
\boxed{B=\sqrt n}
\]

Đây là lý do kỹ thuật mang tên phân rã căn bậc hai.

### 6.2. Trường hợp chi phí không bằng nhau

Với `a,b>0`, xem `B` như biến liên tục:

\[
T(B)=aB+b\frac{n}{B}
\]

Đạo hàm:

\[
T'(B)=a-\frac{bn}{B^2}
\]

Cho `T'(B)=0`:

\[
a=\frac{bn}{B^2}
\]

Suy ra:

\[
\boxed{B^*=\sqrt{\frac{bn}{a}}}
\]

Sau đó làm tròn về một số nguyên hợp lệ trong khoảng `[1,n]`.

Ý nghĩa:

- Nếu quét phần tử biên đắt hơn (a lớn), giảm `B` để quét ít phần tử hơn; đổi lại có nhiều khối hơn.
- Nếu xử lý một khối đầy đủ đắt hơn (b lớn), tăng `B` để giảm số khối phải đọc.
- Nếu hai chi phí gần nhau, `√n` là lựa chọn hợp lý.

Trong thực tế, `a` và `b` còn phụ thuộc cache, kiểu dữ liệu, chi phí truy cập bộ nhớ và cách lưu aggregate. Công thức cung cấp điểm bắt đầu; đo workload thật có thể cho lựa chọn tốt hơn.

### 6.3. Ràng buộc kích thước khối

Về mặt lý thuyết, `B` phải là số nguyên từ 1 tới `n` khi `n>0`. Một lựa chọn thường dùng:

\[
B=\max(1,\lfloor\sqrt n\rfloor)
\]

Có thể thử cả `\lfloor\sqrt n\rfloor` và `\lceil\sqrt n\rceil` rồi đo thời gian trên workload đại diện.

Không nên chọn `B=0`, vì phép chia khối và phép chia lấy dư sẽ không hợp lệ. Với mảng rỗng, có thể đặt `B=1` như giá trị cấu hình mặc định nhưng số khối vẫn bằng 0.

## 7. Cân bằng theo tần suất truy vấn và cập nhật

Công thức `B+\frac{n}{B}` mô tả chi phí của một truy vấn đoạn. Nếu hệ thống có nhiều loại thao tác, cần tính tổng workload.

Giả sử:

- Có `Q` truy vấn đoạn.
- Có `U` cập nhật điểm.
- Một truy vấn có chi phí `aB+b n/B`.
- Một cập nhật điểm có chi phí xấp xỉ `c`, không phụ thuộc `B` trong implementation lưu block sum.

Tổng chi phí:

\[
T_{total}(B)=Q\left(aB+b\frac{n}{B}\right)+Uc
\]

Thành phần `Uc` không phụ thuộc `B`, nên nghiệm tối ưu vẫn là:

\[
B^*=\sqrt{\frac{bn}{a}}
\]

Tuy vậy, điều này chỉ đúng với loại cập nhật điểm đang xét, vì cập nhật điểm O(1) không làm thay đổi chi phí theo kích thước khối.

Nếu một thao tác cập nhật phải quét lại toàn khối, chi phí có thể có thêm thành phần `dB`. Khi đó:

\[
T_{total}(B)=Q\left(aB+b\frac{n}{B}\right)+UdB
\]

Gom hệ số của `B`:

\[
T_{total}(B)=(Qa+Ud)B+Qb\frac{n}{B}
\]

Nghiệm liên tục:

\[
B^*=\sqrt{\frac{Qbn}{Qa+Ud}}
\]

Khi cập nhật khối thường xuyên và tốn O(B), nghiệm có xu hướng chọn khối nhỏ hơn để giảm chi phí cập nhật. Đây là ví dụ cho thấy kích thước khối phụ thuộc cả cấu trúc dữ liệu lẫn tần suất thao tác.

## 8. Mở rộng: cộng một đoạn và truy vấn tổng đoạn

Cấu trúc ở mục 5 hỗ trợ cập nhật một điểm O(1). Nếu muốn cộng `delta` vào mọi phần tử trong đoạn `[l,r]`, cập nhật từng phần tử sẽ tốn O(r-l+1).

Có thể mở rộng bằng **lazy tag cho từng khối**:

- `data[i]` lưu giá trị nền của phần tử.
- `lazy[b]` lưu lượng cộng chung đang áp dụng cho mọi phần tử trong khối `b` nhưng chưa đẩy xuống từng ô.
- `raw_sum[b]` lưu tổng các giá trị nền trong khối, chưa cộng lazy.
- Tổng thực của một khối bằng:

\[
block\_sum[b]=raw\_sum[b]+lazy[b]\cdot length[b]
\]

### 8.1. Cập nhật một khối đầy đủ

Nếu đoạn cập nhật bao trọn khối:

- Chỉ cần tăng `lazy[b]` thêm `delta`.
- Không cần sửa từng phần tử.
- Tổng thực của khối tự tăng `delta \cdot length[b]`.

Chi phí O(1) cho mỗi khối đầy đủ.

### 8.2. Cập nhật một phần khối

Nếu chỉ cập nhật một phần khối, ta cần đẩy lazy xuống:

1. Cộng `lazy[b]` vào từng `data[i]` trong khối.
2. Cộng `lazy[b]\cdot length[b]` vào `raw_sum[b]`.
3. Đặt `lazy[b] = 0`.
4. Cập nhật các phần tử thuộc đoạn yêu cầu và điều chỉnh `raw_sum[b]`.

Đẩy lazy tốn O(B), nhưng mỗi thao tác chỉ có tối đa hai khối biên cần đẩy. Các khối nằm trọn trong đoạn vẫn được cập nhật bằng một lazy tag.

### 8.3. Truy vấn tổng

- Với khối đầy đủ: cộng `raw_sum[b] + lazy[b] * length[b]`.
- Với phần tử biên: cộng `data[i] + lazy[b]`.

Vì vậy cả range add và range sum đều có chi phí O(B+n/B).

### 8.4. Cài đặt Python có lazy tag

~~~python
from math import isqrt


class SqrtRangeAddSum:
    def __init__(self, values, block_size=None):
        self.data = list(values)
        self.n = len(self.data)

        if block_size is None:
            block_size = max(1, isqrt(self.n))

        if (
            not isinstance(block_size, int)
            or isinstance(block_size, bool)
            or block_size <= 0
        ):
            raise ValueError("block_size phải là số nguyên dương")

        self.block_size = block_size
        self.block_count = (
            (self.n + block_size - 1) // block_size
        )
        self.raw_sum = [0] * self.block_count
        self.lazy = [0] * self.block_count

        for index, value in enumerate(self.data):
            self.raw_sum[index // block_size] += value

    def _check_range(self, left, right):
        if (
            not isinstance(left, int)
            or isinstance(left, bool)
            or not isinstance(right, int)
            or isinstance(right, bool)
        ):
            raise TypeError("Biên đoạn phải là số nguyên")

        if left < 0 or right >= self.n or left > right:
            raise IndexError("Đoạn truy vấn không hợp lệ")

    def _block_bounds(self, block):
        start = block * self.block_size
        end = min(self.n, start + self.block_size) - 1
        return start, end

    def _push(self, block):
        """Đẩy lazy tag xuống các phần tử của một khối."""
        delta = self.lazy[block]
        if delta == 0:
            return

        start, end = self._block_bounds(block)

        for index in range(start, end + 1):
            self.data[index] += delta

        self.raw_sum[block] += delta * (end - start + 1)
        self.lazy[block] = 0

    def range_add(self, left, right, delta):
        """Cộng delta vào mọi phần tử trong đoạn đóng [left, right]."""
        self._check_range(left, right)
        index = left

        while index <= right:
            block = index // self.block_size
            start, end = self._block_bounds(block)

            if index == start and end <= right:
                # Đoạn phủ trọn khối: chỉ cập nhật lazy tag.
                self.lazy[block] += delta
                index = end + 1
            else:
                # Biên khối: materialize lazy rồi cập nhật từng ô.
                self._push(block)
                stop = min(end, right)

                for position in range(index, stop + 1):
                    self.data[position] += delta
                    self.raw_sum[block] += delta

                index = stop + 1

    def range_sum(self, left, right):
        """Tính tổng thực của đoạn đóng [left, right]."""
        self._check_range(left, right)
        total = 0
        index = left

        while index <= right:
            block = index // self.block_size
            start, end = self._block_bounds(block)

            if index == start and end <= right:
                length = end - start + 1
                total += (
                    self.raw_sum[block]
                    + self.lazy[block] * length
                )
                index = end + 1
            else:
                total += self.data[index] + self.lazy[block]
                index += 1

        return total

    def validate(self):
        for block in range(self.block_count):
            start, end = self._block_bounds(block)
            actual = sum(
                self.data[index] + self.lazy[block]
                for index in range(start, end + 1)
            )
            expected = (
                self.raw_sum[block]
                + self.lazy[block] * (end - start + 1)
            )
            if actual != expected:
                return False

        return True
~~~

### 8.5. Ví dụ range add và range sum

~~~python
values = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
ranges = SqrtRangeAddSum(values, block_size=3)

assert ranges.range_sum(0, 9) == 55
assert ranges.range_sum(2, 5) == 18

# Cộng 10 cho đoạn bao trọn khối [3, 5].
ranges.range_add(3, 5, 10)
assert ranges.range_sum(0, 9) == 85
assert ranges.range_sum(3, 5) == 45
assert ranges.validate()

# Cộng 2 cho đoạn có hai biên nằm giữa các khối.
ranges.range_add(1, 7, 2)
assert ranges.range_sum(1, 7) == 79
assert ranges.validate()

# Cập nhật đoạn chỉ nằm trong một phần khối.
ranges.range_add(4, 4, -5)
assert ranges.range_sum(4, 4) == 12
assert ranges.validate()
~~~

`_push` chuyển tag đang treo vào dữ liệu nền và tổng nền mà không đổi giá trị thực của phần tử. Sau khi push, `lazy[b]` bằng 0; do đó invariant tổng khối vẫn được giữ.

## 9. Chọn aggregate phù hợp

Phân rã khối không chỉ dùng cho tổng. Mỗi khối có thể lưu một thông tin tổng hợp, miễn là ta biết cách kết hợp nó với các phần tử biên.

| Truy vấn | Thông tin có thể lưu | Lưu ý khi cập nhật điểm |
|---|---|---|
| Tổng đoạn | Tổng khối | Cập nhật delta O(1) |
| Đếm phần tử thỏa điều kiện cố định | Số lượng thỏa điều kiện | Cập nhật bằng cách so sánh giá trị cũ/mới |
| Min/max đoạn | Min hoặc max khối | Thường phải quét lại khối O(B) khi giá trị cực trị thay đổi |
| GCD đoạn | GCD khối | Có thể phải tính lại khối khi cập nhật |
| Tổng và số lượng | Cả hai aggregate | Cập nhật theo delta và trạng thái phần tử |

Với phép kết hợp có tính kết hợp (associative), ta có thể gộp aggregate của các khối đầy đủ theo thứ tự. Nếu phép kết hợp không giao hoán, thứ tự từ trái sang phải phải được giữ nguyên.

Không phải aggregate nào cũng có phép cập nhật delta đơn giản như tổng. Chẳng hạn khi phần tử đang là minimum của khối bị tăng lên, ta không biết minimum mới nếu không kiểm tra các phần tử còn lại.

## 10. Phân tích độ phức tạp

Gọi `n` là số phần tử, `B` là kích thước khối và `K=\lceil n/B\rceil` là số khối.

### 10.1. Cấu trúc tổng với cập nhật điểm

| Thao tác | Thời gian |
|---|---:|
| Khởi tạo block sum | O(n) |
| Truy vấn tổng đoạn | O(B+n/B) |
| Gán một phần tử | O(1) |
| Cộng vào một phần tử | O(1) |
| Kiểm tra toàn bộ block sum | O(n) |
| Bộ nhớ | O(n+n/B) = O(n) |

Với `B\approx\sqrt n`, truy vấn đoạn là O(√n), cập nhật điểm O(1).

### 10.2. Cấu trúc range add/range sum có lazy tag

| Thao tác | Thời gian |
|---|---:|
| Khởi tạo | O(n) |
| Cộng một đoạn | O(B+n/B) |
| Truy vấn tổng đoạn | O(B+n/B) |
| Đẩy lazy cho một khối | O(B) |
| Bộ nhớ | O(n+n/B) = O(n) |

Mỗi thao tác đoạn có tối đa hai phần biên phải xử lý từng phần tử; những khối đầy đủ được xử lý qua một tag.

### 10.3. Khi B gần căn bậc hai

Đặt `B=\sqrt n`:

\[
B+\frac{n}{B}=\sqrt n+\sqrt n=2\sqrt n
\]

Bỏ qua hệ số hằng, truy vấn có độ phức tạp O(√n). Đây là cận cân bằng cho mô hình hai thành phần có trọng số tương đương.

Nếu `B` quá nhỏ:

- Biên được quét ít phần tử.
- Có nhiều khối cần đọc.
- Mảng aggregate lớn hơn.

Nếu `B` quá lớn:

- Có ít khối.
- Mỗi truy vấn phải quét nhiều phần tử ở biên.
- Cập nhật cần materialize khối có thể đắt hơn.

Kích thước khối tốt là sự cân bằng giữa các công việc thực sự xuất hiện trong workload.

## 11. So sánh với prefix sum, Fenwick tree và segment tree

| Cấu trúc | Truy vấn tổng đoạn | Cập nhật điểm | Cập nhật cộng đoạn | Ghi chú |
|---|---:|---:|---:|---|
| Prefix sum tĩnh | O(1) | O(n) để cập nhật prefix | O(n) nếu sửa trực tiếp | Rất tốt khi dữ liệu không đổi |
| Sqrt decomposition, block sum | O(B+n/B) | O(1) | O(B+n/B) nếu có lazy tag | Dễ cài đặt, dễ tùy biến aggregate |
| Fenwick tree | O(log n) | O(log n) | O(log n) với biến thể phù hợp | Gọn cho tổng và một số phép toán |
| Segment tree | O(log n) | O(log n) | O(log n) với lazy propagation | Linh hoạt cho nhiều loại truy vấn |

### 11.1. Khi nào chọn phân rã căn bậc hai?

Chọn square-root decomposition khi:

- Muốn một cấu trúc dễ hiểu và dễ tự cài đặt.
- Dữ liệu có cập nhật và truy vấn đoạn xen kẽ.
- O(√n) đủ nhanh với kích thước đầu vào.
- Aggregate của mỗi khối dễ tính và dễ cập nhật.
- Muốn tùy biến theo workload mà không cần xây cây cân bằng.

Nếu cần rất nhiều truy vấn với `n` lớn, Fenwick tree hoặc segment tree thường cho cận O(log n) tốt hơn. Nếu mảng tĩnh, prefix sum có truy vấn tổng O(1).

### 11.2. Không phải lúc nào B cũng bằng căn bậc hai

Tên kỹ thuật mô tả cách cân bằng kinh điển, không bắt buộc mọi ứng dụng phải dùng đúng căn bậc hai.

Ví dụ:

- Dữ liệu lớn nhưng số truy vấn rất ít: có thể chọn khối lớn hơn để giảm số aggregate cần đọc.
- Chi phí quét phần tử biên cao: chọn khối nhỏ hơn.
- Khối đầy đủ có metadata phức tạp: chọn khối lớn hơn để giảm số lần đọc metadata.
- Cache và vectorization có thể khiến một kích thước cố định như 256 hoặc 512 hoạt động tốt hơn giá trị căn bậc hai lý thuyết.

Công thức cân bằng cho ta giả thuyết ban đầu; benchmark bằng dữ liệu đại diện mới giúp chọn tham số thực tế.

## 12. Những lỗi thường gặp

1. **Chọn `B=0`.** Phép chia lấy khối không hợp lệ; phải bảo đảm `B >= 1`.
2. **Quên khối cuối có thể ngắn hơn.** Tính `block_end` bằng `min(n, start+B)-1`.
3. **Nhầm chỉ số phần tử với chỉ số khối.** Khối chứa `i` là `i // B`.
4. **Coi đoạn truy vấn là nửa mở trong khi code dùng đoạn đóng.** Phải thống nhất quy ước biên.
5. **Dùng `block_sum` cũ sau khi cập nhật điểm.** Mỗi cập nhật phải điều chỉnh tổng khối tương ứng.
6. **Cộng cả aggregate khối khi truy vấn chỉ phủ một phần khối.** Chỉ dùng block sum khi toàn khối nằm trong đoạn truy vấn.
7. **Bỏ sót phần tử biên phải.** Vòng lặp phải tiếp tục tới khi chỉ số vượt `right`.
8. **Cho rằng mọi aggregate đều cập nhật O(1).** Min/max hoặc GCD có thể cần quét lại khối.
9. **Đẩy lazy nhưng quên cập nhật tổng nền.** Khi materialize tag, phải chuyển cả giá trị phần tử lẫn aggregate.
10. **Cộng lazy hai lần.** Sau khi đẩy xuống từng phần tử, phải đặt tag của khối về 0.
11. **Dùng công thức `B=√n` mà không xét chi phí khác nhau.** Với mô hình `aB + bn/B`, nghiệm là `sqrt(bn/a)`.
12. **Coi O(√n) là tốt hơn O(log n) trong mọi tình huống.** Fenwick/segment tree thường tốt hơn khi số thao tác lớn.
13. **Không tính chi phí khởi tạo.** Cấu trúc khối cần O(n) để xây aggregate ban đầu.
14. **Không xây lại khi kích thước mảng thay đổi.** Thêm hoặc xóa phần tử có thể làm ranh giới khối và số khối thay đổi.
15. **Quên kiểm tra đoạn rỗng hoặc chỉ số ngoài phạm vi.** API cần quy định rõ và xác thực biên trước khi truy cập mảng.

## 13. Tự kiểm tra

**Câu 1.** Nếu có `n` phần tử và kích thước khối `B`, số khối là bao nhiêu?

**Đáp án:** `K=\lceil n/B\rceil`.

**Câu 2.** Phần tử ở chỉ số `i` thuộc khối nào?

**Đáp án:** Khối `i//B` với chỉ số bắt đầu từ 0.

**Câu 3.** Vì sao truy vấn tổng đoạn chỉ phải quét khoảng hai khối biên?

**Đáp án:** Mọi khối nằm trọn bên trong đoạn có thể được thay bằng một lần đọc aggregate; chỉ hai khối chứa biên có thể bị phủ một phần.

**Câu 4.** Độ phức tạp truy vấn đoạn theo kích thước khối là gì?

**Đáp án:** O(B+n/B).

**Câu 5.** Khi hai loại công việc có chi phí tương đương, vì sao chọn `B≈√n`?

**Đáp án:** Vì nó cân bằng số phần tử biên cần quét với số khối đầy đủ cần đọc; tổng `B+n/B` nhỏ nhất tại `B=√n`.

**Câu 6.** Nếu chi phí mô hình là `aB+bn/B`, nghiệm tối ưu liên tục là gì?

**Đáp án:** `B*=√(bn/a)`, sau đó làm tròn và giới hạn vào khoảng hợp lệ.

**Câu 7.** Vì sao cập nhật điểm trong cấu trúc block sum là O(1)?

**Đáp án:** Chỉ một phần tử và tổng của đúng một khối cần thay đổi.

**Câu 8.** Khi nào có thể cộng trực tiếp `block_sum[b]` trong truy vấn?

**Đáp án:** Khi đoạn truy vấn chứa trọn khối đó, từ đầu khối tới cuối khối.

**Câu 9.** Tại sao khối cuối cần xử lý riêng?

**Đáp án:** Nó có thể có ít hơn `B` phần tử; biên cuối phải chặn ở `n-1`.

**Câu 10.** Lazy tag của một khối biểu diễn điều gì?

**Đáp án:** Lượng cộng chung đang áp dụng cho mọi phần tử trong khối nhưng chưa được ghi vào từng ô dữ liệu nền.

**Câu 11.** Khi cập nhật một phần khối có lazy tag, vì sao phải push?

**Đáp án:** Để đưa giá trị chung xuống các phần tử trước khi sửa riêng một số ô, giữ đúng tổng và tránh áp dụng tag hai lần.

**Câu 12.** Truy vấn tổng trên một khối đầy đủ có lazy tag được tính thế nào?

**Đáp án:** `raw_sum[b] + lazy[b] * block_length`.

**Câu 13.** Phân rã căn bậc hai có luôn tốt hơn Fenwick tree không?

**Đáp án:** Không. Fenwick tree có truy vấn và cập nhật tổng O(log n), thường phù hợp hơn khi có rất nhiều thao tác; sqrt decomposition có lợi thế đơn giản và tùy biến.

**Câu 14.** Nếu mảng thay đổi độ dài, có cần xây lại cấu trúc khối không?

**Đáp án:** Thông thường có, vì số khối và ranh giới khối phụ thuộc vào `n` và `B`.

## Ghi nhớ

- Phân rã căn bậc hai chia mảng thành các khối liên tiếp có kích thước gần `B`.
- Số khối là `K=\lceil n/B\rceil`; phần tử `i` thuộc khối `i//B`.
- Truy vấn đoạn quét phần biên và đọc aggregate của các khối đầy đủ, tốn O(B+n/B).
- Với chi phí hai phần tương đương, chọn `B≈√n` để có truy vấn O(√n).
- Với mô hình có trọng số `aB+bn/B`, chọn `B≈√(bn/a)` rồi làm tròn về số nguyên hợp lệ.
- Block sum cho phép cập nhật điểm O(1); lazy tag mở rộng sang cập nhật cộng đoạn và truy vấn tổng đoạn O(B+n/B).
- Khối cuối có thể ngắn hơn; mọi phép tính biên phải chặn theo độ dài thực tế.
- Chọn B dựa trên chi phí thao tác và workload; so sánh với prefix sum, Fenwick tree và segment tree trước khi quyết định.
