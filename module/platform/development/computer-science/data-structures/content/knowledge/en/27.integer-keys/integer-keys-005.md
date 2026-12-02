# Truy vấn tiền nhiệm, kế nhiệm và phần tử nhỏ nhất theo miền số

## 1. Bài toán truy vấn trên khóa số nguyên

Nhiều hệ thống lưu khóa là số nguyên không âm và cần trả lời các câu hỏi theo thứ tự:

- Phần tử nhỏ nhất hiện có là bao nhiêu?
- Phần tử lớn nhất là bao nhiêu?
- Trong các khóa nhỏ hơn x, khóa lớn nhất là khóa nào?
- Trong các khóa lớn hơn x, khóa nhỏ nhất là khóa nào?
- Thêm hoặc xóa một khóa khỏi tập.

Hai truy vấn ở giữa thường được gọi là **tiền nhiệm (predecessor)** và **kế nhiệm (successor)**:

\[
pred(x)=\max\{y\in S\mid y<x\}
\]

\[
succ(x)=\min\{y\in S\mid y>x\}.
\]

Nếu không có phần tử thỏa điều kiện, kết quả là không tồn tại. Trong bài này, predecessor và successor là truy vấn **nghiêm ngặt**: nếu x đang có trong tập thì pred(x) vẫn nhỏ hơn x, còn succ(x) vẫn lớn hơn x.

Một cây tìm kiếm cân bằng có thể trả lời các truy vấn này trong O(log n). Nhưng khi khóa là số nguyên nằm trong một miền hữu hạn đã biết, ta có thêm thông tin về **kích thước miền khóa** để thiết kế cấu trúc nhanh hơn.

Ký hiệu:

- U: kích thước miền khóa.
- Miền khóa: các số nguyên từ 0 đến U − 1.
- n: số khóa đang được lưu, với 0 ≤ n ≤ U.

**Van Emde Boas tree (vEB tree)** khai thác biểu diễn nhị phân của khóa để hỗ trợ minimum, maximum, predecessor, successor, insert và delete trong O(log log U) thời gian. Đổi lại, phiên bản đầy đủ có thể dùng O(U) bộ nhớ.

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES**, người học xây dựng nền tảng qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; trọng tâm là bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài thuộc chương **Khóa số nguyên** này tập trung vào truy vấn thứ tự trên miền số nguyên hữu hạn và cách chọn cấu trúc theo U và n.

Sau bài học, bạn có thể:

1. Định nghĩa minimum, maximum, predecessor và successor.
2. So sánh direct addressing, bitset, balanced BST và van Emde Boas tree.
3. Phân rã miền khóa thành phần cao và phần thấp.
4. Giải thích vai trò của minimum, maximum, summary và clusters.
5. Cài đặt các thao tác cơ bản của vEB tree.
6. Xử lý miền U không phải lũy thừa của hai bằng cách đệm miền nội bộ.
7. Phân tích đánh đổi O(log log U) thời gian với O(U) bộ nhớ.

## 2. Miền khóa hữu hạn và thứ tự

Một cấu trúc dữ liệu cho khóa số nguyên thường cần biết phạm vi hợp lệ. Ví dụ:

| Miền khóa | U | Ví dụ ứng dụng |
| --- | ---: | --- |
| 0 đến 255 | 256 | Mã byte |
| 0 đến 65.535 | 65.536 | ID 16 bit |
| 0 đến 1.000.000 | 1.000.001 | Mã trạng thái hữu hạn |
| 0 đến 2³² − 1 | 2³² | Không gian ID 32 bit |

Khác với cây tìm kiếm tổng quát, vEB tree dựa vào việc khóa là số nguyên trong một miền có thể phân rã bằng bit. Nó không trực tiếp hỗ trợ khóa chuỗi hoặc khóa tùy ý nếu chưa ánh xạ chúng sang số nguyên.

### 2.1. Tập hay đa tập?

Bài này xây dựng **ordered set**:

- Một khóa chỉ xuất hiện tối đa một lần.
- Insert khóa đã có không làm tăng số phần tử.
- Delete khóa không tồn tại không làm thay đổi cấu trúc.

Nếu ứng dụng cần lưu nhiều bản ghi có cùng khóa, hãy lưu danh sách ID ở mỗi khóa hoặc dùng một cấu trúc đa tập riêng. vEB tree trong bài chỉ quản lý sự tồn tại của khóa nguyên.

### 2.2. Quy ước truy vấn

Với tập:

~~~text
S = {2, 5, 8, 13, 21}
~~~

| Truy vấn | Kết quả | Giải thích |
| --- | ---: | --- |
| minimum | 2 | Khóa nhỏ nhất |
| maximum | 21 | Khóa lớn nhất |
| predecessor(8) | 5 | Khóa lớn nhất nhỏ hơn 8 |
| successor(8) | 13 | Khóa nhỏ nhất lớn hơn 8 |
| predecessor(10) | 8 | 10 không cần tồn tại trong tập |
| successor(10) | 13 | 10 không cần tồn tại trong tập |
| predecessor(2) | không có | 2 là khóa nhỏ nhất |
| successor(21) | không có | 21 là khóa lớn nhất |

Predecessor và successor vẫn có ý nghĩa khi x không nằm trong tập. Điều kiện là kết quả phải nhỏ hơn hoặc lớn hơn x theo đúng định nghĩa.

## 3. Các cách đơn giản để trả lời truy vấn

Trước khi dùng vEB tree, hãy xem các lựa chọn đơn giản hơn.

### 3.1. Mảng đã sắp xếp

Lưu khóa trong một mảng tăng dần:

- Minimum: đọc phần tử đầu, O(1).
- Maximum: đọc phần tử cuối, O(1).
- Predecessor/successor: binary search, O(log n).
- Insert/delete: tìm vị trí O(log n), nhưng dịch phần tử O(n).

Phù hợp khi dữ liệu ít thay đổi hoặc chủ yếu đọc.

### 3.2. Balanced BST

AVL hoặc Red-black tree lưu khóa theo thứ tự:

