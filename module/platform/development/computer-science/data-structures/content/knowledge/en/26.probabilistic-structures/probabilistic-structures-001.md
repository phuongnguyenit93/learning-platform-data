# Đánh đổi độ chính xác lấy bộ nhớ hoặc tốc độ

## 1. Vì sao cần cấu trúc dữ liệu xác suất?

Một hệ thống có thể phải xử lý hàng triệu hoặc hàng tỷ bản ghi, trong khi bộ nhớ và thời gian truy vấn đều có giới hạn. Nếu lưu toàn bộ dữ liệu chính xác, cấu trúc truyền thống có thể tốn nhiều RAM, nhiều lượt truy cập hoặc nhiều thời gian để cập nhật.

**Cấu trúc dữ liệu xác suất (probabilistic data structure)** dùng một lượng bộ nhớ nhỏ hơn hoặc thao tác nhanh hơn bằng cách chấp nhận một dạng sai số có thể mô tả và kiểm soát. Thay vì lưu mọi chi tiết của dữ liệu, nó giữ một bản tóm tắt (summary) đủ để trả lời một số loại truy vấn.

Ví dụ:

- Bloom Filter trả lời nhanh một phần tử có thể đã xuất hiện hay chắc chắn chưa xuất hiện.
- Count-Min Sketch ước lượng tần suất của khóa trong luồng dữ liệu.
- HyperLogLog ước lượng số phần tử phân biệt mà không lưu toàn bộ tập.
- Reservoir Sampling giữ một mẫu ngẫu nhiên có kích thước cố định từ luồng không biết trước độ dài.
- MinHash ước lượng độ tương đồng Jaccard giữa hai tập.

Các cấu trúc này không thay thế mọi cấu trúc chính xác. Chúng phù hợp khi ứng dụng có thể chấp nhận loại sai số cụ thể và biết cách xử lý kết quả xấp xỉ.

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES**, người học xây dựng nền tảng qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; trọng tâm là bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài thuộc chương **Cấu trúc xác suất** này giới thiệu cách các bản tóm tắt xác suất đổi một phần độ chính xác lấy bộ nhớ hoặc tốc độ.

Sau bài học, bạn có thể:

1. Phân biệt cấu trúc xấp xỉ với thuật toán ngẫu nhiên vẫn trả kết quả chính xác.
2. Nhận diện false positive, false negative, overestimate và sai số thống kê.
3. Chọn cấu trúc theo loại truy vấn và hợp đồng sai số.
4. Ước lượng bộ nhớ và tham số của Bloom Filter, Count-Min Sketch và HyperLogLog.
5. Giải thích Reservoir Sampling và MinHash.
6. Xác định khi nào cần lưu dữ liệu chính xác bên cạnh bản tóm tắt.
7. Đánh giá trade-off bằng workload, phân phối dữ liệu và ngưỡng sai số thực tế.

## 2. Hai nhóm thuật toán xác suất cần phân biệt

Không phải thuật toán có dùng ngẫu nhiên nào cũng trả kết quả gần đúng.

### 2.1. Thuật toán ngẫu nhiên nhưng vẫn chính xác

Một thuật toán có thể dùng random để chọn pivot, thứ tự xử lý hoặc cấu trúc nội bộ, nhưng nếu chạy đúng thì kết quả vẫn chính xác. Ví dụ randomized quicksort sắp xếp chính xác; random chỉ ảnh hưởng thời gian chạy.

### 2.2. Cấu trúc dữ liệu xấp xỉ

Một cấu trúc dữ liệu xác suất thường nén thông tin và không thể trả lời mọi câu hỏi chính xác. Nó có một hợp đồng sai số:

- Có thể có câu trả lời dương tính giả nhưng không có âm tính giả.
- Có thể chỉ ước lượng tần suất theo một chiều sai số.
- Có thể ước lượng số lượng với sai số tương đối.
- Có thể trả về một mẫu đại diện ngẫu nhiên thay vì toàn bộ dữ liệu.

Điều quan trọng là xác định rõ loại sai số nào được phép trước khi chọn cấu trúc.

## 3. Đọc hợp đồng sai số

Một mô tả như “độ chính xác 99%” thường chưa đủ. Cần hỏi:

1. Truy vấn nào được hỗ trợ?
2. Sai số có thể xảy ra theo hướng nào?
3. Sai số được đo tuyệt đối hay tương đối?
4. Xác suất vi phạm bảo đảm là bao nhiêu?
5. Bảo đảm đúng với một truy vấn hay đồng thời cho nhiều truy vấn?
6. Kết quả có thay đổi theo thứ tự dữ liệu hoặc seed không?

### 3.1. False positive và false negative

- **False positive (dương tính giả):** cấu trúc nói “có” trong khi phần tử thực tế không có.
- **False negative (âm tính giả):** cấu trúc nói “không” trong khi phần tử thực tế có.

Bloom Filter chuẩn sau khi chèn thành công không có false negative, nhưng có thể có false positive. Đây là lựa chọn tốt cho bước lọc nhanh khi một false positive chỉ khiến hệ thống kiểm tra thêm dữ liệu gốc.

### 3.2. Sai số tuyệt đối và tương đối

Nếu giá trị thật là x và ước lượng là x-hat:

\[
e_{abs}=|\hat{x}-x|
\]

\[
e_{rel}=\frac{|\hat{x}-x|}{|x|}
\]

Sai số tương đối không phù hợp khi x bằng 0; khi đó cần định nghĩa riêng hoặc dùng sai số tuyệt đối.

### 3.3. Xác suất lỗi

Một bảo đảm xác suất thường có dạng:

\[
P(\text{sai số vượt ngưỡng})\le\delta.
\]

Trong đó delta là xác suất lỗi cho phép. Giảm delta thường cần thêm bộ nhớ, số hàm băm hoặc số mẫu.

## 4. Bảng chọn nhanh

| Cấu trúc | Truy vấn chính | Dạng sai số | Bộ nhớ điển hình |
| --- | --- | --- | --- |
| Bloom Filter | Thành viên có thể tồn tại không? | False positive; không false negative nếu dùng đúng | Bit array |
| Cuckoo Filter | Thành viên có thể tồn tại không? Có xóa | False positive; có thể lỗi chèn khi đầy | Fingerprint trong bucket |
| Count-Min Sketch | Tần suất của khóa là bao nhiêu? | Ước lượng không thấp hơn tần suất thật với cập nhật không âm | Ma trận counter |
| HyperLogLog | Có bao nhiêu phần tử phân biệt? | Sai số tương đối thống kê | Một số register nhỏ |
| Reservoir Sampling | Lấy mẫu đều từ luồng? | Mẫu ngẫu nhiên, không phải bản tóm tắt mọi phần tử | Mảng k phần tử |
| MinHash | Hai tập giống nhau bao nhiêu? | Ước lượng Jaccard | Chữ ký có q giá trị |

Không thể dùng Bloom Filter để trả số lần xuất hiện, cũng không thể dùng HyperLogLog để liệt kê các phần tử. Mỗi cấu trúc được thiết kế cho một lớp câu hỏi nhất định.

## 5. Bloom Filter: kiểm tra thành viên với bit array

Bloom Filter biểu diễn một tập bằng m bit và k hàm băm. Ban đầu mọi bit đều bằng 0.

Khi thêm phần tử x:

1. Tính k vị trí băm của x.
2. Đặt các bit tại những vị trí đó thành 1.

Khi kiểm tra x:

1. Tính lại k vị trí.
2. Nếu có ít nhất một bit bằng 0, x chắc chắn chưa được thêm.
3. Nếu tất cả bit đều bằng 1, x có thể đã được thêm.

