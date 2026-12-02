# Chi phí theo số phần tử, độ lớn miền khóa và số bit của khóa

Khi chọn cấu trúc dữ liệu cho **khóa số nguyên**, số phần tử đang lưu chưa đủ để dự đoán thời gian và bộ nhớ. Cần phân biệt ba đại lượng: **n** là số khóa thực tế, **U** là số giá trị có thể xuất hiện trong miền khóa, và **w** là số bit cần để biểu diễn một giá trị trong miền đó. Cùng một tập có n khóa nhưng nếu U thay đổi từ vài nghìn lên 2^64, một mảng trực tiếp có thể chuyển từ lựa chọn hợp lý thành không thể cấp phát.

Bài thuộc chương **Khóa số nguyên** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Module xây nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị, đồng thời phân tích bất biến cùng chi phí thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này dùng n, U, w và độ rộng word W để so sánh direct addressing, bitset, sparse set, hash set, cây có thứ tự, counting sort, radix sort và các cấu trúc chuyên biệt cho integer universe. Mục tiêu là nhìn rõ chi phí nào phụ thuộc số phần tử, chi phí nào phụ thuộc toàn miền và chi phí nào phụ thuộc số bit của khóa.

## 1. Ba đại lượng n, U và w

Gọi S là tập khóa phân biệt đang được lưu:

- **n = |S|**: số khóa thực tế trong tập.
- **U**: số giá trị khóa hợp lệ có thể xuất hiện.
- **w**: số bit cần để mã hóa một giá trị trong miền.

Nếu miền là các số nguyên liên tiếp [L,H], thì:

\[
U=H-L+1,\qquad w=\lceil\log_2 U\rceil.
\]

Nếu dùng toàn bộ miền không dấu w-bit, thì U = 2^w. Với U = 1, về mặt toán học không cần bit để phân biệt giá trị duy nhất; các cài đặt thường vẫn dùng ít nhất một bit hoặc một kiểu lưu trữ tối thiểu.

Ví dụ:

| Miền khóa | U | w tối thiểu |
| --- | ---: | ---: |
| 0..255 | 256 | 8 |
| 0..65.535 | 65.536 | 16 |
| 0..1.000.000.000 | 1.000.000.001 | 30 |
| 0..2^64-1 | 2^64 | 64 |

Với tập hợp không có phần tử trùng, n <= U. Nếu bài toán lưu đa tập (multiset), số bản ghi n có thể lớn hơn U vì một khóa được xuất hiện nhiều lần.

## 2. Vì sao không thể chỉ phân tích theo n?

Một hash set thường cấp phát bucket theo số phần tử thực tế. Ngược lại, direct-address table cần một ô cho mọi khóa trong miền, kể cả khi hầu hết ô trống.

Giả sử cả ba ứng dụng đều lưu n = 80.000 khóa:

| U | Tỷ lệ n/U | Nhận xét |
| ---: | ---: | --- |
| 100.000 | 80% | Mảng trực tiếp có thể hợp lý |
| 1.000.000.000 | 0,008% | Mảng trực tiếp rất lãng phí |
| 2^64 | Gần 0 | Không thể cấp phát mảng theo miền |

Do đó, phát biểu “membership O(1)” chưa đủ để chọn cấu trúc. Cần hỏi thêm bộ nhớ có tỷ lệ với U hay n, chi phí khởi tạo là bao nhiêu, và có cần duyệt theo thứ tự hay không.

## 3. Độ rộng khóa và mô hình word-RAM

Phân tích thuật toán thường dùng mô hình **word-RAM**: máy xử lý một từ máy gồm W bit trong O(1) thời gian. Nếu khóa có w <= W bit, các phép so sánh, cộng/trừ, dịch bit và truy cập chỉ số thường được xem là O(1).

Máy 64-bit thường được mô hình hóa với W = 64. Một khóa unsigned 32-bit hoặc 64-bit vừa trong một word.

Nếu khóa rộng hơn một word, nó cần nhiều word để biểu diễn. Đặt:

\[
t=\left\lceil\frac{w}{W}\right\rceil.
\]