- Search, insert, delete: O(log n).
- Minimum/maximum: O(log n), hoặc O(1) nếu duy trì con trỏ cực trị.
- Predecessor/successor: O(log n).
- Bộ nhớ: O(n).

Balanced BST không cần biết trước U và thường là lựa chọn tổng quát tốt.

### 3.3. Direct addressing và bitset

Với miền nhỏ, có thể dùng một mảng hoặc bitset có U vị trí. Bit i bằng 1 khi khóa i tồn tại.

- Insert/delete: O(1) thao tác trên một bit.
- Membership: O(1).
- Minimum/maximum: tìm bit 1 đầu/cuối.
- Predecessor/successor: quét bit hoặc word chứa bit.
- Bộ nhớ: U bit nếu dùng bitset.

Nếu dùng machine word w bit, có thể quét từng word và dùng phép tìm bit thấp/cao nhất khác 0. Với miền nhỏ, đây thường là giải pháp rất hiệu quả.

### 3.4. Vì sao cần van Emde Boas tree?

Bitset dùng ít nhất O(U) bit nhưng predecessor/successor có thể phải quét nhiều word nếu không có tầng chỉ mục. Balanced BST dùng O(n) bộ nhớ nhưng truy vấn O(log n). vEB tree khai thác cấu trúc bit của miền để đạt O(log log U) thời gian, với chi phí bộ nhớ phụ thuộc cách cấp phát.

## 4. Phân rã miền khóa thành hai phần

vEB tree hoạt động tốt nhất khi U là lũy thừa của hai:

\[
U=2^b.
\]

Mỗi khóa x có b bit. Ta chia b bit thành hai nhóm:

- Phần cao (high): xác định cluster.
- Phần thấp (low): xác định vị trí bên trong cluster.

Đặt:

\[
lower=\left\lfloor\frac{b}{2}\right\rfloor,\qquad
upper=b-lower.
\]

Kích thước hai miền con:

\[
u_{low}=2^{lower},\qquad
u_{high}=2^{upper}.
\]

Các phép ánh xạ:

\[
high(x)=\left\lfloor\frac{x}{u_{low}}\right\rfloor
\]

\[
low(x)=x\bmod u_{low}
\]

\[
index(h,l)=h\cdot u_{low}+l.
\]

Một vEB node có:

- Một summary lưu những chỉ số cluster đang không rỗng.
- Một cluster cho mỗi giá trị high.
- Mỗi cluster là một vEB node có miền u_low.
- Hai trường min và max lưu cực trị của toàn node.

### 4.1. Ví dụ với U = 16

U = 16 = 2⁴ nên b = 4. Chia 2 bit cao và 2 bit thấp:

~~~text
Khóa x = 1101₂ = 13

high(x) = 11₂ = 3
low(x)  = 01₂ = 1

index(3, 1) = 3 * 4 + 1 = 13
~~~

Miền được chia thành 4 cluster, mỗi cluster có 4 vị trí:

~~~text
Cluster 0:  0  1  2  3
Cluster 1:  4  5  6  7
Cluster 2:  8  9 10 11
Cluster 3: 12 13 14 15
~~~

Khóa 13 nằm ở cluster 3, vị trí thấp 1. Summary lưu cluster nào đang có ít nhất một khóa.

## 5. Cấu trúc và bất biến của một vEB node

Một node có universe size u lưu:

~~~text
VEBNode
  universe_size
  min
  max
  summary
  clusters[]
~~~

Trong node có u > 2:

- min là khóa nhỏ nhất của node.
- max là khóa lớn nhất của node.
- Các khóa còn lại (không gồm min) được lưu trong clusters.
- summary chứa high index của mọi cluster không rỗng.

Điểm quan trọng: **min được lưu riêng và không lặp lại trong cluster**. max được lưu riêng để truy vấn nhanh, nhưng nếu max khác min thì max vẫn được lưu trong cluster như một khóa bình thường.

### 5.1. Bất biến summary

Với mọi cluster i:

\[
cluster[i]\text{ không rỗng}
\iff
i\text{ có trong summary}.
\]

Nếu cluster vừa chuyển từ rỗng sang có phần tử, thêm i vào summary. Nếu cluster vừa trở thành rỗng sau delete, xóa i khỏi summary.

### 5.2. Bất biến min/max

- Node rỗng: min = max = None.
- Node có đúng một khóa: min = max.
- Node có ít nhất hai khóa: min < max.
- Mọi khóa được lưu trong node nằm trong [min, max].

Với u = 2, node chỉ có hai khóa 0 và 1; có thể xử lý trực tiếp mà không cần summary hoặc cluster.

### 5.3. Tại sao lưu min riêng?

Nếu min cũng được lưu trong cluster, các thao tác đệ quy sẽ phức tạp hơn và dễ tạo vòng lặp ở trường hợp cơ sở. Lưu min riêng giúp:

- Minimum trả về trong O(1).
- Khi chèn khóa nhỏ hơn min, chỉ cần hoán đổi min và đưa min cũ vào cluster.
- Khi xóa min, lấy khóa nhỏ nhất tiếp theo từ cluster đầu tiên.

## 6. Truy vấn minimum và maximum

Hai trường min và max được lưu trực tiếp tại mỗi node:

\[
minimum(T)=T.min,\qquad maximum(T)=T.max.
\]

Do đó:

- Minimum: O(1).
- Maximum: O(1).

Đây là một lợi thế quan trọng so với cây tìm kiếm tổng quát nếu ứng dụng hỏi cực trị thường xuyên.

Node rỗng trả None. Không được dùng 0 làm dấu hiệu rỗng vì 0 là một khóa hợp lệ trong miền số.

## 7. Truy vấn successor

Muốn tìm khóa nhỏ nhất lớn hơn x trong một node T:

1. Nếu node rỗng, không có successor.
2. Nếu x < T.min, successor chính là T.min.
3. Tách x thành high và low.
4. Nếu cluster high có phần tử lớn hơn low, successor nằm trong cùng cluster.
5. Nếu không, tìm cluster kế tiếp có phần tử bằng summary.successor(high).
6. Kết quả là phần tử nhỏ nhất của cluster kế tiếp.