Nhiều phần tử có thể cùng đặt một bit thành 1. Vì vậy, một phần tử chưa từng thêm vẫn có thể thấy tất cả bit của nó bằng 1 do va chạm; đó là false positive.

~~~text
Bit array ban đầu:
0 0 0 0 0 0 0 0 0 0 0 0

Thêm A: bật các vị trí 1, 4, 8
0 1 0 0 1 0 0 0 1 0 0 0

Thêm B: bật các vị trí 2, 4, 10
0 1 1 0 1 0 0 0 1 0 1 0

Kiểm tra C:
Nếu một vị trí của C bằng 0 -> chắc chắn chưa có.
Nếu mọi vị trí đều bằng 1 -> có thể đã có.
~~~

### 5.1. Tính false-positive probability

Giả sử có m bit, n phần tử được chèn và k hàm băm độc lập, phân bố đều. Sau kn lần đặt bit, xác suất một bit vẫn bằng 0 xấp xỉ:

\[
P(bit=0)\approx\left(1-\frac{1}{m}\right)^{kn}
\approx e^{-kn/m}.
\]

Do đó, xác suất bit bằng 1 là:

\[
1-e^{-kn/m}.
\]

Một truy vấn phần tử không có trong tập bị false positive nếu cả k bit đều bằng 1:

\[
f\approx\left(1-e^{-kn/m}\right)^k.
\]

Đây là xấp xỉ khi hàm băm đủ tốt và m đủ lớn.

### 5.2. Chọn số hàm băm tối ưu

Với m và n cố định, số hàm băm tối ưu xấp xỉ:

\[
k^*=\frac{m}{n}\ln 2.
\]

Tại điểm này, khoảng một nửa số bit được bật. Chọn quá ít hàm băm làm nhiều phần tử va chạm; chọn quá nhiều làm gần như mọi bit bị bật và tăng false positive.

### 5.3. Tính số bit từ false-positive target

Muốn false-positive probability không vượt f, số bit cần thiết xấp xỉ:

\[
m=-\frac{n\ln f}{(\ln 2)^2}.
\]

Số bit trên mỗi phần tử:

\[
\frac{m}{n}=-\frac{\ln f}{(\ln 2)^2}.
\]

Ví dụ với f = 0.01, cần khoảng 9.6 bit cho mỗi phần tử và k tối ưu xấp xỉ 7. Số liệu thực tế cần làm tròn và tính thêm overhead của triển khai.

### 5.4. Điều Bloom Filter làm được và không làm được

Bloom Filter chuẩn:

- Có thể trả “chắc chắn không có”.
- Có thể trả “có thể có”.
- Không lưu khóa để liệt kê phần tử.
- Không cho biết số lần xuất hiện.
- Không hỗ trợ xóa từng phần tử an toàn bằng bit array thông thường.

Nếu cần xóa, có thể dùng Counting Bloom Filter với counter thay bit, hoặc Cuckoo Filter. Những biến thể này tăng bộ nhớ và có thêm trường hợp lỗi riêng.

## 6. Cài đặt Bloom Filter đơn giản

Ví dụ dưới đây dùng double hashing: từ hai giá trị băm, tạo ra k vị trí. Đây là cách thực tế để tránh phải gọi một hàm băm độc lập k lần; phân tích lý thuyết ở trên giả định các vị trí phân bố đủ đều.

~~~python
import hashlib
import math


def as_bytes(value):
    if isinstance(value, bytes):
        return b"bytes:" + value
    if isinstance(value, str):
        return b"str:" + value.encode("utf-8")
    raise TypeError("key phải là str hoặc bytes")