Khi đó, đọc hoặc hash toàn bộ khóa có thể cần O(t) thời gian; so sánh hai số nguyên lớn có thể cần O(t) trong worst case. Cộng, trừ và dịch số nguyên lớn cũng xử lý nhiều limb/word. Vì vậy, “hash O(1)” thường ngầm giả định khóa vừa một word hoặc chi phí đọc khóa được xem là hằng số.

## 4. Word complexity và bit complexity

Có hai cách đếm công việc:

- **Word complexity:** đếm số thao tác trên word W bit.
- **Bit complexity:** đếm công việc theo tổng số bit của dữ liệu.

Nếu khóa 32-bit trên máy 64-bit, so sánh có thể là một thao tác word. Nếu khóa dài 10.000 bit, một phép so sánh hoặc hash phải đọc nhiều word. Hai thuật toán cùng thực hiện O(log n) phép so sánh có thể có chi phí khác nhau nếu một thuật toán so sánh khóa 32-bit còn thuật toán kia so sánh số nguyên lớn.

Khi đề bài có số nguyên độ dài tùy ý, cần ghi rõ:

1. w tối đa là bao nhiêu?
2. W của mô hình máy là bao nhiêu?
3. Phép hash và so sánh có được tính O(1) hay tính theo t = ceil(w/W)?
4. Thuật toán có duyệt từng bit hoặc từng digit của khóa không?

## 5. Direct addressing: thao tác theo khóa, bộ nhớ theo U

Direct-address table dùng một mảng có U ô. Với khóa x trong miền [L,H], chỉ số trực tiếp là:

\[
slot(x)=x-L.
\]

Mỗi ô có thể lưu trạng thái có/không hoặc một giá trị gắn với khóa. Vì vị trí được tính trực tiếp từ khóa, contains, add và remove đều O(1) trong word-RAM.

| Thao tác | Thời gian | Bộ nhớ |
| --- | --- | --- |
| contains(x) | O(1) | O(U) |
| add(x) | O(1) | O(U) |
| remove(x) | O(1) | O(U) |
| Quét toàn miền | O(U) | O(U) |

Nếu mỗi ô lưu một word W bit, bộ nhớ là O(U) words, tương đương O(UW) bits. Khởi tạo một mảng U ô cũng tốn O(U) thời gian. Vì vậy direct addressing phù hợp khi U đủ nhỏ hoặc phần lớn miền được sử dụng.

## 6. Bitset: một bit cho mỗi khóa

Nếu chỉ cần lưu membership, một bit cho mỗi khóa tiết kiệm hơn một word cho mỗi khóa:

\[
bit[slot(x)]\in\{0,1\}.
\]

Số byte dữ liệu thô cần thiết là:

\[
\left\lceil\frac{U}{8}\right\rceil.
\]

Ví dụ U = 1.000.000.000 cần 125.000.000 byte, xấp xỉ 119,2 MiB, chưa tính metadata. Một mảng 64-bit với một ô cho mỗi khóa sẽ cần khoảng 8 GB.

Với word có W bit, có thể xác định word index và bit offset, rồi bật/tắt/kiểm tra bằng OR, AND và mask. Mỗi thao tác trên một word là O(1). Quét toàn bitset cần O(U/W) lần đọc word; nếu xuất từng khóa đang bật, còn có chi phí O(n).