### 7.1. Đi trong cùng cluster

Nếu:

\[
cluster[high(x)].max>low(x),
\]

thì cluster hiện tại có khóa lớn hơn low. Ta gọi successor đệ quy trong cluster đó rồi ghép lại:

\[
index(high(x), successor(cluster[high(x)],low(x))).
\]

### 7.2. Đi sang cluster kế tiếp

Nếu cluster hiện tại không có khóa lớn hơn low(x), tìm:

\[
j=successor(summary,high(x)).
\]

Nếu j tồn tại, khóa successor là:

\[
index(j,minimum(cluster[j])).
\]

Nếu summary không có cluster kế tiếp, node không có successor.

### 7.3. Ví dụ

Với U = 16 và tập:

~~~text
S = {1, 3, 4, 8, 11, 13}
~~~

Truy vấn successor(4):

- high(4) = 1, low(4) = 0.
- Cluster 1 có khóa 4 nhưng không có khóa cùng cluster lớn hơn 4.
- Summary tìm cluster kế tiếp là 2.
- Minimum của cluster 2 là 8.
- Kết quả successor(4) = 8.

Truy vấn successor(9):

- high(9) = 2, low(9) = 1.
- Cluster 2 có khóa 8 và 11; có khóa lớn hơn 9 trong cùng cluster.
- Kết quả là 11.

## 8. Truy vấn predecessor

Predecessor đối xứng với successor:

1. Nếu node rỗng, không có predecessor.
2. Nếu x > T.max, predecessor là T.max.
3. Tách x thành high và low.
4. Nếu cluster high có phần tử nhỏ hơn low, tìm predecessor trong cluster đó.
5. Nếu không, tìm cluster trước có phần tử bằng summary.predecessor(high).
6. Nếu không có cluster trước, kiểm tra min của node.
7. Nếu có cluster trước, lấy maximum của cluster đó.

Nếu:

\[
cluster[high(x)].min<low(x),
\]

predecessor nằm trong cùng cluster.

Nếu không, tìm:

\[
j=predecessor(summary,high(x)).
\]

Nếu j tồn tại, kết quả:

\[
index(j,maximum(cluster[j])).
\]

Nếu không có cluster trước, min của node là predecessor khi x > min; nếu x = min thì không tồn tại.

## 9. Chèn khóa

Khi chèn x vào node:

1. Nếu node rỗng, đặt min = max = x.
2. Nếu x trùng min hoặc max, không thay đổi.
3. Nếu x < min, hoán đổi x với min; khóa min cũ cần được đưa xuống các cluster.
4. Nếu u > 2, tính high và low.
5. Nếu cluster high đang rỗng, thêm high vào summary.
6. Chèn low vào cluster high.
7. Nếu x > max hiện tại, cập nhật max = x.

Vì min được lưu riêng, khi một khóa mới nhỏ hơn min, ta giữ khóa mới tại min và chuyển min cũ vào cấu trúc con.

### 9.1. Ví dụ

Ban đầu:

~~~text
S = {5, 9, 14}
min = 5
max = 14
~~~

Chèn 2:

- 2 nhỏ hơn min, nên min mới = 2.
- Khóa min cũ 5 được đưa vào cluster tương ứng.
- max vẫn là 14.

Tập mới là {2, 5, 9, 14}.

## 10. Xóa khóa

Delete cần xử lý riêng các trường hợp:

- Node chỉ có một khóa.
- Universe có kích thước 2.
- Khóa cần xóa chính là min.
- Cluster vừa trở thành rỗng.
- Khóa cần xóa chính là max.

### 10.1. Xóa khi node chỉ có một khóa

Nếu min = max, xóa khóa đó sẽ làm node rỗng:

\[
min=max=None.
\]

### 10.2. Xóa min ở node lớn hơn

Nếu xóa min:

1. Lấy cluster đầu tiên không rỗng: i = summary.min.
2. Lấy khóa nhỏ nhất trong cluster i.
3. Ghép i và low để tạo khóa mới.
4. Đặt khóa đó làm min mới.
5. Xóa low vừa lấy khỏi cluster i.
6. Nếu cluster i rỗng, xóa i khỏi summary.

Đây là cách đưa phần tử nhỏ nhất tiếp theo từ cluster lên trường min.

### 10.3. Cập nhật max

Nếu khóa bị xóa là max:

- Nếu summary rỗng sau khi xóa, max mới bằng min.
- Nếu summary còn cluster, lấy cluster có chỉ số lớn nhất và maximum của cluster đó để ghép thành max mới.

Nếu xóa một khóa không phải max, trường max giữ nguyên.

## 11. Trường hợp cơ sở U = 2

Khi universe chỉ có hai khóa 0 và 1, không cần phân rã tiếp:

- Node rỗng: min = max = None.
- Có một khóa: min = max bằng khóa đó.
- Có cả hai khóa: min = 0, max = 1.

Insert và delete chỉ cập nhật hai trường. Successor(0) là 1 nếu 1 tồn tại; predecessor(1) là 0 nếu 0 tồn tại.

Đây là điểm dừng của đệ quy. Mỗi lần phân rã, kích thước universe của các node con giảm theo căn bậc hai, nên số tầng là O(log log U).

## 12. Cài đặt van Emde Boas tree bằng Python

Ta triển khai một ordered set cho miền [0, U):

- U là số nguyên dương do người dùng cung cấp.
- Miền nội bộ được đệm lên lũy thừa của hai gần nhất nếu cần.
- Các khóa đệm không được phép chèn hoặc truy vấn qua API công khai.
- Mỗi node cấp phát đầy đủ summary và các cluster con.
- Minimum và maximum được lưu riêng; minimum không bị lặp trong cluster.

Phiên bản này ưu tiên làm rõ thuật toán. Việc cấp phát đầy đủ giúp cấu trúc và chứng minh đơn giản, nhưng giới hạn U thực tế trong Python.