class BloomFilter:
    def __init__(self, expected_items, false_positive_rate=0.01):
        if type(expected_items) is not int or expected_items < 1:
            raise ValueError("expected_items phải là số nguyên dương")
        if not 0 < false_positive_rate < 1:
            raise ValueError("false_positive_rate phải nằm giữa 0 và 1")

        self.expected_items = expected_items
        self.target_fpr = false_positive_rate
        self.bit_count = math.ceil(
            -expected_items * math.log(false_positive_rate)
            / (math.log(2) ** 2)
        )
        self.hash_count = max(
            1,
            round(self.bit_count / expected_items * math.log(2)),
        )
        self.bits = bytearray((self.bit_count + 7) // 8)
        self.inserted_count = 0

    def _positions(self, value):
        data = as_bytes(value)
        digest = hashlib.blake2b(
            data,
            digest_size=16,
            person=b"bloom-filter",
        ).digest()
        first = int.from_bytes(digest[:8], "big")
        second = int.from_bytes(digest[8:], "big") % self.bit_count
        if second == 0:
            second = 1
        while math.gcd(second, self.bit_count) != 1:
            second += 1
            if second >= self.bit_count:
                second = 1

        for index in range(self.hash_count):
            yield (first + index * second) % self.bit_count

    def add(self, value):
        for position in self._positions(value):
            byte_index, bit_index = divmod(position, 8)
            self.bits[byte_index] |= 1 << bit_index
        self.inserted_count += 1

    def might_contain(self, value):
        for position in self._positions(value):
            byte_index, bit_index = divmod(position, 8)
            if not (self.bits[byte_index] & (1 << bit_index)):
                return False
        return True
~~~

### 6.1. Ví dụ

~~~python
members = BloomFilter(expected_items=100_000, false_positive_rate=0.01)
members.add("user-100")
members.add("user-200")

assert members.might_contain("user-100") is True
maybe_present = members.might_contain("user-999")
~~~

maybe_present có thể là False (chắc chắn không có) hoặc True (có thể là false positive). Không được viết test yêu cầu một khóa chưa chèn luôn trả False; điều đó trái với hợp đồng của Bloom Filter.

### 6.2. Số phần tử dự kiến và quá tải

Tham số expected_items là số phần tử dự kiến khi thiết kế. Nếu chèn nhiều hơn đáng kể, tỷ lệ bit được bật tăng và false-positive probability cao hơn mục tiêu.

Bloom Filter không tự mở rộng khi đầy. Nếu quy mô tăng, cần cấp một filter mới lớn hơn, dùng nhiều filter theo thế hệ hoặc chọn cấu trúc có khả năng mở rộng.

## 7. Cuckoo Filter và Counting Bloom Filter

Bloom Filter chuẩn không xóa được một phần tử vì nhiều phần tử có thể cùng bật một bit. Nếu xóa một bit, ta có thể làm một phần tử khác bị báo không tồn tại.

### 7.1. Counting Bloom Filter

Counting Bloom Filter thay mỗi bit bằng một counter:

- Insert tăng các counter tại vị trí băm.
- Delete giảm các counter tương ứng.
- Query kiểm tra mọi counter có lớn hơn 0 không.

Nó hỗ trợ xóa, nhưng counter cần nhiều bit hơn bit đơn. Nếu counter tràn hoặc delete bị gọi nhiều lần cho phần tử không có trong filter, cấu trúc có thể tạo false negative. Cần kiểm soát vòng đời insert/delete và giới hạn counter.

### 7.2. Cuckoo Filter

Cuckoo Filter lưu fingerprint ngắn của phần tử trong các bucket. Khi thêm phần tử:

1. Tính fingerprint.
2. Tính một bucket chính và một bucket thay thế từ fingerprint.
3. Nếu bucket còn chỗ, lưu fingerprint.
4. Nếu cả hai đầy, có thể đẩy một fingerprint cũ sang bucket thay thế theo chuỗi cuckoo relocation.

Query kiểm tra fingerprint trong hai bucket. Fingerprint ngắn có thể va chạm nên vẫn có false positive.

Ưu điểm quan trọng là Cuckoo Filter hỗ trợ xóa fingerprint đã lưu, trong khi Bloom Filter chuẩn không hỗ trợ xóa an toàn. Tuy nhiên:

- Insert có thể thất bại nếu relocation không tìm được chỗ.
- Kích thước fingerprint và tải bucket ảnh hưởng false-positive probability.
- Xóa bằng khóa vắng mặt có thể va chạm fingerprint với khóa khác; API và ứng dụng cần hiểu rủi ro này.

### 7.3. Chọn filter nào?

| Nhu cầu | Lựa chọn thường gặp |
| --- | --- |
| Chỉ thêm và kiểm tra membership | Bloom Filter |
| Cần xóa, tải không quá sát ngưỡng | Cuckoo Filter |
| Cần đếm số lần thêm/xóa theo vị trí băm | Counting Bloom Filter |
| Cần liệt kê phần tử hoặc lấy dữ liệu chính xác | Cấu trúc lưu dữ liệu gốc |

Filter thường là lớp kiểm tra nhanh trước một kho dữ liệu chính xác. Khi filter trả “có thể có”, ứng dụng vẫn tra kho gốc để xác nhận.

## 8. Count-Min Sketch: ước lượng tần suất

Bloom Filter chỉ trả lời câu hỏi thành viên. Nếu cần biết một khóa xuất hiện bao nhiêu lần trong luồng, có thể dùng **Count-Min Sketch (CMS)**.

CMS là ma trận counter có w cột và d hàng, mỗi hàng có một hàm băm riêng. Với khóa x, mỗi lần cập nhật:

1. Băm x trong từng hàng.
2. Tăng counter tương ứng.

Để ước lượng tần suất x, lấy giá trị nhỏ nhất trong d counter được chọn:

\[
\hat{f}(x)=\min_{1\le j\le d}C[j,h_j(x)].
\]

### 8.1. Vì sao lấy minimum?

Va chạm băm chỉ làm counter tăng thêm từ khóa khác. Với cập nhật không âm, mỗi counter được chọn không nhỏ hơn tần suất thật của x. Lấy minimum giúp giảm phần tăng dư do va chạm.

Do đó, CMS chuẩn với cập nhật không âm có tính chất:

\[
\hat{f}(x)\ge f(x).
\]

Nó có thể overestimate, nhưng không underestimate trong mô hình cập nhật này.

### 8.2. Tham số và bảo đảm sai số

Muốn sai số cộng thêm không vượt epsilon nhân tổng trọng số N với xác suất ít nhất 1 − delta, chọn gần đúng:

\[
w=\left\lceil\frac{e}{\epsilon}\right\rceil,\qquad
d=\left\lceil\ln\frac{1}{\delta}\right\rceil.
\]

Khi đó, với một khóa truy vấn cố định và cập nhật không âm:

\[
P\left(\hat f(x)\le f(x)+\epsilon N\right)\ge 1-\delta.
\]

Ở đây N là tổng số lượng cập nhật (hoặc tổng trọng số không âm), epsilon điều khiển sai số cộng thêm và delta điều khiển xác suất vượt ngưỡng.

### 8.3. Ví dụ

Một luồng sự kiện có 10 triệu lượt truy cập. Nếu epsilon = 0.01, phần sai số cộng thêm được chặn ở mức 1% tổng lượng cập nhật, tức 100.000 lượt, với xác suất được điều khiển bởi delta.

Đây là cận trên lý thuyết, không phải dự đoán rằng mọi khóa đều bị lệch đúng 100.000. Khóa phổ biến thường có ước lượng gần giá trị thật hơn.

## 9. Cài đặt Count-Min Sketch

Ví dụ dùng counter nguyên và hàm băm có salt riêng theo hàng:

~~~python
import hashlib
import math


class CountMinSketch:
    def __init__(self, epsilon=0.01, delta=0.001):
        if epsilon <= 0:
            raise ValueError("epsilon phải dương")
        if not 0 < delta < 1:
            raise ValueError("delta phải nằm giữa 0 và 1")

        self.width = math.ceil(math.e / epsilon)
        self.depth = math.ceil(math.log(1 / delta))
        self.table = [
            [0] * self.width
            for _ in range(self.depth)
        ]
        self.total = 0

    def _index(self, item, row):
        data = as_bytes(item)
        digest = hashlib.blake2b(
            data,
            digest_size=8,
            person=("cms-" + str(row)).encode("ascii"),
        ).digest()
        return int.from_bytes(digest, "big") % self.width

    def add(self, item, count=1):
        if type(count) is not int or count < 0:
            raise ValueError("count phải là số nguyên không âm")
        for row in range(self.depth):
            column = self._index(item, row)
            self.table[row][column] += count
        self.total += count

    def estimate(self, item):
        return min(
            self.table[row][self._index(item, row)]
            for row in range(self.depth)
        )
~~~

### 9.1. Ví dụ sử dụng

~~~python
frequencies = CountMinSketch(epsilon=0.01, delta=0.001)
for event in ["search", "view", "search", "purchase", "search", "view"]:
    frequencies.add(event)

assert frequencies.estimate("search") >= 3
assert frequencies.estimate("view") >= 2
assert frequencies.estimate("purchase") >= 1
assert frequencies.total == 6
~~~

Các assertion dùng dấu lớn hơn hoặc bằng vì va chạm có thể làm kết quả ước lượng cao hơn tần suất thật.

### 9.2. Giới hạn cập nhật

Bảo đảm không underestimate dựa trên cập nhật không âm. Nếu cần giảm tần suất bằng update âm, tính chất này không còn được bảo đảm theo cách đơn giản ở trên; sai số và khả năng counter âm cần mô hình khác.

CMS cũng không lưu danh sách khóa. Nó chỉ trả lời tần suất của khóa được hỏi; muốn tìm khóa top-k, cần thêm cơ chế candidate generation hoặc cấu trúc theo dõi khóa ứng viên.

## 10. HyperLogLog: ước lượng số phần tử phân biệt

Giả sử hệ thống nhận hàng tỷ sự kiện và cần biết có bao nhiêu người dùng khác nhau. Một set chính xác phải giữ từng ID, có thể tốn nhiều bộ nhớ.

**HyperLogLog (HLL)** ước lượng cardinality bằng cách quan sát mẫu hình của giá trị băm:

- Băm mỗi phần tử thành một chuỗi bit phân bố gần đều.
- Dùng một số bit đầu để chọn register.
- Quan sát số bit 0 đứng đầu của phần còn lại.
- Mỗi register giữ giá trị lớn nhất đã quan sát.
- Kết hợp các register để ước lượng số phần tử phân biệt.

Trực giác: một chuỗi băm có nhiều bit 0 đứng đầu là sự kiện hiếm. Nếu quan sát được chuỗi có nhiều số 0 đứng đầu, tập dữ liệu có khả năng đã có nhiều phần tử.

### 10.1. Số register và sai số

HLL dùng m = 2^p register. Với HLL cổ điển và đủ dữ liệu, sai số chuẩn tương đối xấp xỉ:

\[
RSE\approx\frac{1.04}{\sqrt{m}}.
\]

Ví dụ:

| Số register m | Sai số chuẩn tương đối xấp xỉ |
| ---: | ---: |
| 256 | 6.5% |
| 1.024 | 3.25% |
| 4.096 | 1.625% |
| 16.384 | 0.8125% |

Muốn giảm sai số chuẩn khoảng một nửa, cần tăng số register lên khoảng bốn lần. Đây là trade-off bộ nhớ rõ ràng.

### 10.2. Merge

Hai HLL có cùng precision p và cùng quy tắc băm có thể được gộp bằng cách lấy maximum theo từng register:

\[
M_{merged}[i]=\max(M_A[i],M_B[i]).
\]

Điều này rất hữu ích trong hệ thống phân tán: mỗi máy tạo sketch cục bộ, sau đó gửi register để hợp nhất mà không cần gửi mọi ID gốc.

Không thể merge trực tiếp sketch dùng hash function, seed hoặc precision khác nhau nếu không có bước chuyển đổi phù hợp.

## 11. Cài đặt HyperLogLog cơ bản

Ví dụ dưới đây dùng hash 64 bit và p bit đầu để chọn register. Nó minh họa thuật toán lõi và hiệu chỉnh cardinality nhỏ bằng linear counting. Thư viện production thường dùng thêm các hiệu chỉnh bias và xử lý miền cardinality rất lớn.

~~~python
import hashlib
import math


class HyperLogLog:
    def __init__(self, precision=10):
        if type(precision) is not int or not 4 <= precision <= 16:
            raise ValueError("precision phải nằm trong [4, 16]")
        self.precision = precision
        self.register_count = 1 << precision
        self.registers = [0] * self.register_count

    def _hash64(self, item):
        data = as_bytes(item)
        digest = hashlib.blake2b(
            data,
            digest_size=8,
            person=b"hyperlog",
        ).digest()
        return int.from_bytes(digest, "big")

    def add(self, item):
        value = self._hash64(item)
        remaining_bits = 64 - self.precision
        index = value >> remaining_bits
        suffix = value & ((1 << remaining_bits) - 1)

        if suffix == 0:
            rank = remaining_bits + 1
        else:
            rank = remaining_bits - suffix.bit_length() + 1

        self.registers[index] = max(self.registers[index], rank)

    def estimate(self):
        m = self.register_count
        if m == 16:
            alpha = 0.673
        elif m == 32:
            alpha = 0.697
        elif m == 64:
            alpha = 0.709
        else:
            alpha = 0.7213 / (1 + 1.079 / m)

        harmonic_sum = sum(
            2.0 ** (-register)
            for register in self.registers
        )
        raw_estimate = alpha * m * m / harmonic_sum

        zero_registers = self.registers.count(0)
        if raw_estimate <= 2.5 * m and zero_registers:
            return m * math.log(m / zero_registers)
        return raw_estimate
~~~

### 11.1. Ví dụ

~~~python
visitors = HyperLogLog(precision=10)
for user_id in ["u1", "u2", "u3", "u1", "u2", "u4"]:
    visitors.add(user_id)

estimate = visitors.estimate()
assert estimate > 0
~~~

Kết quả là ước lượng, không nên viết test yêu cầu bằng chính xác 4. Với tập nhỏ, linear counting giúp giảm sai lệch; với dữ liệu lớn, sai số chuẩn xấp xỉ 1.04/sqrt(m).

### 11.2. Những giới hạn của ví dụ

- Hash 64 bit có miền hữu hạn; cardinality cực lớn cần hiệu chỉnh miền lớn hoặc hash rộng hơn.
- Công thức alpha và linear counting chưa bao gồm toàn bộ hiệu chỉnh bias của các triển khai HLL++.
- Sai số chuẩn là mô tả thống kê, không phải giới hạn tuyệt đối cho từng bộ dữ liệu.
- Hash phải ổn định giữa các máy nếu sketch được merge.

## 12. Reservoir Sampling: lấy mẫu đều từ luồng

Có những bài toán không cần biết toàn bộ dữ liệu mà chỉ cần một mẫu ngẫu nhiên có kích thước k:

- Lấy 1.000 log để kiểm tra thủ công từ luồng rất lớn.
- Lấy mẫu giao dịch để phân tích.
- Hiển thị một nhóm bản ghi đại diện mà không biết trước số bản ghi cuối cùng.

Nếu biết tổng số phần tử N trước, có thể lấy mẫu ngẫu nhiên từ mảng. Nhưng trong stream, N chưa biết và không thể lưu mọi phần tử. **Reservoir Sampling** giữ một reservoir có đúng k phần tử và bảo đảm mỗi phần tử đã thấy có xác suất k/N được chọn.

### 12.1. Thuật toán Reservoir Sampling R

1. Đưa k phần tử đầu tiên vào reservoir.
2. Với phần tử thứ i tiếp theo (đếm từ 1), chọn ngẫu nhiên j trong [0, i−1].
3. Nếu j < k, thay phần tử ở vị trí j trong reservoir bằng phần tử mới.
4. Nếu j ≥ k, bỏ qua phần tử mới.

Bộ nhớ O(k), không phụ thuộc tổng chiều dài luồng.

### 12.2. Vì sao mẫu là đều?

Sau khi đã thấy i phần tử, giả sử mỗi phần tử có xác suất k/i nằm trong reservoir.

Với phần tử mới thứ i+1:

- Nó được chọn với xác suất k/(i+1).
- Một phần tử cũ đang ở reservoir bị thay thế với xác suất (1/k) × (k/(i+1)) = 1/(i+1).
- Vì vậy, một phần tử cũ còn lại với xác suất (k/i) × (1 − 1/(i+1)) = k/(i+1).

Do đó, sau mỗi bước, mọi phần tử đã thấy có cùng xác suất k/i được giữ. Đây là lập luận quy nạp cho tính đồng đều.

## 13. Cài đặt Reservoir Sampling

~~~python
import random


def reservoir_sample(stream, sample_size, seed=None):
    if type(sample_size) is not int or sample_size < 0:
        raise ValueError("sample_size phải là số nguyên không âm")

    rng = random.Random(seed)
    reservoir = []
    seen = 0

    for item in stream:
        seen += 1
        if len(reservoir) < sample_size:
            reservoir.append(item)
            continue

        if sample_size == 0:
            continue

        position = rng.randrange(seen)
        if position < sample_size:
            reservoir[position] = item

    return reservoir
~~~

### 13.1. Ví dụ

~~~python
sample = reservoir_sample(range(1_000_000), sample_size=100, seed=7)
assert len(sample) == 100
assert len(set(sample)) == 100
~~~

Mỗi phần tử trong một lần chạy có cơ hội như nhau được đưa vào reservoir. Hai lần chạy với seed khác nhau thường tạo ra mẫu khác nhau.

### 13.2. Điều kiện và giới hạn

- Mẫu đều theo vị trí phần tử trong luồng, không tự động đều theo nhóm hoặc theo thời gian.
- Nếu một người dùng xuất hiện 1.000 lần, họ có nhiều cơ hội xuất hiện hơn người chỉ xuất hiện một lần.
- Nếu cần mẫu phân tầng theo khu vực hoặc loại sự kiện, phải thiết kế reservoir riêng cho từng nhóm hoặc dùng thuật toán lấy mẫu phù hợp.
- Hàm trên giữ các phần tử Python trong RAM; nếu item rất lớn, có thể lưu ID hoặc tham chiếu tới kho dữ liệu.
- Bộ sinh random thông thường phù hợp cho lấy mẫu thống kê, không dùng để tạo token hoặc giá trị bí mật cần an toàn mật mã.

## 14. MinHash: ước lượng độ tương đồng Jaccard

Cho hai tập A và B. Độ tương đồng Jaccard:

\[
J(A,B)=\frac{|A\cap B|}{|A\cup B|}.
\]

J = 1 khi hai tập giống hệt nhau (và hợp không rỗng), J = 0 khi chúng rời nhau.

Nếu lưu toàn bộ hai tập, việc so sánh có thể tốn nhiều bộ nhớ và thời gian. **MinHash** tạo một chữ ký ngắn cho mỗi tập bằng nhiều hàm băm ngẫu nhiên.

Với một hoán vị ngẫu nhiên pi trên miền phần tử, định nghĩa:

\[
h_\pi(A)=\min_{x\in A}\pi(x).
\]

Một tính chất quan trọng:

\[
P(h_\pi(A)=h_\pi(B))=J(A,B).
\]

Trực giác: phần tử nhỏ nhất theo hoán vị trong hợp A ∪ B có xác suất thuộc giao A ∩ B đúng bằng tỷ lệ kích thước giao/hợp.

### 14.1. Chữ ký gồm q giá trị

Dùng q phép băm độc lập hoặc đủ đa dạng:

\[
sig(A)=(h_1(A),h_2(A),\ldots,h_q(A)).
\]

Ước lượng Jaccard bằng tỷ lệ vị trí bằng nhau:

\[
\hat J(A,B)=
\frac{|\{i:sig_i(A)=sig_i(B)\}|}{q}.
\]

Với các phép băm độc lập lý tưởng, phương sai của ước lượng là:

\[
Var(\hat J)=\frac{J(1-J)}{q}.
\]

Độ lệch chuẩn giảm theo 1/sqrt(q). Tăng độ dài chữ ký làm ước lượng ổn định hơn nhưng tốn bộ nhớ và thời gian tạo chữ ký.

### 14.2. Ứng dụng

- Tìm tài liệu gần trùng trong hệ thống tìm kiếm.
- Gom nhóm trang web có nội dung tương tự.
- So sánh tập token của hai văn bản.
- Phát hiện các tập dữ liệu có mức chồng lấn cao.

MinHash ước lượng Jaccard của tập phần tử. Nếu cần cosine similarity của vector có trọng số, cần một phương pháp khác như SimHash hoặc random projection phù hợp.

## 15. Cài đặt MinHash đơn giản

Ví dụ sau tạo q hàm băm xác định bằng salt khác nhau. Nó mô phỏng q hoán vị ngẫu nhiên bằng các hash function độc lập gần đúng; chất lượng ước lượng phụ thuộc vào chất lượng họ hàm băm.

~~~python
import hashlib


def minhash_signature(items, num_hashes=128):
    if type(num_hashes) is not int or num_hashes < 1:
        raise ValueError("num_hashes phải là số nguyên dương")

    unique_items = {as_bytes(item) for item in items}
    if not unique_items:
        return tuple([None] * num_hashes)

    signature = []
    for seed in range(num_hashes):
        person = b"minhash" + seed.to_bytes(4, "big")
        minimum = None

        for item in unique_items:
            digest = hashlib.blake2b(
                item,
                digest_size=8,
                person=person,
            ).digest()
            value = int.from_bytes(digest, "big")
            if minimum is None or value < minimum:
                minimum = value

        signature.append(minimum)

    return tuple(signature)


def estimate_jaccard(signature_a, signature_b):
    if len(signature_a) != len(signature_b):
        raise ValueError("hai chữ ký phải cùng độ dài")
    if not signature_a:
        raise ValueError("chữ ký không được rỗng")
    return sum(
        a == b
        for a, b in zip(signature_a, signature_b)
    ) / len(signature_a)
~~~

### 15.1. Ví dụ

~~~python
document_a = {"graph", "tree", "hash", "queue"}
document_b = {"graph", "tree", "heap", "queue"}

signature_a = minhash_signature(document_a, num_hashes=256)
signature_b = minhash_signature(document_b, num_hashes=256)

similarity = estimate_jaccard(signature_a, signature_b)
assert 0 <= similarity <= 1
~~~

Jaccard chính xác trong ví dụ là 3/5 = 0.6. Ước lượng từ 256 vị trí thường gần giá trị này nhưng không bắt buộc bằng chính xác.

### 15.2. Giới hạn của cách cài đặt

Đoạn mã tính từng hash cho từng phần tử và từng seed, nên chi phí tạo chữ ký là O(q × |S|). Hệ thống lớn thường dùng thư viện tối ưu, biểu diễn token thành integer và xử lý hash theo batch.

Nếu dữ liệu rỗng, hai chữ ký rỗng được quy ước toàn None nên ước lượng Jaccard là 1; một tập rỗng và một tập không rỗng cho 0. Đây là quy ước cho trường hợp rỗng-rỗng, vì định nghĩa Jaccard nguyên thủy có mẫu số 0.

## 16. So sánh tham số và chi phí

Gọi:

- n: số phần tử hoặc số cập nhật.
- m: số bit của Bloom Filter hoặc số register của HLL tùy ngữ cảnh.
- k: số hash position của Bloom Filter hoặc kích thước reservoir.
- w, d: chiều rộng và chiều sâu Count-Min Sketch.
- q: số hash trong chữ ký MinHash.

| Cấu trúc | Bộ nhớ chính | Thời gian cập nhật | Truy vấn |
| --- | --- | --- | --- |
| Bloom Filter | O(m) bit | O(k) | O(k) membership |
| Counting Bloom | O(m) counter | O(k) | O(k) membership |
| Cuckoo Filter | O(number of buckets × bucket size × fingerprint bits) | Thường hằng số kỳ vọng; relocation có thể nhiều bước | Kiểm tra hai bucket |
| Count-Min Sketch | O(wd) counter | O(d) | O(d) estimate |
| HyperLogLog | O(m) register | O(1) mỗi phần tử | O(m) estimate/merge |
| Reservoir Sampling | O(k) phần tử | O(1) kỳ vọng mỗi phần tử | O(k) để đọc mẫu |
| MinHash | O(q) hash mỗi tập | O(q|S|) theo cách đơn giản | O(q) so sánh chữ ký |

Đây là chi phí tiệm cận và bỏ qua kích thước payload, chi phí hash, cấp phát và truy cập bộ nhớ. Trong triển khai thực tế, các yếu tố đó có thể quyết định tốc độ.

## 17. Chọn cấu trúc theo câu hỏi cần trả lời

Hãy bắt đầu từ câu hỏi của sản phẩm:

| Câu hỏi | Cấu trúc phù hợp | Lý do |
| --- | --- | --- |
| Khóa này có thể đã tồn tại không? | Bloom/Cuckoo Filter | Membership nhỏ gọn |
| Khóa này xuất hiện khoảng bao nhiêu lần? | Count-Min Sketch | Ước lượng tần suất luồng |
| Có bao nhiêu người dùng phân biệt? | HyperLogLog | Cardinality với bộ nhớ nhỏ |
| Lấy k bản ghi ngẫu nhiên từ stream dài chưa biết trước | Reservoir Sampling | Mẫu đều, bộ nhớ cố định |
| Hai tài liệu có tập token giống nhau bao nhiêu? | MinHash | Ước lượng Jaccard |
| Cần liệt kê tất cả phần tử hoặc xác nhận chắc chắn? | Set/database chính xác | Sketch không lưu đủ dữ liệu gốc |

### 17.1. Câu hỏi có thể chấp nhận false positive?

Nếu false positive chỉ làm phát sinh thêm một lần tra kho chính xác, Bloom Filter rất hữu ích. Ví dụ, cache có thể hỏi filter trước khi truy vấn database; câu trả lời “có thể có” dẫn tới kiểm tra database.

Nếu false positive làm hệ thống từ chối nhầm một người dùng hợp lệ, bỏ sót quyền truy cập hoặc mất giao dịch, không nên dùng filter làm nguồn quyết định duy nhất.

### 17.2. Câu hỏi cần giá trị không thấp hơn thực tế?

Count-Min Sketch phù hợp khi overestimate chấp nhận được, chẳng hạn xếp hạng sơ bộ các khóa thường gặp. Nếu hệ thống cần ước lượng đối xứng hoặc giảm bias, có thể xem xét Count Sketch hoặc cấu trúc khác với hợp đồng riêng.

### 17.3. Cần tổng số lượng hay danh sách?

HyperLogLog trả cardinality, không trả danh sách ID. Nếu sau này cần biết ai đã truy cập, vẫn phải lưu dữ liệu định danh ở một kho khác.

## 18. Kết hợp cấu trúc xấp xỉ với dữ liệu chính xác

Một kiến trúc phổ biến là dùng sketch để lọc hoặc tóm tắt, còn dữ liệu gốc được lưu ở hệ thống chính xác:

~~~text
                 Luồng sự kiện
                       |
             +---------+---------+
             |                   |
             v                   v
       Kho dữ liệu chính xác   Sketch/Filter
             |                   |
             |             Trả kết quả nhanh
             |                   |
             +------ xác minh ---+
                       |
                       v
                Kết quả sản phẩm
~~~

Ví dụ:

- Bloom Filter báo “có thể có” thì mới truy vấn database.
- CMS tìm các khóa có tần suất ước lượng cao, sau đó đếm chính xác các ứng viên ở kho log.
- HLL theo dõi unique visitor theo ngày; hệ thống billing vẫn dùng dữ liệu chính xác nếu yêu cầu tính phí tuyệt đối.
- MinHash tìm cặp tài liệu có khả năng gần trùng; bước sau so sánh chính xác trên ứng viên.

Đây là cách giữ lợi ích về tốc độ/bộ nhớ mà vẫn có đường xác minh khi cần.

## 19. Hashing, seed và chất lượng ngẫu nhiên

Phân tích của các cấu trúc này dựa trên giả định giá trị băm phân bố đủ đều và các hàng/hash function có mức độc lập phù hợp.

Trong triển khai:

- Dùng hash ổn định nếu sketch cần được chia sẻ hoặc merge giữa tiến trình.
- Không dùng hash() mặc định của Python làm định dạng lưu bền vững vì hash của chuỗi có thể được random hóa giữa các tiến trình.
- Đảm bảo các hàng của CMS có salt khác nhau.
- Dùng cùng hash, seed và tham số khi merge các sketch.
- Tránh hàm băm yếu khiến khóa có cấu trúc tạo phân bố lệch.

Các ví dụ trong bài dùng BLAKE2b với salt để minh họa hash ổn định. Điều này không tự động biến cấu trúc thành cơ chế bảo mật chống đối thủ; hệ thống công khai có thể cần hash có khóa hoặc cơ chế chống tấn công riêng.

### 19.1. Hash collision không phải bug ngoài mô hình

Va chạm là một phần của thiết kế:

- Bloom/Cuckoo Filter dùng fingerprint hoặc bit position nên có false positive.
- CMS có collision làm counter tăng dư.
- HLL dựa vào phân phối bit của hash.
- MinHash dựa vào tính chất hoán vị/hash để ước lượng giao/hợp.

Điều cần kiểm soát là xác suất và tác động của va chạm, không phải giả định va chạm không bao giờ xảy ra.

## 20. Dữ liệu tăng theo thời gian và cửa sổ trượt

Một số cấu trúc tích lũy trạng thái:

- Bloom Filter ngày càng có nhiều bit bật; false-positive rate tăng.
- CMS counter tăng theo số cập nhật và có thể cần reset/rotate theo thời gian.
- HLL có thể merge theo ngày hoặc theo phân vùng, nhưng không tự xóa một phần tử riêng lẻ.
- Reservoir giữ mẫu đều của toàn bộ stream đã thấy; nó không tự đại diện riêng cho 24 giờ gần nhất.

Nếu cần thống kê theo cửa sổ thời gian:

1. Chia trạng thái thành các bucket theo phút/giờ/ngày.
2. Duy trì sketch cho từng bucket.
3. Gộp các bucket nằm trong cửa sổ truy vấn.
4. Loại bucket cũ khi hết hạn.

Không phải sketch nào cũng hỗ trợ phép trừ hoặc xóa. HLL có thể merge bằng max nhưng không thể lấy một HLL tổng trừ HLL của ngày cũ để phục hồi chính xác phần còn lại. CMS với counter cũng cần cẩn trọng khi trừ do collision. Thiết kế bucket riêng thường an toàn hơn.

## 21. Chọn tham số theo ngân sách sai số

Không nên chọn tham số chỉ vì một ví dụ phổ biến dùng chúng. Hãy bắt đầu từ yêu cầu sản phẩm:

1. Xác định số phần tử hoặc tổng cập nhật dự kiến.
2. Xác định loại sai số có thể chấp nhận.
3. Xác định xác suất lỗi tối đa.
4. Tính bộ nhớ theo công thức.
5. Đo trên dữ liệu đại diện và kiểm tra trường hợp tải vượt dự kiến.

### 21.1. Ví dụ chọn Bloom Filter

Giả sử cần lưu membership cho 1 triệu khóa và chấp nhận false-positive rate mục tiêu 0.1%:

\[
n=10^6,\qquad f=0.001.
\]

Số bit xấp xỉ:

\[
m=-\frac{10^6\ln(0.001)}{(\ln 2)^2}
\approx 14.38\times 10^6\text{ bit}.
\]

Tương đương khoảng 1.8 MB bit array, chưa tính overhead đối tượng và cấp phát. Số hash tối ưu:

\[
k\approx\frac{m}{n}\ln 2\approx 10.
\]

Đây là ước lượng ban đầu; benchmark cần đo false-positive rate thực tế sau khi chèn đúng tải dự kiến.

### 21.2. Ví dụ chọn Count-Min Sketch

Giả sử epsilon = 0.005 và delta = 0.001:

\[
w=\lceil e/0.005\rceil,\qquad
d=\lceil\ln(1000)\rceil.
\]

Độ rộng khoảng 544 counter, chiều sâu 7 hàng. Tổng cộng khoảng 3.808 counter. Nếu mỗi counter là số nguyên 64 bit, phần payload counter khoảng 30 KB, chưa tính overhead của list và object Python.

Sai số cộng thêm được giới hạn theo 0.5% tổng cập nhật với xác suất ít nhất 99.9% cho một truy vấn khóa cố định theo bảo đảm chuẩn.

### 21.3. Ví dụ chọn HyperLogLog

Muốn sai số chuẩn khoảng 2%:

\[
\frac{1.04}{\sqrt m}\le 0.02
\Rightarrow m\ge 2704.
\]

Chọn m là lũy thừa hai, chẳng hạn 4.096 register. Khi đó precision p = 12. Đây là sai số chuẩn xấp xỉ, không phải cam kết mọi lần ước lượng đều nằm trong ±2%.

## 22. Đo lường chất lượng và kiểm thử

Một cấu trúc xác suất cần được kiểm tra cả chức năng lẫn thống kê.

### 22.1. Kiểm tra chức năng

- Bloom: mọi khóa đã thêm phải được báo có thể tồn tại.
- CMS: với cập nhật không âm, ước lượng phải không thấp hơn tần suất thật.
- HLL: kết quả phải không âm và có xu hướng gần cardinality thật khi số phần tử đủ lớn.
- Reservoir: mẫu có đúng kích thước min(k, N), không lặp vị trí stream.
- MinHash: ước lượng phải nằm trong [0,1], tập giống nhau phải có ước lượng cao hơn tập ít giống trong nhiều thử nghiệm.

### 22.2. Kiểm tra thống kê

Tạo nhiều bộ dữ liệu với:

- Phân bố đều.
- Phân bố lệch mạnh (heavy hitters).
- Nhiều khóa trùng lặp.
- Khóa có cấu trúc như prefix hoặc số tuần tự.
- Tải đúng dự kiến và tải vượt dự kiến.

Đo:

- False-positive rate của filter.
- Sai số tuyệt đối/tương đối của cardinality.
- Overestimate của CMS.
- Tính đồng đều của reservoir qua nhiều lần chạy.
- Sai số Jaccard của MinHash so với tính chính xác.

Một lần chạy không đủ để đánh giá phân phối xác suất. Cần lặp nhiều seed hoặc nhiều tập dữ liệu độc lập.

### 22.3. Dùng cấu trúc chính xác làm oracle

Trong test, giữ một set hoặc dictionary chính xác song song với sketch. Dùng nó để tính đáp án chuẩn:

~~~python
exact_members = set()
for item in incoming_items:
    exact_members.add(item)
    bloom.add(item)

for item in known_absent_items:
    if bloom.might_contain(item):
        false_positive_count += 1

observed_fpr = false_positive_count / len(known_absent_items)
~~~

Với CMS, so sánh estimate với Counter chính xác. Với HLL, so sánh estimate với len(set). Với MinHash, so sánh với Jaccard chính xác. Dữ liệu chuẩn chỉ dùng trong kiểm thử, không nhất thiết tồn tại trong đường chạy production.

## 23. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách tránh |
| --- | --- | --- |
| Xem câu trả lời Bloom “có thể có” là chắc chắn tồn tại | Chấp nhận phần tử không có | Xác minh bằng kho dữ liệu chính xác |
| Nghĩ Bloom Filter chuẩn không có false positive | Thiết kế sai logic nghiệp vụ | Đặt ngưỡng fpr và đo thực tế |
| Xóa bit Bloom trực tiếp | Tạo false negative cho phần tử khác | Dùng biến thể hỗ trợ xóa hoặc rebuild |
| Chèn vượt xa expected_items | False-positive rate tăng | Theo dõi tải và mở rộng/rebuild |
| Dùng CMS với update âm nhưng vẫn tin bảo đảm cũ | Ước lượng có thể thấp hơn hoặc sai lệch | Chỉ dùng bảo đảm non-negative cho update không âm |
| Nghĩ CMS trả top-k khóa | Không có danh sách khóa để xếp hạng | Kết hợp candidate tracking hoặc kho khóa |
| Nghĩ HLL lưu được ID | Không thể liệt kê người dùng | Lưu dữ liệu gốc ở nơi khác |
| So sánh HLL khác precision/hash | Merge hoặc estimate sai | Đồng nhất precision, hash và seed |
| Dùng Reservoir như mẫu của cửa sổ gần nhất | Mẫu đại diện cả stream đã thấy | Dùng reservoir theo bucket/cửa sổ |
| Dùng MinHash cho cosine similarity | Ước lượng sai metric | Chọn sketch đúng loại similarity |
| Dùng hash không ổn định để merge | Các máy tạo vị trí/register khác nhau | Dùng hash xác định và cấu hình thống nhất |
| Chỉ test một seed | Không phát hiện sai số phân phối | Lặp nhiều seed và workload |
| Nhầm sai số chuẩn với giới hạn tuyệt đối | Hứa mức chính xác không được bảo đảm | Nêu rõ confidence/probability và loại bound |
| Bỏ qua overhead của ngôn ngữ | Ước lượng RAM thấp hơn thực tế | Đo RSS/heap của triển khai thật |
| Dùng sketch làm nguồn dữ liệu duy nhất khi cần kiểm toán | Không thể khôi phục bản ghi gốc | Giữ log hoặc kho chính xác theo yêu cầu |

## 24. Bảo mật và giới hạn vận hành

Cấu trúc xác suất không tự động an toàn trước đầu vào đối kháng. Kẻ tấn công có thể cố tạo khóa gây va chạm, làm filter bão hòa hoặc đẩy counter tăng lớn.

Một số nguyên tắc:

- Giới hạn tốc độ và kích thước đầu vào.
- Theo dõi số lượng phần tử, tỷ lệ bit bật và tải counter.
- Dùng hash có khóa hoặc cơ chế chống hash-flooding khi đầu vào do người ngoài kiểm soát.
- Không dùng Bloom Filter thay thế kiểm tra quyền truy cập.
- Không dùng sketch để tính tiền hoặc ra quyết định pháp lý nếu không có xác minh chính xác.
- Ghi lại version, tham số, hash algorithm và seed cần thiết khi lưu sketch.

Sketch có thể là dữ liệu tổng hợp nhạy cảm. Ví dụ HLL không giữ trực tiếp ID nhưng vẫn phản ánh quy mô người dùng; quyền truy cập và chính sách lưu trữ vẫn cần được kiểm soát.

## 25. Quy trình đưa cấu trúc xác suất vào hệ thống

Một quy trình thực tế:

1. **Định nghĩa truy vấn:** membership, frequency, cardinality, sample hay similarity.
2. **Định nghĩa sai số:** false positive, overestimate, relative error hoặc xác suất mẫu.
3. **Chọn cấu trúc:** dùng bảng chọn ở mục 4.
4. **Tính ngân sách:** bộ nhớ, số hash, số counter/register và kích thước mẫu.
5. **Chọn nguồn dữ liệu chính xác:** xác định bước fallback hoặc audit nếu cần.
6. **Kiểm thử:** đối chiếu oracle chính xác trên workload đại diện.
7. **Giám sát:** theo dõi tải, sai số, tỷ lệ false positive và thời gian cập nhật.
8. **Lập kế hoạch vòng đời:** reset, merge, rotate hoặc rebuild theo cửa sổ dữ liệu.

### 25.1. Khi nào không nên dùng?

Không dùng cấu trúc xấp xỉ làm nguồn duy nhất nếu:

- Mọi kết quả phải chính xác tuyệt đối.
- Cần liệt kê hoặc khôi phục toàn bộ phần tử.
- Một false positive/overestimate có thể gây tổn thất không thể chấp nhận.
- Dữ liệu quá nhỏ để chi phí sketch đáng giá.
- Tần suất cập nhật hoặc quy mô thay đổi vượt xa giả định thiết kế.

Trong những trường hợp đó, cấu trúc chính xác hoặc mô hình lai có thể phù hợp hơn.

## 26. Mini project: bảng điều khiển phân tích luồng sự kiện

**Bối cảnh:** Một dịch vụ nhận stream sự kiện từ nhiều máy chủ. Nhóm vận hành muốn biết gần đúng số người dùng phân biệt, khóa sự kiện nào xuất hiện thường xuyên, và lấy một mẫu log để kiểm tra.

### 26.1. Yêu cầu

- Bloom Filter kiểm tra user ID có thể đã xuất hiện.
- HyperLogLog ước lượng số user ID phân biệt.
- Count-Min Sketch ước lượng tần suất event key.
- Reservoir Sampling lấy mẫu tối đa 500 sự kiện.
- MinHash so sánh tập token của hai nhóm tài liệu.
- Có kho dữ liệu hoặc log chính xác để xác minh khi cần.

### 26.2. Luồng xử lý

~~~text
             Event stream
                  |
       +----------+-----------+
       |          |           |
       v          v           v
    Bloom        HLL         CMS
 membership   cardinality  frequency
       |          |           |
       +----------+-----------+
                  |
             Reservoir
              sample
                  |
          Dashboard summary

Document sets ---> MinHash ---> Similarity estimate
~~~

### 26.3. Bất biến và kiểm tra

- Mọi user ID được thêm vào Bloom và HLL bằng cùng quy tắc chuẩn hóa.
- CMS chỉ nhận cập nhật không âm trong mô hình cơ bản.
- Reservoir không vượt quá 500 phần tử.
- Các HLL được merge chỉ khi dùng cùng precision/hash.
- MinHash so sánh chữ ký có cùng số vị trí và cùng họ hash.
- Các quyết định quan trọng dùng dữ liệu chính xác để xác minh.

### 26.4. Tiêu chí hoàn thành

Project đạt yêu cầu khi giải thích được loại sai số của từng thành phần, ước lượng bộ nhớ trước khi triển khai, có kiểm thử với dữ liệu chính xác làm oracle, và có chiến lược reset/merge/giám sát khi stream tăng.

## 27. Bài tập tự luyện và gợi ý

### Bài 1 — False positive

Bloom Filter trả True cho một khóa chưa từng chèn. Đây là loại lỗi gì?

**Gợi ý:** False positive.

### Bài 2 — False negative

Bloom Filter chuẩn sau khi chèn thành công có thể trả False cho khóa đã chèn không?

**Gợi ý:** Không, nếu không xóa bit, không lỗi bộ nhớ và dùng cùng quy tắc hash.

### Bài 3 — Bloom bits

Với m bit và n phần tử, tăng số hàm băm k vô hạn có luôn làm filter tốt hơn không?

**Gợi ý:** Không; quá nhiều hash làm nhiều bit bị bật, false-positive rate tăng.

### Bài 4 — Bloom memory

Muốn giảm false-positive rate trong khi giữ n cố định, thường cần thay đổi gì?

**Gợi ý:** Tăng số bit m; số hash tối ưu cũng thay đổi.

### Bài 5 — Cuckoo Filter

Ưu điểm nổi bật của Cuckoo Filter so với Bloom Filter chuẩn là gì?

**Gợi ý:** Hỗ trợ xóa fingerprint đã lưu.

### Bài 6 — Count-Min

Vì sao CMS lấy minimum của các counter được băm?

**Gợi ý:** Va chạm chỉ làm counter tăng với update không âm; minimum giảm phần overestimate.

### Bài 7 — CMS direction

Với update không âm, CMS có thể underestimate tần suất thật không?

**Gợi ý:** Không theo mô hình chuẩn; mỗi counter được chọn ít nhất bằng tần suất thật.

### Bài 8 — CMS width

Width phụ thuộc epsilon theo công thức nào?

**Gợi ý:** w = ceil(e/epsilon).

### Bài 9 — CMS depth

Muốn xác suất lỗi delta nhỏ hơn, depth thay đổi thế nào?

**Gợi ý:** Tăng theo ln(1/delta).

### Bài 10 — HyperLogLog

HLL trả lời loại truy vấn nào?

**Gợi ý:** Ước lượng số phần tử phân biệt (cardinality).

### Bài 11 — HLL error

Nếu tăng số register lên bốn lần, sai số chuẩn tương đối thay đổi thế nào?

**Gợi ý:** Giảm khoảng một nửa vì tỷ lệ với 1/sqrt(m).

### Bài 12 — HLL merge

Vì sao hai HLL cần cùng precision và hash configuration để merge trực tiếp?

**Gợi ý:** Register phải đại diện cùng cách chia hash và cùng thang đo.

### Bài 13 — Reservoir

Với N phần tử và reservoir kích thước k, xác suất mỗi phần tử được chọn là bao nhiêu?

**Gợi ý:** k/N.

### Bài 14 — Reservoir memory

Vì sao Reservoir Sampling phù hợp với stream không biết trước độ dài?

**Gợi ý:** Bộ nhớ luôn O(k), không cần lưu toàn bộ stream.

### Bài 15 — MinHash

MinHash ước lượng độ tương đồng nào?

**Gợi ý:** Jaccard similarity.

### Bài 16 — MinHash signature

Nếu chữ ký có q vị trí, ước lượng Jaccard được tính thế nào?

**Gợi ý:** Tỷ lệ số vị trí hai chữ ký bằng nhau trên q.

### Bài 17 — Sketch và dữ liệu gốc

Vì sao HLL không thể thay thế kho user ID?

**Gợi ý:** HLL chỉ giữ cardinality summary, không lưu danh sách phần tử.

### Bài 18 — Hash stability

Vì sao không nên dùng hash() mặc định của Python làm hash bền vững để merge sketch giữa các tiến trình?

**Gợi ý:** Hash chuỗi có thể được random hóa giữa tiến trình.

### Bài 19 — Cửa sổ trượt

Vì sao không thể lấy HLL tổng trừ HLL của ngày cũ để có cardinality các ngày còn lại?

**Gợi ý:** Merge dùng phép max theo register, không có phép trừ đảo ngược thông tin.

### Bài 20 — Lựa chọn cấu trúc

Một ứng dụng cần đếm chính xác giao dịch để tính phí. Có nên chỉ dùng CMS không?

**Gợi ý:** Không; phải dùng dữ liệu chính xác làm nguồn quyết định, CMS chỉ hỗ trợ phân tích gần đúng.

## 28. Checklist và tổng kết

Trước khi đưa cấu trúc xác suất vào hệ thống, hãy kiểm:

1. **Query:** cấu trúc có hỗ trợ đúng loại truy vấn?
2. **Error type:** sai số là false positive, overestimate hay relative error?
3. **Direction:** có loại sai số nào được bảo đảm không xảy ra?
4. **Probability:** delta hoặc xác suất lỗi được định nghĩa thế nào?
5. **Capacity:** quy mô dữ liệu có nằm trong giả định thiết kế?
6. **Memory:** đã tính payload và overhead thực tế?
7. **Hash:** hàm băm có ổn định và phân bố phù hợp?
8. **Merge:** các sketch có cùng precision, seed và hash configuration?
9. **Delete:** cấu trúc có hỗ trợ xóa an toàn không?
10. **Window:** có kế hoạch reset/rotate/bucket theo thời gian?
11. **Oracle:** có dữ liệu chính xác để kiểm thử?
12. **Monitoring:** có đo FPR, bias, latency và memory?
13. **Fallback:** kết quả có cần xác minh trước quyết định quan trọng?
14. **Security:** đầu vào đối kháng có thể làm hash hoặc filter quá tải?
15. **Use case:** bộ nhớ/tốc độ tiết kiệm có đáng với sai số chấp nhận?

### Những điểm cần nhớ

- Cấu trúc dữ liệu xác suất nén thông tin để đổi bộ nhớ hoặc tốc độ lấy một loại sai số có thể mô tả.
- Bloom Filter trả lời membership với false positive nhưng không false negative trong điều kiện chuẩn.
- Cuckoo Filter hỗ trợ xóa fingerprint; Counting Bloom dùng counter để hỗ trợ xóa nhưng cần quản lý đúng.
- Count-Min Sketch ước lượng tần suất và thường overestimate với cập nhật không âm.
- HyperLogLog ước lượng cardinality với sai số chuẩn tương đối xấp xỉ 1.04/sqrt(m).
- Reservoir Sampling lấy mẫu đều kích thước k với bộ nhớ O(k).
- MinHash ước lượng Jaccard bằng tỷ lệ vị trí trùng của chữ ký.
- Hash, seed, tham số và quy tắc chuẩn hóa phải nhất quán khi cập nhật hoặc merge.
- Sketch không lưu dữ liệu gốc; hãy giữ nguồn chính xác khi cần liệt kê, kiểm toán hoặc ra quyết định nghiêm ngặt.

**Kết luận:** Không có một cấu trúc xác suất dùng được cho mọi truy vấn. Bloom Filter tối ưu membership, Count-Min Sketch ước lượng tần suất, HyperLogLog ước lượng số phần tử phân biệt, Reservoir Sampling giữ mẫu đều và MinHash ước lượng độ tương đồng tập hợp. Mỗi cấu trúc có một hợp đồng sai số riêng, gắn với tham số bộ nhớ, hash và workload. Hãy chọn từ câu hỏi cần trả lời, định lượng sai số có thể chấp nhận, kiểm thử với dữ liệu chính xác và giữ đường xác minh cho các quyết định cần độ chính xác tuyệt đối.