~~~python
class IntegerBitSet:
    def __init__(self, min_key, max_key):
        if type(min_key) is not int or type(max_key) is not int:
            raise TypeError("Miền khóa phải là số nguyên")
        if min_key > max_key:
            raise ValueError("Miền khóa không hợp lệ")

        self.min_key = min_key
        self.universe_size = max_key - min_key + 1
        self.bits = bytearray((self.universe_size + 7) // 8)

    def _position(self, key):
        if type(key) is not int:
            raise TypeError("Khóa phải là số nguyên")
        slot = key - self.min_key
        if not 0 <= slot < self.universe_size:
            raise ValueError("Khóa nằm ngoài miền")
        return divmod(slot, 8)

    def add(self, key):
        byte_index, bit_index = self._position(key)
        self.bits[byte_index] |= 1 << bit_index

    def discard(self, key):
        byte_index, bit_index = self._position(key)
        self.bits[byte_index] &= ~(1 << bit_index) & 0xFF

    def contains(self, key):
        try:
            byte_index, bit_index = self._position(key)
        except (TypeError, ValueError):
            return False
        return bool(self.bits[byte_index] & (1 << bit_index))


active = IntegerBitSet(100, 199)
active.add(107)
active.add(150)
assert active.contains(107)
assert not active.contains(108)
active.discard(107)
assert not active.contains(107)
~~~

Bitset chỉ lưu trạng thái membership. Nếu mỗi khóa cần một payload hoặc nhiều metadata, cần thêm mảng giá trị hoặc chọn cấu trúc khác.

## 7. Sparse set: duyệt N phần tử nhưng vẫn cấp phát theo U

Sparse set kết hợp hai mảng:

- sparse có U ô, ánh xạ khóa về vị trí trong dense.
- dense lưu N phần tử đang hoạt động ở đầu mảng.

Membership kiểm tra vị trí sparse[x] có nằm trong [0,N) và dense tại vị trí đó có đúng bằng x hay không. Khi xóa, chuyển phần tử cuối dense vào chỗ trống rồi cập nhật ánh xạ ngược.

| Thao tác | Thời gian |
| --- | --- |
| contains | O(1) |
| add | O(1) |
| remove bằng swap-with-last | O(1) |
| Duyệt phần tử đang có | O(n) |
| Khởi tạo sparse | O(U) |

Bộ nhớ là O(U+n) words, vì sparse vẫn cần một ô cho mỗi giá trị trong miền. Sparse set phù hợp khi U vừa đủ nhỏ để cấp phát, N có thể nhỏ hơn U đáng kể và cần duyệt nhanh các phần tử đang hoạt động. Nếu U cực lớn, hash set thường tiết kiệm hơn.

## 8. Hash set: bộ nhớ theo n và thời gian kỳ vọng

Hash set lưu các khóa thực sự có mặt trong bảng băm, không cần một ô cho mọi giá trị trong miền. Bộ nhớ thường là O(n), cộng phần trống để giữ load factor và metadata.

| Thao tác | Trung bình/kỳ vọng | Worst case |
| --- | --- | --- |
| Lookup | O(1) | O(n) |
| Insert | O(1) | O(n) |
| Delete | O(1) | O(n) |
| Duyệt toàn bộ | O(n) | O(n) |
| Bộ nhớ | O(n) | O(n) theo capacity |

Các cận O(1) là kỳ vọng khi hàm băm phân bố tốt và bảng được quản lý tải hợp lý; chúng không phải bảo đảm worst-case. Nếu khóa vừa một word, hash có thể được xem là O(1). Với khóa w-bit lớn hơn W, đọc toàn bộ khóa để hash có thể tốn O(ceil(w/W)).

Hash set phù hợp khi U rất lớn so với n, khóa có thể âm hoặc không nằm trong một khoảng liên tục, và thao tác chính là membership/add/remove.

## 9. Cây có thứ tự: chi phí theo n và so sánh khóa

Balanced BST như AVL hoặc Red-Black Tree duy trì thứ tự giữa các khóa. Nó hỗ trợ:

- Tìm, thêm, xóa trong O(log n) phép so sánh.
- Min/max trong O(log n), hoặc O(1) nếu giữ con trỏ cực trị.
- Predecessor/successor trong O(log n).
- Range query trong O(log n + r), với r là số kết quả.

Nếu một phép so sánh khóa w-bit cần O(ceil(w/W)) word operations, chi phí tìm kiếm có thể là:

\[
O\left(\log n\cdot\left\lceil\frac{w}{W}\right\rceil\right).
\]

Khi w <= W, biểu thức trở thành O(log n) theo word-RAM. Cây có thứ tự phù hợp khi cần predecessor, successor hoặc duyệt theo thứ tự; hash set không duy trì thứ tự khóa.

## 10. Bảng so sánh cấu trúc membership

| Cấu trúc | Membership | Bộ nhớ | Phụ thuộc chính |
| --- | --- | --- | --- |
| Direct addressing | O(1) | O(U) words | Miền U |
| Bitset | O(1) | O(U) bits | Miền U |
| Sparse set | O(1) | O(U+n) words | Miền U và tập đang hoạt động |
| Hash set | O(1) kỳ vọng | O(n) | Số khóa n và chất lượng hash |
| Balanced BST | O(log n) | O(n) | Số khóa n và chi phí so sánh |

Không có cấu trúc thắng trong mọi trường hợp. Direct addressing và bitset có truy cập trực tiếp nhưng tốn theo U; hash set tiết kiệm theo n nhưng không có thứ tự; balanced BST chậm hơn về membership nhưng hỗ trợ truy vấn thứ tự.

## 11. Counting sort: chi phí theo khoảng giá trị R

Counting sort phù hợp khi khóa nằm trong khoảng hẹp [L,H]. Đặt:

\[
R=H-L+1.
\]

Thuật toán tạo mảng đếm R ô, duyệt n phần tử để tăng bộ đếm tại slot x-L, rồi phát lại giá trị theo thứ tự.

- Thời gian: O(n+R).
- Bộ nhớ phụ: O(R) nếu chỉ đếm; phiên bản stable có output riêng cần thêm O(n).

Nếu R = O(n), thuật toán có thể chạy tuyến tính theo n. Nếu n = 100.000 nhưng R = 10^9, việc tạo mảng đếm đã quá tốn kém.

~~~python
def counting_sort_integers(values, min_key, max_key):
    if type(min_key) is not int or type(max_key) is not int:
        raise TypeError("Biên miền phải là số nguyên")
    if min_key > max_key:
        raise ValueError("Miền khóa không hợp lệ")

    universe_size = max_key - min_key + 1
    counts = [0] * universe_size

    for value in values:
        if type(value) is not int:
            raise TypeError("Giá trị phải là số nguyên")
        slot = value - min_key
        if not 0 <= slot < universe_size:
            raise ValueError("Có khóa nằm ngoài miền")
        counts[slot] += 1

    output = []
    for slot, frequency in enumerate(counts):
        output.extend([min_key + slot] * frequency)
    return output


values = [7, 3, 5, 3, 9, 4]
assert counting_sort_integers(values, 0, 9) == [3, 3, 4, 5, 7, 9]
assert counting_sort_integers([-3, 2, 0, -3], -3, 2) == [-3, -3, 0, 2]
~~~

Phiên bản trên sắp xếp số nguyên và không cần output stable theo payload. Nếu sắp xếp bản ghi có payload, dùng mảng prefix-sum và duyệt đầu vào ngược để tạo output ổn định.

## 12. Radix sort: chi phí theo số bit w

Radix sort xử lý khóa theo từng nhóm bit thay vì so sánh toàn bộ khóa. Chọn mỗi digit có r bit, cơ số B = 2^r. Số lượt cần thiết:

\[
d=\left\lceil\frac{w}{r}\right\rceil.
\]

Nếu mỗi lượt dùng stable counting sort, thời gian là:

\[
O(d(n+B))=
O\left(\left\lceil\frac{w}{r}\right\rceil(n+2^r)\right).
\]

Bộ nhớ phụ thường là O(n+B). Digit nhỏ làm số lượt tăng nhưng bucket ít; digit lớn giảm số lượt nhưng mảng đếm tăng theo hàm mũ. Ví dụ khóa 64-bit với r = 8 cần 8 lượt, mỗi lượt có 256 bucket.

Với số nguyên âm, một cách đơn giản là trừ giá trị nhỏ nhất khỏi mọi phần tử. Phép biến đổi x' = x - min(A) giữ nguyên thứ tự và tạo ra các số không âm; sau khi sắp xếp, cộng lại min(A).

## 13. Cài đặt LSD radix sort theo từng byte

Ví dụ dưới đây xử lý số nguyên âm và dương bằng cách dịch theo giá trị nhỏ nhất. Mỗi lượt dùng counting sort ổn định trên một digit. Số bit cần xử lý phụ thuộc vào max(A)-min(A), không nhất thiết bằng độ rộng của kiểu số nguyên gốc.

~~~python
def radix_sort_integers(values, bits_per_digit=8):
    if type(bits_per_digit) is not int or bits_per_digit <= 0:
        raise ValueError("bits_per_digit phải là số nguyên dương")
    if not values:
        return []

    if any(type(value) is not int for value in values):
        raise TypeError("Mọi giá trị phải là số nguyên")

    minimum = min(values)
    data = [value - minimum for value in values]
    max_bits = max(data).bit_length()

    base = 1 << bits_per_digit
    mask = base - 1
    shift = 0

    while shift < max_bits:
        counts = [0] * base

        for value in data:
            digit = (value >> shift) & mask
            counts[digit] += 1

        # Prefix sum: counts[digit] là số phần tử <= digit.
        for digit in range(1, base):
            counts[digit] += counts[digit - 1]

        output = [0] * len(data)
        for value in reversed(data):
            digit = (value >> shift) & mask
            counts[digit] -= 1
            output[counts[digit]] = value

        data = output
        shift += bits_per_digit

    return [value + minimum for value in data]


values = [9, -4, 2, -10, 0, 2, 255, -1]
assert radix_sort_integers(values) == sorted(values)
~~~

Tính ổn định của từng lượt là thiết yếu với LSD radix sort: khi xử lý digit cao hơn, thứ tự đã sắp xếp theo digit thấp hơn phải được bảo toàn cho các phần tử có cùng digit hiện tại.

Python hỗ trợ số nguyên độ dài tùy ý. Các phép dịch, trừ và bit_length trên số rất lớn có chi phí theo số limb; công thức O(d(n+B)) là số thao tác theo digit trong mô hình word-RAM, chưa tính chi phí nội bộ của big integer.

## 14. Khi nào counting sort và radix sort phù hợp?

| Đặc điểm dữ liệu | Counting sort | Radix sort |
| --- | --- | --- |
| Khoảng giá trị R nhỏ | Rất phù hợp | Có thể dùng |
| U rất lớn so với n | Thường không phù hợp | Thường phù hợp nếu w vừa phải |
| Khóa có độ rộng hữu hạn | Không phải yếu tố chính | Khai thác trực tiếp w |
| Bộ nhớ phụ | O(R), hoặc O(R+n) stable | O(n+2^r) |
| Số lượt | Một lần đếm và phát lại | ceil(w/r) lượt |

Comparison sort là lựa chọn tổng quát khi khóa không có miền hữu hạn thuận lợi hoặc khi yêu cầu ổn định/độ phức tạp triển khai quan trọng hơn. Cận dưới Omega(n log n) của sorting theo so sánh không áp dụng trực tiếp cho counting/radix sort vì chúng khai thác miền giá trị và biểu diễn bit.

## 15. Trie và cấu trúc khai thác độ rộng khóa

Binary trie đọc lần lượt w bit của khóa. Tìm kiếm, thêm và xóa cơ bản có O(w) thời gian; trie không nén có thể cần O(nw) node trong trường hợp xấu.

Các cấu trúc chuyên biệt có thể cải thiện truy vấn theo thứ tự:

- **van Emde Boas tree:** với U = 2^w, hỗ trợ membership, predecessor và successor trong O(log w) thời gian, nhưng bản chuẩn dùng O(U) bộ nhớ.
- **x-fast trie:** hash tiền tố ở từng độ sâu, tìm tiền tố dài nhất bằng binary search; predecessor/successor O(log w) kỳ vọng, bộ nhớ O(nw).
- **y-fast trie:** chỉ đưa khoảng n/w đại diện vào x-fast trie và lưu khóa trong bucket nhỏ; predecessor/successor O(log w) kỳ vọng, bộ nhớ O(n) kỳ vọng.

Các cấu trúc này chỉ đáng cân nhắc khi predecessor/successor là thao tác quan trọng và miền khóa nguyên phù hợp. Balanced BST thường đơn giản hơn và có O(log n) cho các truy vấn thứ tự.

## 16. Coordinate compression: biến miền lớn thành miền rank nhỏ

Nếu biết trước các khóa sẽ xuất hiện, có thể nén tọa độ:

1. Lấy các khóa phân biệt.
2. Sắp xếp tăng dần.
3. Gán khóa nhỏ nhất rank 0, khóa kế tiếp rank 1, ...
4. Dùng rank làm chỉ số cho mảng, Fenwick tree hoặc segment tree.

Ví dụ:

~~~text
Khóa gốc:   [-1000000, 7, 500, 9000000000]
Rank:       [0,        1, 2,   3]
~~~

Nén tọa độ cần O(n log n) thời gian và O(n) bộ nhớ cho việc sắp xếp/lưu ánh xạ. Nó giữ thứ tự so sánh nhưng không giữ khoảng cách số học: hai khóa cách nhau 1 và hai khóa cách nhau hàng tỷ vẫn có thể trở thành hai rank liên tiếp. Nếu bài toán cần độ dài khoảng thật, phải giữ khóa gốc hoặc trọng số khoảng.

## 17. Ví dụ chọn cấu trúc theo n, U và w

Giả sử n = 100.000:

| Miền khóa | U | w xấp xỉ | Cấu trúc nên cân nhắc |
| --- | ---: | ---: | --- |
| 0..200.000 | 200.001 | 18 bit | Bitset, sparse set, counting sort |
| 0..1.000.000.000 | 1.000.000.001 | 30 bit | Hash set, radix sort; bitset nếu 119 MiB chấp nhận được |
| 0..2^64-1 | 2^64 | 64 bit | Hash set, balanced BST, radix sort |
| Số nguyên 4096-bit | Rất lớn | 4096 bit | Hash set/BST với chi phí hash/compare theo độ rộng; radix nhiều lượt |

Với miền 30-bit, bitset cần khoảng 125 MB dữ liệu bit thô; mảng direct-address 64-bit cần khoảng 8 GB; counting sort có thể cần một tỷ bộ đếm. Hash set lưu theo n nên thường thực tế hơn nếu chỉ có 100.000 khóa.

Các con số trên là ước lượng bậc độ lớn. Bộ nhớ thực tế còn phụ thuộc kiểu phần tử, capacity, allocator, cache và overhead của runtime.

## 18. Lỗi thường gặp khi phân tích chi phí

| Sai lầm | Hậu quả | Cách tránh |
| --- | --- | --- |
| Chỉ xét n, bỏ qua U | Chọn mảng trực tiếp quá lớn | Tính U và tỷ lệ n/U |
| Đồng nhất U với w | Tính sai số bit hoặc bộ nhớ | U xấp xỉ 2^w; w là số bit |
| Giả định mọi số nguyên có chi phí O(1) | Đánh giá thấp hash/compare big integer | Dùng t = ceil(w/W) |
| Bỏ qua chi phí khởi tạo | Chỉ tính thao tác sau khi cấp phát | Tính O(U) khi tạo mảng trực tiếp |
| Dùng counting sort với R quá lớn | Tốn bộ nhớ và thời gian O(R) | Cân nhắc radix sort hoặc comparison sort |
| Chọn digit radix quá lớn | Mảng đếm 2^r tăng nhanh | Chọn r theo cache và bộ nhớ |
| Dùng radix sort không stable ở từng lượt | Kết quả LSD có thể sai | Giữ thứ tự tương đối trong mỗi pass |
| Dùng khóa âm làm chỉ số trực tiếp | Truy cập sai ô | Dùng offset x-L |
| Nén tọa độ rồi quên ánh xạ ngược | Không khôi phục được khóa gốc | Lưu mảng khóa đã sắp xếp |
| Coi hash set O(1) là worst-case | Ước lượng quá lạc quan | Ghi rõ expected và giả định hash |
| Bỏ qua overhead và cache | Ước lượng bộ nhớ/thời gian thiếu thực tế | Benchmark trên workload thật |

Ngoài ra, cần kiểm tra tràn số khi tính H-L+1, x-L hoặc kích thước cấp phát trong ngôn ngữ dùng số nguyên cố định. Phải xác thực miền khóa trước khi truy cập mảng.

## 19. Quy trình chọn cấu trúc theo workload

Khi gặp bài toán khóa số nguyên, hãy phân tích theo thứ tự:

1. **Đếm n:** có bao nhiêu khóa đang lưu?
2. **Xác định miền:** khóa nằm trong [L,H] hay toàn bộ miền w-bit?
3. **Tính U:** với miền liên tục, U = H-L+1.
4. **Tính w:** w = ceil(log2 U); xác định khóa có vừa word W không.
5. **Chọn membership:** direct addressing/bitset nếu U nhỏ; sparse set nếu cần duyệt dense; hash set nếu U lớn so với n.
6. **Chọn truy vấn thứ tự:** balanced BST hoặc cấu trúc integer-specific nếu cần predecessor/successor.
7. **Chọn thuật toán sắp xếp:** counting sort khi R nhỏ; radix sort khi w hữu hạn và miền rộng; comparison sort cho trường hợp tổng quát.
8. **Tính bit cost:** nếu w > W, cộng chi phí đọc/hash/so sánh nhiều word.
9. **Ước lượng bộ nhớ:** phân biệt words, bits, O(U), O(n) và overhead thực tế.
10. **Benchmark:** đo dữ liệu thật, tỷ lệ n/U, phân bố khóa và tần suất thao tác.

## 20. Câu hỏi tự kiểm tra và bài tập

1. n, U và w biểu diễn ba đại lượng nào?
2. Vì sao hai tập có cùng n nhưng U khác nhau có thể cần cấu trúc khác nhau?
3. Direct addressing có membership O(1) nhưng bộ nhớ O(U) vì sao?
4. Bitset cần bao nhiêu byte để biểu diễn U trạng thái?
5. Sparse set khác direct-address table ở cách duyệt phần tử đang có thế nào?
6. Vì sao hash set có O(1) kỳ vọng nhưng O(n) worst case?
7. Khi w lớn hơn W, hash và so sánh khóa có thể tốn O(ceil(w/W)) vì sao?
8. Counting sort có thời gian O(n+R) phù hợp với miền nào?
9. Radix sort với digit r bit cần bao nhiêu lượt?
10. Vì sao mỗi lượt LSD radix sort phải stable?
11. Predecessor khác membership như thế nào?
12. Vì sao van Emde Boas tree có thể tốn O(U) bộ nhớ dù truy vấn O(log w)?
13. Coordinate compression giữ tính chất nào và làm mất thông tin nào?
14. Nếu n nhỏ nhưng U = 2^64, nên tránh cấu trúc nào?
15. Vì sao một thuật toán ít word operations hơn vẫn có thể chậm hơn trong thực tế?

**Bài tập ngắn**

- Một tập có 500 ID trong miền 0..999. Hãy xác định n, U, w và tính số byte bitset tối thiểu.
- Một tập có 1.000 khóa trong miền [0,10^9). Giải thích vì sao direct-address table và counting sort không phù hợp.
- Với khóa 64-bit và digit 8-bit, tính số lượt radix sort.
- Với miền [-20,30], viết công thức offset để ánh xạ khóa sang chỉ số mảng.
- Một hệ thống cần membership, predecessor và range query. So sánh hash set với balanced BST.

**Ghi nhớ:** n đo số phần tử thực tế, U đo số khóa có thể có, w đo số bit của khóa và W là số bit một word máy. Direct addressing/bitset có thao tác O(1) nhưng bộ nhớ theo U; hash set có bộ nhớ theo n và thao tác O(1) kỳ vọng; counting sort phụ thuộc n+R; radix sort phụ thuộc số lượt theo w. Khi khóa lớn hơn một word, chi phí hash và so sánh còn phụ thuộc số word cần đọc. Hãy phân tích cả n, U, w, W và ngân sách bộ nhớ trước khi chọn cấu trúc.