### 12.1. Lớp node

~~~python
class _VEBNode:
    def __init__(self, universe_size):
        if universe_size < 1 or (
            universe_size & (universe_size - 1)
        ) != 0:
            raise ValueError("universe_size nội bộ phải là lũy thừa của hai")

        self.u = universe_size
        self.min = None
        self.max = None

        if self.u <= 2:
            self.lower_bits = 0
            self.lower_size = 1
            self.upper_size = 1
            self.summary = None
            self.clusters = None
            return

        bits = self.u.bit_length() - 1
        self.lower_bits = bits // 2
        upper_bits = bits - self.lower_bits
        self.lower_size = 1 << self.lower_bits
        self.upper_size = 1 << upper_bits

        self.summary = _VEBNode(self.upper_size)
        self.clusters = [
            _VEBNode(self.lower_size)
            for _ in range(self.upper_size)
        ]

    def _high(self, value):
        return value >> self.lower_bits

    def _low(self, value):
        return value & (self.lower_size - 1)

    def _index(self, high, low):
        return (high << self.lower_bits) | low

    def contains(self, value):
        if self.min is None:
            return False
        if value == self.min or value == self.max:
            return True
        if self.u <= 2:
            return False

        high = self._high(value)
        low = self._low(value)
        return self.clusters[high].contains(low)

    def insert(self, value):
        if self.min is None:
            self.min = self.max = value
            return

        if value == self.min or value == self.max:
            return

        if value < self.min:
            value, self.min = self.min, value

        if self.u > 2:
            high = self._high(value)
            low = self._low(value)
            cluster = self.clusters[high]

            if cluster.min is None:
                self.summary.insert(high)
            cluster.insert(low)

        if value > self.max:
            self.max = value

    def minimum(self):
        return self.min

    def maximum(self):
        return self.max

    def successor(self, value):
        if self.min is None:
            return None
        if value < self.min:
            return self.min
        if value >= self.max:
            return None

        if self.u <= 2:
            if value == 0 and self.max == 1:
                return 1
            return None

        high = self._high(value)
        low = self._low(value)
        cluster = self.clusters[high]

        if cluster.max is not None and low < cluster.max:
            offset = cluster.successor(low)
            return self._index(high, offset)

        next_cluster = self.summary.successor(high)
        if next_cluster is None:
            return None

        offset = self.clusters[next_cluster].min
        return self._index(next_cluster, offset)

    def predecessor(self, value):
        if self.min is None:
            return None
        if value <= self.min:
            return None
        if value > self.max:
            return self.max

        if self.u <= 2:
            if value == 1 and self.min == 0:
                return 0
            return None

        high = self._high(value)
        low = self._low(value)
        cluster = self.clusters[high]

        if cluster.min is not None and low > cluster.min:
            offset = cluster.predecessor(low)
            return self._index(high, offset)

        previous_cluster = self.summary.predecessor(high)
        if previous_cluster is None:
            if value > self.min:
                return self.min
            return None

        offset = self.clusters[previous_cluster].max
        return self._index(previous_cluster, offset)

    def delete(self, value):
        if self.min == self.max:
            self.min = self.max = None
            return

        if self.u == 2:
            if value == 0:
                self.min = self.max = 1
            else:
                self.min = self.max = 0
            return

        if value == self.min:
            first_cluster = self.summary.min
            value = self._index(
                first_cluster,
                self.clusters[first_cluster].min,
            )
            self.min = value

        high = self._high(value)
        low = self._low(value)
        cluster = self.clusters[high]
        cluster.delete(low)

        if cluster.min is None:
            self.summary.delete(high)
            if value == self.max:
                if self.summary.max is None:
                    self.max = self.min
                else:
                    last_cluster = self.summary.max
                    self.max = self._index(
                        last_cluster,
                        self.clusters[last_cluster].max,
                    )
        elif value == self.max:
            self.max = self._index(high, cluster.max)

    def validate(self):
        def inspect(node):
            if node.u <= 2:
                if node.min is None:
                    if node.max is not None:
                        raise AssertionError("node rỗng có max")
                    return []
                if node.min == node.max:
                    if not 0 <= node.min < node.u:
                        raise AssertionError("khóa cơ sở ngoài miền")
                    return [node.min]
                if node.u != 2 or (node.min, node.max) != (0, 1):
                    raise AssertionError("node U=2 sai min/max")
                return [0, 1]

            summary_values = inspect(node.summary)
            nonempty_clusters = []
            values = []

            for high, cluster in enumerate(node.clusters):
                low_values = inspect(cluster)
                if low_values:
                    nonempty_clusters.append(high)
                    values.extend(
                        node._index(high, low)
                        for low in low_values
                    )

            if summary_values != nonempty_clusters:
                raise AssertionError("summary không khớp cluster")

            if node.min is None:
                if node.max is not None or values:
                    raise AssertionError("node rỗng có dữ liệu con")
                return []

            if node.max is None:
                raise AssertionError("node có min nhưng thiếu max")

            all_values = [node.min] + values
            if any(value < 0 or value >= node.u for value in all_values):
                raise AssertionError("khóa nằm ngoài universe của node")
            if min(all_values) != node.min:
                raise AssertionError("min không phải khóa nhỏ nhất")
            if max(all_values) != node.max:
                raise AssertionError("max không phải khóa lớn nhất")
            if any(value <= node.min for value in values):
                raise AssertionError("min bị lưu lặp trong cluster")
            return sorted(all_values)

        return inspect(self)
~~~

### 12.2. Lớp API công khai

~~~python
class VanEmdeBoasTree:
    def __init__(self, universe_size):
        if type(universe_size) is not int or universe_size < 1:
            raise ValueError("universe_size phải là số nguyên dương")

        self.universe_size = universe_size
        self.internal_universe = 1 << (universe_size - 1).bit_length()
        self._root = _VEBNode(self.internal_universe)
        self._size = 0

    def _check_key(self, key):
        if type(key) is not int:
            raise TypeError("key phải là số nguyên")
        if not 0 <= key < self.universe_size:
            raise ValueError("key nằm ngoài miền [0, U)")

    def __len__(self):
        return self._size

    @property
    def minimum(self):
        return self._root.minimum()

    @property
    def maximum(self):
        return self._root.maximum()

    def contains(self, key):
        self._check_key(key)
        return self._root.contains(key)

    def insert(self, key):
        self._check_key(key)
        if self._root.contains(key):
            return False
        self._root.insert(key)
        self._size += 1
        return True

    def delete(self, key):
        self._check_key(key)
        if not self._root.contains(key):
            return False
        self._root.delete(key)
        self._size -= 1
        return True

    def successor(self, key):
        self._check_key(key)
        return self._root.successor(key)

    def predecessor(self, key):
        self._check_key(key)
        return self._root.predecessor(key)

    def validate(self):
        values = self._root.validate()
        if len(values) != self._size:
            raise AssertionError("size không khớp số khóa")
        if any(
            value < 0 or value >= self.universe_size
            for value in values
        ):
            raise AssertionError("khóa đệm lọt vào miền người dùng")
        if len(self) == 0:
            if self.minimum is not None or self.maximum is not None:
                raise AssertionError("tree rỗng có cực trị")
        elif (
            self.minimum != values[0]
            or self.maximum != values[-1]
        ):
            raise AssertionError("min/max công khai không khớp tập khóa")
        return True
~~~

Lớp công khai kiểm tra miền khóa trước khi gọi node nội bộ. Nhờ đó, các vị trí đệm khi U không phải lũy thừa của hai không bao giờ xuất hiện trong tập người dùng.

## 13. Ví dụ sử dụng

~~~python
tree = VanEmdeBoasTree(universe_size=16)

for key in [1, 3, 4, 8, 11, 13]:
    assert tree.insert(key) is True

assert len(tree) == 6
assert tree.minimum == 1
assert tree.maximum == 13

assert tree.predecessor(4) == 3
assert tree.successor(4) == 8
assert tree.predecessor(9) == 8
assert tree.successor(9) == 11

# Truy vấn khóa không tồn tại vẫn hợp lệ.
assert tree.contains(9) is False

# Insert trùng không tăng kích thước.
assert tree.insert(8) is False
assert len(tree) == 6

# Xóa min, max và khóa ở giữa.
assert tree.delete(1) is True
assert tree.delete(13) is True
assert tree.delete(4) is True
assert tree.minimum == 3
assert tree.maximum == 11
assert tree.validate()

# Xóa khóa không tồn tại không đổi tập.
assert tree.delete(4) is False
assert len(tree) == 3
~~~

### 13.1. Miền không phải lũy thừa của hai

Nếu U = 10, miền công khai là [0, 10). Cấu trúc nội bộ được đệm lên 16, nhưng khóa 10 đến 15 vẫn không hợp lệ:

~~~python
small = VanEmdeBoasTree(universe_size=10)
for key in [0, 3, 9]:
    small.insert(key)

assert small.minimum == 0
assert small.maximum == 9
assert small.successor(3) == 9
assert small.predecessor(9) == 3
assert small.validate()

try:
    small.insert(10)
except ValueError:
    pass
else:
    raise AssertionError("khóa bằng U phải bị từ chối")
~~~

Đệm universe không làm thay đổi định nghĩa của miền người dùng. Nó chỉ giúp các phép high/low hoạt động trên số bit cân đối.

Với U = 1, miền chỉ có khóa 0 và node gốc là trường hợp cơ sở:

~~~python
single = VanEmdeBoasTree(universe_size=1)
assert single.minimum is None
assert single.insert(0) is True
assert single.minimum == 0
assert single.maximum == 0
assert single.successor(0) is None
assert single.predecessor(0) is None
assert single.delete(0) is True
assert single.validate()
~~~

## 14. Kiểm tra bằng mô hình set chính xác

Trong kiểm thử, một Python set là oracle đơn giản để xác minh mọi truy vấn. Ta có thể tạo chuỗi thao tác và so sánh kết quả:

~~~python
def check_against_set(universe_size, operations):
    tree = VanEmdeBoasTree(universe_size)
    reference = set()

    for operation, key in operations:
        if operation == "insert":
            expected = key not in reference
            assert tree.insert(key) == expected
            reference.add(key)

        elif operation == "delete":
            expected = key in reference
            assert tree.delete(key) == expected
            reference.discard(key)

        elif operation == "contains":
            assert tree.contains(key) == (key in reference)

        elif operation == "successor":
            candidates = [value for value in reference if value > key]
            expected = min(candidates) if candidates else None
            assert tree.successor(key) == expected

        elif operation == "predecessor":
            candidates = [value for value in reference if value < key]
            expected = max(candidates) if candidates else None
            assert tree.predecessor(key) == expected

        assert tree.minimum == (min(reference) if reference else None)
        assert tree.maximum == (max(reference) if reference else None)
        assert len(tree) == len(reference)
        assert tree.validate()
~~~

Đoạn kiểm thử dùng phép quét trên set nên chậm hơn cấu trúc được kiểm tra; điều đó không quan trọng vì nó chỉ là oracle cho test. Nên tạo thao tác bao gồm xóa min, xóa max, xóa khóa duy nhất, chèn lại khóa đã xóa và truy vấn predecessor/successor ở biên.

## 15. Vì sao thời gian là O(log log U)?

Mỗi node có universe size u. Sau khi phân rã, summary và mỗi cluster có universe size xấp xỉ \(\sqrt{u}\).

Số lần phân rã cho tới khi universe còn tối đa 2:

\[
u,\sqrt{u},u^{1/4},u^{1/8},\ldots
\]

Đặt \(u=2^b\). Số tầng là số lần chia đôi số bit b cho tới khi còn một bit:

\[
O(\log b)=O(\log\log u).
\]

### 15.1. Vì sao một thao tác chỉ đi theo một nhánh đệ quy?

Đây là điểm quan trọng trong phân tích:

- Insert: nếu cluster đang rỗng, thao tác chèn chỉ số cluster vào summary có thể đệ quy; bản thân cluster rỗng nhận phần low trong O(1). Nếu cluster không rỗng, không cần cập nhật summary và chỉ insert đệ quy vào cluster.
- Delete: nếu cluster trở thành rỗng, cluster vừa xóa chỉ có một khóa nên xóa trong O(1), còn summary được cập nhật đệ quy. Nếu cluster vẫn còn khóa, chỉ delete đệ quy trong cluster.
- Successor: nếu có đáp án trong cùng cluster, đi đệ quy vào cluster; nếu không, tìm cluster kế tiếp trong summary.
- Predecessor: đối xứng với successor.

Vì mỗi tầng chỉ có một lời gọi đệ quy không hằng số, ta có:

\[
T(u)=T(\sqrt{u})+O(1)=O(\log\log u).
\]

Do đó, với U là universe size:

| Thao tác | Thời gian worst-case |
| --- | --- |
| Minimum | O(1) |
| Maximum | O(1) |
| Contains | O(log log U) |
| Insert | O(log log U) |
| Delete | O(log log U) |
| Successor | O(log log U) |
| Predecessor | O(log log U) |

Đây là cận worst-case của vEB tree chuẩn với universe phân rã như trên; không phải O(log log n). Khi tập rất thưa nhưng U rất lớn, log log U vẫn phụ thuộc miền khóa.

## 16. Bộ nhớ và chi phí khởi tạo

Phiên bản trong bài cấp phát tất cả cluster con ở mọi node. Tổng số node trong toàn cấu trúc là O(U), vì:

- Mỗi node có summary và các cluster.
- Tổng số vị trí ở các tầng phân rã được chặn bởi một hằng số nhân với U.
- Mỗi node chỉ giữ một lượng metadata hằng số ngoài các liên kết con.

Vì vậy:

- Bộ nhớ: O(U).
- Thời gian khởi tạo phiên bản dense: O(U).
- Thao tác cập nhật/truy vấn: O(log log U).

Đây là đánh đổi lớn nhất. Nếu U = 2³², cấp phát toàn bộ cấu trúc trong Python là không thực tế dù n có thể chỉ vài nghìn khóa.

### 16.1. Vì sao không thể chỉ nhìn n?

Giả sử có 1.000 khóa:

- Nếu khóa nằm trong [0, 4.096), vEB dense có thể là lựa chọn hợp lý.
- Nếu khóa nằm trong [0, 2³²), cùng n nhưng universe lớn hơn rất nhiều; cấp phát O(U) không phù hợp.

Khi miền khóa rộng và tập thưa, balanced BST hoặc y-fast trie thường thực tế hơn.

### 16.2. Sparse vEB và y-fast trie

Có các biến thể dùng cấp phát lười (lazy allocation) để không tạo cluster rỗng. Chúng giảm chi phí thực tế khi tập thưa, nhưng phải quản lý vòng đời node và metadata phức tạp hơn; không nên gán luôn cận O(U) của bản dense cho chúng.

**Y-fast trie** kết hợp trie trên đại diện với các cấu trúc nhỏ trong bucket để đạt O(log log U) thời gian kỳ vọng và O(n) bộ nhớ trong mô hình chuẩn. Đây là lựa chọn đáng cân nhắc khi cần tốc độ theo miền số nhưng không thể trả O(U) bộ nhớ.

## 17. So sánh các cấu trúc cho predecessor/successor

| Cấu trúc | Minimum/maximum | Predecessor/successor | Bộ nhớ |
| --- | --- | --- | --- |
| Mảng chưa sắp xếp | O(n) | O(n) | O(n) |
| Mảng đã sắp xếp | O(1) | O(log n) | O(n) |
| Balanced BST | O(log n), hoặc O(1) với con trỏ cực trị | O(log n) | O(n) |
| Bitset/direct addressing | Tìm bit/word | Quét bit hoặc word; có thể tăng tốc bằng tầng chỉ mục | O(U) bit |
| vEB dense | O(1) | O(log log U) | O(U) node/metadata |
| Y-fast trie | O(log log U) theo cấu hình chuẩn | O(log log U) kỳ vọng | O(n) |

Không có cấu trúc tốt nhất trong mọi tình huống:

- U nhỏ và đặc: bitset rất đơn giản và nhanh.
- Cần hỗ trợ khóa tổng quát, U không biết trước: balanced BST.
- U hữu hạn, đủ nhỏ để cấp phát và cần predecessor/successor nhanh: vEB.
- U rất lớn nhưng n nhỏ: y-fast trie hoặc cấu trúc thưa phù hợp.

## 18. Những điểm cần cẩn thận khi triển khai

### 18.1. Integer âm

vEB chuẩn trong bài chỉ nhận khóa không âm. Nếu miền gốc là [L, R], có thể ánh xạ:

\[
key'=key-L
\]

với universe size \(U=R-L+1\). Cần kiểm tra tràn số nếu dùng kiểu số nguyên có độ rộng cố định.

### 18.2. U không phải lũy thừa của hai

Đệm lên lũy thừa hai tiếp theo giúp phân rã bit đơn giản. API phải giữ U gốc để từ chối mọi khóa ngoài [0, U), như lớp wrapper đã làm.

### 18.3. Truy vấn khóa ngoài miền

Trong cài đặt này, predecessor/successor yêu cầu x nằm trong miền [0, U). Nếu ứng dụng muốn hỏi predecessor(U) hoặc successor(-1), hãy mở rộng hợp đồng API và xử lý hai trường hợp biên rõ ràng thay vì đưa giá trị ngoài miền vào phép high/low.

### 18.4. Khóa trùng

vEB tree quản lý tập khóa. Insert trùng trả False; delete khóa vắng mặt trả False. Nếu bỏ kiểm tra trùng ở wrapper, thao tác nội bộ có thể làm sai giả định về min riêng và cluster.

### 18.5. Python và giới hạn cấp phát

Mặc dù U = 2³² hợp lệ về mặt toán học, phiên bản dense không thể tạo hàng tỷ node Python. Cần đánh giá memory trước khi khởi tạo, hoặc dùng cấu trúc thưa/y-fast trie/thư viện chuyên dụng.

## 19. Ứng dụng thực tế

### 19.1. Quản lý ID khả dụng

Một dịch vụ cấp ID trong một miền hữu hạn cần tìm ID trống kế tiếp hoặc ID đã cấp gần nhất trước một mốc. Predecessor/successor giúp tìm vị trí trống hoặc phần tử lân cận theo thứ tự.

### 19.2. Lịch và slot thời gian rời rạc

Nếu thời gian được ánh xạ thành số slot nguyên, hệ thống có thể tìm slot đã đặt gần nhất trước/sau một slot, hoặc slot khả dụng nhỏ nhất. Với U nhỏ, bitset có thể đủ; với yêu cầu truy vấn nhanh trên miền lớn, có thể cân nhắc vEB.

### 19.3. Bộ cấp phát tài nguyên

Một pool tài nguyên có ID nguyên hữu hạn có thể cần tìm ID nhỏ nhất đang rảnh hoặc predecessor/successor để duyệt các vùng ID liên tiếp. Cấu trúc được chọn phải cân nhắc mật độ sử dụng và khả năng mở rộng U.

### 19.4. Sự kiện theo timestamp nguyên

Nếu timestamp đã được lượng tử hóa thành tick nguyên trong một khoảng hữu hạn, predecessor/successor có thể tìm sự kiện trước/sau một tick. Nếu timestamp là số 64 bit rất thưa, balanced BST hoặc y-fast trie thường phù hợp hơn dense vEB.

## 20. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách tránh |
| --- | --- | --- |
| Nhầm predecessor/successor bao gồm chính x | Trả lại x khi x tồn tại | Ghi rõ truy vấn strict hay inclusive |
| Không kiểm tra miền khóa | Index cluster ngoài phạm vi | Kiểm tra 0 ≤ x < U ở API |
| Dùng 0 làm dấu hiệu node rỗng | Không lưu được khóa 0 | Dùng None hoặc cờ rỗng riêng |
| Lưu min cả ở node và cluster | Dễ trùng khóa, sai delete | Giữ min riêng theo bất biến vEB |
| Quên thêm cluster vào summary khi cluster rỗng | Successor/predecessor bỏ sót cluster | Cập nhật summary ở chuyển trạng thái rỗng/nonempty |
| Quên xóa cluster khỏi summary khi cluster rỗng | Summary trỏ tới cluster rỗng | Xóa summary entry sau delete cuối cùng |
| Xóa min nhưng không lấy min cluster đầu tiên | Mất cực trị hoặc min sai | Nâng cluster đầu tiên lên trường min |
| Xóa max mà không tính lại | Maximum sai | Lấy max của cluster cuối hoặc min |
| Xử lý sai universe 2 | Lỗi đệ quy vô hạn hoặc cực trị sai | Dùng trường hợp cơ sở riêng |
| Chia bit sai khi số bit lẻ | high/low không phủ đúng miền | Tính lower_bits và upper_bits riêng |
| Cho rằng O(log log U) là O(log log n) | Dự toán sai với tập thưa | Phân biệt universe U và số khóa n |
| Bỏ qua O(U) bộ nhớ của bản dense | Cạn RAM khi U lớn | Chọn bitset, BST, sparse vEB hoặc y-fast |
| Cho phép khóa đệm sau padding | Tập chứa khóa ngoài miền gốc | Wrapper phải kiểm tra U ban đầu |

## 21. Mini project: bộ quản lý slot nguyên

**Bối cảnh:** Một hệ thống đặt lịch chia ngày thành các slot nguyên từ 0 đến U − 1. Hệ thống cần đánh dấu slot đã sử dụng, tìm slot đã đặt gần nhất trước một mốc, tìm slot kế tiếp sau một mốc và xóa slot khi hủy đặt.

### 21.1. Yêu cầu

- Khởi tạo universe U.
- Insert một slot đã đặt.
- Delete slot khi hủy.
- Trả slot nhỏ nhất và lớn nhất đã đặt.
- Tìm predecessor/successor của một slot.
- Từ chối slot ngoài [0, U).
- Xử lý chèn trùng và xóa slot vắng mặt.

### 21.2. Bất biến

- Mỗi slot chỉ xuất hiện một lần.
- min/max của mỗi node đúng với các slot trong node.
- min được lưu riêng, không nằm trong cluster.
- Summary chứa đúng chỉ số các cluster không rỗng.
- Khi cluster rỗng, nó không còn trong summary.
- Các khóa nội bộ đều thuộc miền padded universe; khóa công khai phải thuộc U gốc.

### 21.3. Dữ liệu thử

~~~python
slots = VanEmdeBoasTree(universe_size=96)

for slot in [4, 9, 18, 31, 44, 72, 90]:
    slots.insert(slot)

assert slots.minimum == 4
assert slots.maximum == 90
assert slots.predecessor(31) == 18
assert slots.successor(31) == 44

slots.delete(44)
assert slots.successor(31) == 72
assert slots.validate()
~~~

### 21.4. Tiêu chí hoàn thành

Project đạt yêu cầu khi mọi truy vấn khớp với một set tham chiếu, min/max luôn đúng sau insert/delete, summary đồng bộ với cluster và báo cáo nêu rõ bộ nhớ O(U) của bản dense.

## 22. Bài tập tự luyện và gợi ý

### Bài 1 — Định nghĩa predecessor

Với S = {2, 5, 8, 13}, predecessor(8) là gì?

**Gợi ý:** 5.

### Bài 2 — Định nghĩa successor

Với S = {2, 5, 8, 13}, successor(8) là gì?

**Gợi ý:** 13.

### Bài 3 — Khóa không tồn tại

Với S = {2, 5, 8, 13}, successor(6) là gì?

**Gợi ý:** 8.

### Bài 4 — Cực trị

Minimum và maximum của tập rỗng được biểu diễn thế nào trong bài?

**Gợi ý:** None.

### Bài 5 — Miền khóa

Nếu U = 100, khóa hợp lệ lớn nhất là bao nhiêu?

**Gợi ý:** 99.

### Bài 6 — Phân rã bit

Với U = 16, có bao nhiêu bit và chia high/low thế nào?

**Gợi ý:** 4 bit, 2 bit high và 2 bit low.

### Bài 7 — Ghép khóa

Với lower_size = 4, high = 3, low = 1, index là bao nhiêu?

**Gợi ý:** 3 × 4 + 1 = 13.

### Bài 8 — Summary

Summary lưu thông tin gì?

**Gợi ý:** Các chỉ số cluster đang không rỗng.

### Bài 9 — Min riêng

Vì sao min không được lưu lặp trong cluster?

**Gợi ý:** Giúp truy vấn cực trị và xử lý insert/delete đơn giản, tránh trùng khóa.

### Bài 10 — Insert min

Nếu chèn khóa nhỏ hơn min hiện tại, điều gì xảy ra?

**Gợi ý:** Khóa mới thành min; min cũ được đưa vào cluster.

### Bài 11 — Delete min

Làm sao tìm min mới sau khi xóa min?

**Gợi ý:** Lấy min của cluster đầu tiên không rỗng.

### Bài 12 — Delete max

Nếu cluster chứa max vừa rỗng, lấy max mới ở đâu?

**Gợi ý:** Cluster cuối còn trong summary; nếu không có cluster, max = min.

### Bài 13 — Universe cơ sở

Với U = 2, successor(0) là gì khi cả 0 và 1 tồn tại?

**Gợi ý:** 1.

### Bài 14 — Độ sâu

Vì sao số tầng vEB là O(log log U)?

**Gợi ý:** Mỗi tầng giảm số bit của universe khoảng một nửa.

### Bài 15 — Thời gian

Successor trong vEB tree có worst-case time bao nhiêu?

**Gợi ý:** O(log log U).

### Bài 16 — Bộ nhớ

Phiên bản dense vEB tree dùng bao nhiêu bộ nhớ?

**Gợi ý:** O(U).

### Bài 17 — Universe và cardinality

U và n khác nhau thế nào?

**Gợi ý:** U là số khóa có thể có; n là số khóa đang được lưu.

### Bài 18 — Tập thưa

Nếu U = 2³² nhưng chỉ có 100 khóa, dense vEB có phù hợp không?

**Gợi ý:** Không, vì bộ nhớ O(U); cân nhắc balanced BST hoặc y-fast trie.

### Bài 19 — Padding

Nếu U = 10, internal universe được đệm lên bao nhiêu?

**Gợi ý:** 16; nhưng khóa 10–15 vẫn bị API từ chối.

### Bài 20 — Chọn cấu trúc

Khi nào bitset là lựa chọn đơn giản hơn vEB?

**Gợi ý:** Khi U nhỏ và có thể chấp nhận O(U) bit với thao tác bit/word nhanh.

## 23. Checklist và tổng kết

Trước khi chọn hoặc triển khai cấu trúc truy vấn trên miền số, hãy kiểm:

1. **Universe:** U có hữu hạn và được xác định rõ?
2. **Domain:** khóa có thuộc [0, U)?
3. **Semantics:** predecessor/successor là strict hay inclusive?
4. **Duplicates:** cấu trúc là set hay multiset?
5. **Decomposition:** high/low có ghép lại đúng khóa ban đầu?
6. **Base case:** U = 1 và U = 2 có xử lý riêng?
7. **Minimum:** min có được lưu riêng và không lặp trong cluster?
8. **Summary:** summary có đúng tập cluster không rỗng?
9. **Insert:** cluster chuyển rỗng sang có dữ liệu có cập nhật summary?
10. **Delete:** cluster chuyển có dữ liệu sang rỗng có xóa summary?
11. **Extrema:** min/max có đúng sau mọi cập nhật?
12. **Padding:** khóa đệm có bị chặn ở API?
13. **Complexity:** có phân biệt O(log log U) với O(log log n)?
14. **Memory:** O(U) của bản dense có phù hợp?
15. **Alternative:** bitset, balanced BST hoặc y-fast trie có phù hợp hơn?
16. **Testing:** đã đối chiếu predecessor/successor với set chính xác?

### Những điểm cần nhớ

- Predecessor(x) là khóa lớn nhất nhỏ hơn x; successor(x) là khóa nhỏ nhất lớn hơn x.
- vEB tree phù hợp với khóa nguyên trong universe hữu hạn.
- Mỗi node lưu min/max, summary và các cluster.
- Khóa được tách thành high và low; summary theo dõi cluster không rỗng.
- Minimum được lưu riêng, không lặp trong cluster.
- Insert/delete phải đồng bộ summary khi cluster chuyển rỗng/nonempty.
- Minimum và maximum O(1); predecessor, successor, insert, delete và contains O(log log U).
- Bản dense dùng O(U) bộ nhớ và O(U) thời gian khởi tạo.
- Khi U rất lớn nhưng n nhỏ, cân nhắc balanced BST, sparse variant hoặc y-fast trie.
- Padding chỉ phục vụ phân rã nội bộ; API vẫn phải chặn khóa ngoài miền gốc.

**Kết luận:** Truy vấn tiền nhiệm, kế nhiệm và cực trị tận dụng được miền khóa số nguyên hữu hạn để chạy nhanh hơn cây tìm kiếm tổng quát. Van Emde Boas tree phân rã khóa thành phần high/low, dùng summary theo dõi cluster không rỗng và lưu min/max trực tiếp ở mỗi node. Nhờ mỗi thao tác chỉ đi theo một nhánh đệ quy ở mỗi tầng, các truy vấn và cập nhật đạt O(log log U), còn minimum/maximum đạt O(1). Phiên bản dense đổi tốc độ lấy O(U) bộ nhớ, vì vậy quyết định cuối cùng phải dựa trên cả kích thước miền U lẫn số khóa thực tế n.
