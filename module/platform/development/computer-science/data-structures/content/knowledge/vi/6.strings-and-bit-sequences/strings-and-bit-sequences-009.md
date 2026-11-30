# Đặt, xóa, kiểm tra và duyệt các bit đang bật

## 1. Bài toán: quản lý một tập trạng thái bằng bit

Giả sử một dịch vụ có 128 tính năng được đánh số từ 0 đến 127. Mỗi tài khoản có thể bật hoặc tắt từng tính năng. Ta cần trả lời nhanh bốn câu hỏi:

1. **Đặt bit (set):** bật tính năng ở vị trí i.
2. **Xóa bit (clear):** tắt tính năng ở vị trí i.
3. **Kiểm tra bit (test):** tính năng ở vị trí i có đang bật không?
4. **Duyệt bit đang bật:** liệt kê đúng các vị trí có giá trị 1.

Có thể dùng mảng boolean, tập hợp chỉ số (set) hoặc **dãy bit (bit sequence/bitset)**. Dãy bit biểu diễn mỗi trạng thái bằng một bit, nên thích hợp khi các vị trí nằm trong một **miền chỉ số nguyên không âm đã biết** và số lượng vị trí có thể khá lớn.

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES**, người học xây dựng nền tảng qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; phân tích bất biến, thao tác, độ phức tạp thời gian và bộ nhớ để chọn cấu trúc phù hợp. Ở chương **Chuỗi và dãy bit**, bài này làm rõ cách dùng biểu diễn bit để tối ưu lưu trạng thái, cũng như điều kiện để các phép toán thực sự hiệu quả.

**Mục tiêu học tập:** Sau bài học, bạn có thể biểu diễn tập chỉ số bằng bit; viết đúng phép đặt, xóa, kiểm tra; giải thích hai cách duyệt toàn bộ vị trí và duyệt riêng bit 1; sử dụng kỹ thuật **lowbit**; phân tích chi phí trên một từ máy và trên bitset nhiều từ; tránh sai sót về chỉ số, độ rộng, kiểu có dấu và bit thừa.

## 2. Mô hình biểu diễn: vị trí i ứng với bit thứ i

Giả sử có U vị trí hợp lệ: \(0,1,\ldots,U-1\). Đặt bit ở vị trí i bằng 1 nghĩa là phần tử i **thuộc tập**; đặt bằng 0 nghĩa là phần tử i **không thuộc tập**.

Với một số nguyên không âm M, bit thứ i là hệ số của \(2^i\) trong biểu diễn nhị phân. Chẳng hạn:

~~~text
Chỉ số bit:     7  6  5  4  3  2  1  0
Giá trị bit:    0  0  1  0  1  0  1  0
                \______M = 00101010₂____/

Các vị trí đang bật: {1, 3, 5}
Giá trị số nguyên: 2¹ + 2³ + 2⁵ = 42
~~~

**Quy ước trong bài:** đánh số bit từ **0**, bit 0 là bit có trọng số nhỏ nhất (least significant bit, LSB). Một dãy bit lưu trong nhiều từ máy vẫn giữ quy ước chỉ số logic này, bất kể cách biểu diễn byte trong bộ nhớ của phần cứng.

Hai dạng lưu trữ phổ biến:

| Dạng | Ý tưởng | Khi nào phù hợp? |
| --- | --- | --- |
| **Bitmask trong một số nguyên** | Dùng các phép toán bit trên một giá trị nguyên | Cờ trạng thái, tập chỉ số nhỏ, phép hợp/giao nhanh |
| **Bitset nhiều từ máy** | Chia U bit thành các từ 32/64 bit hoặc kiểu tương đương | Miền chỉ số lớn, truy cập từng bit trong vùng nhớ gọn |

Với bitset nhiều từ **w bit mỗi từ**, chỉ số i tương ứng với:

\[
\operatorname{wordIndex}(i)=\left\lfloor i/w\right\rfloor,
\qquad
\operatorname{bitOffset}(i)=i\bmod w.
\]

Ví dụ với w = 64, vị trí 70 nằm trong **từ thứ 1**, tại **offset 6**, vì \(70=1\cdot64+6\). Với U = 130, cần \(\lceil130/64\rceil=3\) từ; từ cuối chỉ có hai bit logic hợp lệ (vị trí 128 và 129).

## 3. Bất biến nền tảng trước mọi thao tác

Một bitset có kích thước logic U cần giữ ba bất biến:

1. **Miền chỉ số:** chỉ chấp nhận \(0\le i<U\).
2. **Giá trị bit:** mỗi vị trí biểu diễn đúng một trạng thái 0 hoặc 1.
3. **Bit ngoài miền:** các bit từ vị trí U trở lên không được xuất hiện trong kết quả logic; khi lưu theo nhiều từ, các bit dư của từ cuối phải bằng 0 hoặc được che khi thao tác.

Với một mask trong số nguyên không âm, có thể định nghĩa:

\[
\text{validMask}=(1\ll U)-1,\qquad
0\le M\le\text{validMask}.
\]

Trong đó \(\ll\) là phép dịch trái. Với U = 8, validMask bằng 0b11111111. Nếu một phép toán tạo bit ngoài miền, ta có thể giới hạn bằng:

\[
M\leftarrow M\ \&\ \text{validMask}.
\]

Khi dùng bitset làm tập hợp, phép set và clear **không làm thay đổi U**; chúng chỉ thay đổi trạng thái thành viên tại một vị trí hợp lệ. Nếu cần tăng số lượng vị trí cho phép, đó là thao tác **đổi kích thước biểu diễn** riêng.

## 4. Bốn phép toán cốt lõi

Cho mask không âm M và chỉ số i hợp lệ, tạo **mặt nạ một bit**:

\[
b=1\ll i.
\]

Mặt nạ b chỉ có bit thứ i bằng 1, những bit còn lại bằng 0.

| Thao tác | Công thức | Giải thích |
| --- | --- | --- |
| **Set i** | \(M\leftarrow M\ \vert\ b\) | OR biến bit i thành 1, giữ nguyên bit khác |
| **Clear i** | \(M\leftarrow M\ \&\ \sim b\) | AND với NOT(b) biến bit i thành 0 |
| **Test i** | \((M\ \&\ b)\ne0\) | Kết quả khác 0 khi bit i đang bật |
| **Toggle i** (mở rộng) | \(M\leftarrow M\ \oplus\ b\) | XOR đảo riêng bit i |

Ký hiệu \(\vert\) là OR, \(\&\) là AND, \(\sim\) là NOT và \(\oplus\) là XOR.

### 4.1. Đặt bit: OR với mặt nạ

~~~text
M      = 0010 0010  (bit 1 và 5 bật)
1 << 3 = 0000 1000
M | b  = 0010 1010  (bit 1, 3, 5 bật)
~~~

Nếu bit i đã là 1, đặt lại **không làm thay đổi kết quả**. Tính chất này gọi là **idempotent**: set(set(M, i), i) = set(M, i). Phép set **không phải toggle**.

### 4.2. Xóa bit: AND với phần bù của mặt nạ

~~~text
M       = 0010 1010
1 << 3  = 0000 1000
~b      = 1111 0111  (minh họa trên đúng 8 bit)
M & ~b  = 0010 0010
~~~

Nếu bit i vốn bằng 0, clear cũng **không làm thay đổi kết quả**. Clear phải giữ nguyên mọi bit khác.

**Điểm dễ nhầm:** Trong Python, số nguyên không bị giới hạn cố định ở 8, 32 hay 64 bit. Biểu thức NOT của một số nguyên dương trả số âm theo quy tắc biểu diễn hai bù vô hạn. Dùng **M & ~(1 << i)** vẫn xóa đúng bit trong M không âm; nhưng nếu muốn thao tác **phủ định toàn bộ một dãy U bit**, phải che bằng validMask, không thể chỉ dùng NOT(M) rồi xem là một tập bit hữu hạn.

### 4.3. Kiểm tra bit: AND rồi so với 0

~~~text
M      = 0010 1010
1 << 5 = 0010 0000
M & b  = 0010 0000  -> khác 0: bit 5 bật

1 << 4 = 0001 0000
M & b  = 0000 0000  -> bằng 0: bit 4 tắt
~~~

Kiểm tra **không thay đổi M**. Nếu chỉ cần trạng thái boolean, hãy so kết quả với 0 để tránh nhầm giá trị mặt nạ (ví dụ 32) với giá trị boolean 1.

### 4.4. Toggle khác set và clear

Toggle đảo 0 thành 1 và 1 thành 0. Toggle hữu ích cho các bộ công tắc nhưng **không thay cho set** khi yêu cầu là “đảm bảo bit i bật”. Gọi toggle hai lần sẽ trả lại trạng thái ban đầu; gọi set hai lần thì bit vẫn bật.

## 5. Ví dụ Python: một lớp bitset có kích thước cố định

Python hỗ trợ số nguyên không âm với số bit lớn tùy nhu cầu và giới hạn bộ nhớ. Ta có thể dùng số nguyên làm mask nhưng cần **kiểm tra chỉ số** để không vô tình bật bit ngoài miền logic.

~~~python
class FixedBitSet:
    def __init__(self, size: int):
        if not isinstance(size, int) or isinstance(size, bool) or size < 0:
            raise ValueError("size phải là số nguyên không âm")
        self._size = size
        self._bits = 0

    def _check(self, index: int) -> None:
        if (not isinstance(index, int) or isinstance(index, bool)
                or not 0 <= index < self._size):
            raise IndexError("chỉ số bit ngoài miền")

    def set(self, index: int) -> None:
        self._check(index)
        self._bits |= 1 << index

    def clear(self, index: int) -> None:
        self._check(index)
        self._bits &= ~(1 << index)

    def test(self, index: int) -> bool:
        self._check(index)
        return bool(self._bits & (1 << index))

    def count(self) -> int:
        return self._bits.bit_count()

    def active_indices(self):
        # Sinh chỉ số của từng bit bật, theo thứ tự tăng dần.
        remaining = self._bits
        while remaining:
            lowest = remaining & -remaining
            yield lowest.bit_length() - 1
            remaining &= remaining - 1

flags = FixedBitSet(12)
flags.set(1)
flags.set(5)
flags.set(10)
flags.set(5)                   # Đặt lại bit đã bật: không đổi

assert flags.test(1) is True
assert flags.test(4) is False
assert flags.count() == 3
assert list(flags.active_indices()) == [1, 5, 10]

flags.clear(5)
assert flags.count() == 2
assert list(flags.active_indices()) == [1, 10]
~~~

**Điều cần quan sát:** Cấu trúc không cấp sẵn một đối tượng boolean cho mỗi chỉ số. Thuộc tính _bits lưu giá trị nhị phân; _size giới hạn miền chỉ số. Phương thức active_indices chỉ duyệt **các bit bằng 1**, không trả về những vị trí đang tắt.

Trong Python, phép toán trên số nguyên rất lớn có thể phải xử lý nhiều “limb” nội bộ, nên không nên tự gán mọi phép dịch/AND/OR của số nguyên tùy độ dài là O(1). Phân tích chính xác sẽ được trình bày ở phần độ phức tạp.

## 6. Duyệt bit đang bật: hai chiến lược

Giả sử U là số vị trí có thể có và k là số bit đang bật, với \(0\le k\le U\).

### 6.1. Cách đơn giản: kiểm tra từng vị trí

~~~python
def active_by_scanning(mask: int, size: int):
    for index in range(size):
        if mask & (1 << index):
            yield index

assert list(active_by_scanning(0b00101010, 8)) == [1, 3, 5]
~~~

Ưu điểm: dễ đọc, dễ suy luận và phù hợp khi cần **đọc cả bit 0 lẫn bit 1**. Nhược điểm: phải lặp qua **U vị trí** ngay cả khi chỉ có một bit đang bật. Theo mô hình mỗi phép kiểm tra bit có chi phí hằng số, vòng lặp chạy O(U) lần kiểm tra.

### 6.2. Cách duyệt bit 1: loại từng bit thấp nhất

Hai đẳng thức quan trọng với **M > 0**:

\[
\operatorname{lowbit}(M)=M\ \&\ (-M),
\]

\[
\operatorname{removeLowbit}(M)=M\ \&\ (M-1).
\]

Lowbit chỉ giữ lại **bit 1 có vị trí thấp nhất**. Biểu thức thứ hai xóa **đúng bit 1 thấp nhất** mà giữ nguyên các bit 1 cao hơn.

~~~text
M            = 1011 0000  (bit 4, 5, 7 bật)
M - 1        = 1010 1111
M & (M - 1)  = 1010 0000  (bit 4 đã tắt)

M & (-M)     = 0001 0000  (lowbit ứng với vị trí 4)
~~~

Thuật toán:

1. Chừng nào M khác 0, bit 1 thấp nhất vẫn tồn tại.
2. Tìm vị trí của lowbit.
3. Xuất vị trí đó.
4. Xóa bit vừa xử lý bằng phép AND với M - 1.
5. Lặp lại tới khi M bằng 0.

~~~python
def iter_set_bits(mask: int):
    if mask < 0:
        raise ValueError("mask phải không âm")

    while mask:
        lowest = mask & -mask
        index = lowest.bit_length() - 1
        yield index
        mask &= mask - 1

assert list(iter_set_bits(0b10110000)) == [4, 5, 7]
assert list(iter_set_bits(0)) == []
~~~

**Bất biến vòng lặp:** Mỗi bước xóa đúng **một bit đang bật**, các bit bật chưa xử lý vẫn giữ nguyên; vì vậy số lần lặp **đúng bằng k**. Các chỉ số được xuất theo thứ tự tăng dần. Đối với một từ máy có độ rộng cố định, nơi phép AND, trừ, tìm bit thấp nhất đều có chi phí hằng số, thời gian duyệt là O(k) sau khi có mặt nạ.

Với **số nguyên độ chính xác tùy ý trong Python**, số lượt lặp vẫn là k nhưng chi phí các phép toán số nguyên có thể phụ thuộc số từ máy cần biểu diễn mask. Vì vậy không được tự suy rằng tổng **thời gian thực tế luôn O(k)** độc lập với U.

### 6.3. Vì sao không cần tìm bit 0?

Khi đối tượng chỉ cần **danh sách tính năng đang bật**, duyệt từ 0 đến U - 1 có thể tốn nhiều lượt kiểm tra vô ích, nhất là khi U lớn và k nhỏ. Lowbit bỏ qua trực tiếp các đoạn 0 ở mức logic. Nếu bài toán cần xây **mảng boolean dài U** hoặc kiểm tra từng trạng thái, chiến lược quét đủ U vị trí vẫn phù hợp hơn.

## 7. C++20: thao tác với một từ 64 bit

Trên một **uint64_t**, chỉ số hợp lệ là 0 đến 63. Nên dùng **kiểu không dấu** và mặt nạ có kiểu rõ ràng để tránh nhầm phép dịch trên số có dấu.

~~~cpp
#include <bit>
#include <cassert>
#include <cstdint>
#include <vector>

std::vector<unsigned> active_bits(std::uint64_t mask) {
    std::vector<unsigned> result;
    while (mask != 0) {
        // Chỉ gọi sau khi đã xác nhận mask khác 0.
        const unsigned index = std::countr_zero(mask);
        result.push_back(index);
        mask &= mask - std::uint64_t{1};
    }
    return result;
}

int main() {
    std::uint64_t flags = 0;
    const unsigned i = 5; // Chỉ số phải nhỏ hơn 64.
    const std::uint64_t bit = std::uint64_t{1} << i;

    flags |= bit;                          // Set
    assert((flags & bit) != 0);            // Test
    flags &= ~bit;                         // Clear
    assert((flags & bit) == 0);

    flags |= std::uint64_t{1} << 1;
    flags |= std::uint64_t{1} << 3;
    flags |= std::uint64_t{1} << 60;
    assert((active_bits(flags) ==
            std::vector<unsigned>{1, 3, 60}));
    assert(std::popcount(flags) == 3);
}
~~~

**std::countr_zero** đếm số bit 0 liên tiếp từ đầu có trọng số thấp; trên một số khác 0, kết quả chính là **chỉ số bit 1 thấp nhất**. Trong C++20 nó thuộc thư viện **bit**. Hàm **std::popcount** đếm số bit 1.

**Bẫy quan trọng:** Dịch số 64 bit đi 64 vị trí hoặc hơn là không hợp lệ trong C++, nên phải kiểm tra **i < 64** trước khi tạo mặt nạ. Tránh dùng **1 << i** với 1 là int có dấu rồi cố dịch tới bit cao; ưu tiên **std::uint64_t{1} << i**. Trong ví dụ, i là 5 để minh họa, nhưng API nhận i từ bên ngoài phải xác thực đầy đủ.

## 8. Bitset nhiều từ 64 bit: xử lý miền lớn

Khi U lớn hơn 64, một lựa chọn là mảng các từ **uint64_t**, mỗi từ giữ 64 vị trí. Vị trí i có:

- Chỉ số từ: **i / 64**.
- Vị trí trong từ: **i % 64**.
- Mặt nạ trong từ: **uint64_t{1} << (i % 64)**.

Đoạn mã C++20 sau dùng giao diện minh họa gồm set, clear, test và duyệt các bit đang bật. Tất cả thay đổi đều đi qua kiểm tra chỉ số, nên các bit ngoài miền logic U không bị bật.

~~~cpp
#include <bit>
#include <cassert>
#include <cstddef>
#include <cstdint>
#include <stdexcept>
#include <vector>

class BitSet {
    std::size_t size_;
    std::vector<std::uint64_t> words_;

    void check(std::size_t i) const {
        if (i >= size_) {
            throw std::out_of_range("bit index");
        }
    }

public:
    explicit BitSet(std::size_t size)
        : size_(size),
          words_(size / 64 + (size % 64 != 0), 0) {}

    void set(std::size_t i) {
        check(i);
        words_[i / 64] |= std::uint64_t{1} << (i % 64);
    }

    void clear(std::size_t i) {
        check(i);
        words_[i / 64] &= ~(std::uint64_t{1} << (i % 64));
    }

    bool test(std::size_t i) const {
        check(i);
        return (words_[i / 64] &
                (std::uint64_t{1} << (i % 64))) != 0;
    }

    std::vector<std::size_t> active_indices() const {
        std::vector<std::size_t> result;
        for (std::size_t w = 0; w < words_.size(); ++w) {
            std::uint64_t value = words_[w];
            while (value != 0) {
                const auto offset = std::countr_zero(value);
                result.push_back(w * 64 + offset);
                value &= value - std::uint64_t{1};
            }
        }
        return result;
    }
};

int main() {
    BitSet flags(130);
    flags.set(0);
    flags.set(64);
    flags.set(129);
    assert(flags.test(64));
    assert((flags.active_indices() ==
            std::vector<std::size_t>{0, 64, 129}));

    flags.clear(64);
    assert(!flags.test(64));
    assert((flags.active_indices() ==
            std::vector<std::size_t>{0, 129}));
}
~~~

**Đặc điểm chính:**

- U = 130 dùng ba từ 64 bit, không cần một đối tượng boolean riêng cho mỗi vị trí.
- Mỗi lần set/clear/test hợp lệ chỉ tìm **một từ** rồi thực hiện phép toán trên nó.
- Duyệt quét lần lượt các từ và chỉ lặp thêm cho bit đang bật. Từ có giá trị 0 được bỏ qua ngay.
- Không bit nào ngoài U được tạo bởi các thao tác công khai. Nếu bitset nhận dữ liệu thô từ tệp hoặc từ phép NOT toàn bộ, phải **che bit thừa ở từ cuối** trước khi duyệt.

Đây là minh họa về cấu trúc; thư viện chuẩn có thể cung cấp bitset tối ưu sẵn như **std::bitset<N>** với N xác định ở thời điểm biên dịch, hoặc **BitSet** trong Java khi cần bitset có thể mở rộng.

## 9. Độ phức tạp thời gian và bộ nhớ

Đặt:

- U: số vị trí bit logic.
- w: số bit trên một từ máy (ví dụ 64).
- W = \(\lceil U/w\rceil\): số từ cần lưu.
- k: số bit đang bật.

Trong mô hình các phép toán trên **một từ máy w bit** có chi phí O(1):

| Thao tác | Một từ máy, U ≤ w | Bitset W từ | Ghi chú |
| --- | --- | --- | --- |
| Set một bit | O(1) | O(1) | Xác định từ rồi OR với mặt nạ |
| Clear một bit | O(1) | O(1) | AND với phần bù mặt nạ |
| Test một bit | O(1) | O(1) | Đọc một từ và AND |
| Duyệt từng vị trí | O(U) phép kiểm tra | O(U) phép kiểm tra | Cần đọc cả bit 0 nếu duyệt đủ |
| Duyệt chỉ bit 1 | O(k) bằng lowbit | O(W + k) | Bitset nhiều từ vẫn phải đi qua các từ rỗng nếu không có chỉ mục phụ |
| Đếm bit 1 | O(1) nếu có popcount từ máy | O(W) | Duyệt W từ để cộng popcount |
| Làm rỗng toàn bộ | O(1) với một từ | O(W) | Ghi lại các từ bằng 0 |
| Bộ nhớ lưu bit | O(1) từ máy | O(W) từ máy, tương đương O(U) bit | Chưa kể metadata/allocator |

**Lưu ý về Python:** Một số nguyên có độ rộng tùy ý không phải một từ máy cố định. Phép dịch, OR, AND, trừ hay đếm bit trên số rất dài có thể tăng chi phí theo số chữ số máy bên trong; vì vậy bảng O(1) **không áp dụng nguyên xi** cho mặt nạ Python có hàng triệu bit. Đoạn code Python ở trên minh họa đúng thuật toán và số lượt duyệt, còn độ phức tạp thời gian cần tính theo mô hình số nguyên nhiều từ.

### 9.1. Tính chi phí bộ nhớ

Một bitset dày lưu tối thiểu khoảng U bit dữ liệu, tương đương **U/8 byte** trước phần làm tròn theo từ máy và metadata. Chẳng hạn với 1.000.000 vị trí, vùng bit thuần là khoảng 125.000 byte (chưa tính overhead).

Trong khi đó, một mảng boolean hoặc hash set của chỉ số có thể tốn nhiều byte mỗi phần tử, tùy ngôn ngữ và runtime. Tuy nhiên, **nếu U cực lớn và chỉ vài vị trí được bật**, cấp cả bitset có thể lãng phí; một hash set của k chỉ số hoặc cấu trúc bitset thưa có thể tốt hơn.

### 9.2. Duyệt thưa và duyệt dày

- **Dữ liệu dày:** k gần U; quét theo từ và popcount thường phù hợp, bitset tiết kiệm dung lượng.
- **Dữ liệu thưa trên miền nhỏ:** lowbit cho phép bỏ qua bit 0, số lượt xử lý bit chỉ bằng k.
- **Dữ liệu rất thưa trên miền khổng lồ:** quét W từ rỗng vẫn mất O(W); hash set hoặc dạng nén/sparse bitset có thể hợp lý.

## 10. Các phép toán tập hợp trên bitset

Khi một bitset biểu diễn tập hợp các chỉ số, các phép toán bit cũng biểu diễn phép toán tập hợp:

| Phép toán tập hợp | Công thức mask | Ví dụ dùng |
| --- | --- | --- |
| **Hợp A ∪ B** | A OR B | Tập quyền được cấp từ hai nhóm |
| **Giao A ∩ B** | A AND B | Quyền có trong cả hai nhóm |
| **Hiệu A \ B** | A AND NOT B | Quyền của A nhưng không thuộc B |
| **Hiệu đối xứng A △ B** | A XOR B | Quyền chỉ có trong đúng một nhóm |
| **Phần bù trong miền U** | NOT A AND validMask | Các vị trí còn tắt |

~~~python
size = 8
valid_mask = (1 << size) - 1
a = 0b00101010  # {1, 3, 5}
b = 0b00110010  # {1, 4, 5}

assert list(iter_set_bits(a | b)) == [1, 3, 4, 5]
assert list(iter_set_bits(a & b)) == [1, 5]
assert list(iter_set_bits(a & ~b)) == [3]
assert list(iter_set_bits(a ^ b)) == [3, 4]
assert list(iter_set_bits((~a) & valid_mask)) == [0, 2, 4, 6, 7]
~~~

**Tiền điều kiện:** Cả hai bitset phải dùng **cùng cách ánh xạ chỉ số → ý nghĩa** và cùng kích thước logic hoặc quy tắc mở rộng rõ ràng. Nếu bit 3 đại diện cho “quản trị” trong A nhưng là “được xem báo cáo” trong B, phép AND/OR tuy đúng về mặt bit vẫn vô nghĩa về mặt nghiệp vụ.

## 11. Các lỗi phổ biến

### 11.1. Lẫn chỉ số và mặt nạ

Nếu i = 5, mặt nạ là \(1\ll5=32\), **không phải 5**. Biểu thức M OR 5 bật các vị trí 0 và 2, không phải vị trí 5.

### 11.2. Truy cập ngoài miền và dịch vượt độ rộng

Bitset U vị trí chỉ chấp nhận i trong khoảng 0 đến U - 1. Với kiểu C++ uint64_t, dịch trái 64 hoặc nhiều hơn là không hợp lệ. Với Python, 1 << 64 hợp lệ về mặt ngôn ngữ nhưng **vẫn sai miền** nếu bitset chỉ có U = 64.

### 11.3. Dùng số nguyên âm làm bitset không giới hạn

Python biểu diễn NOT theo quy tắc hai bù vô hạn: NOT(0) = -1, có thể được hiểu như vô hạn bit 1 khi kết hợp phép AND. Nếu muốn phủ định trong miền U bit, luôn dùng **validMask** để giới hạn:

~~~python
size = 8
bits = 0b00001010
complement = (~bits) & ((1 << size) - 1)
assert complement == 0b11110101
~~~

### 11.4. Nhầm duyệt bit 1 với duyệt mọi vị trí

Hàm duyệt bằng lowbit trả đúng **các vị trí đang bật**. Nó không trả về trạng thái của những bit 0, không bảo đảm một danh sách dài U và không phù hợp nếu người gọi cần kiểm tra đủ mọi vị trí.

### 11.5. Quên che bit thừa ở từ cuối

Bitset có U = 70 nhưng lưu bằng hai từ 64 bit sẽ có 58 bit **không thuộc miền** ở từ thứ hai. Sau các phép NOT, nạp dữ liệu nhị phân hoặc gộp bitset, cần đảm bảo những bit này được xóa trước khi đếm/duyệt. Nếu không, kết quả có thể chứa chỉ số lớn hơn 69.

### 11.6. Nhầm thứ tự bit với thứ tự byte

“Bit i” trong thuật toán là vị trí có trọng số \(2^i\). Cách một từ máy được lưu thành byte trong RAM hoặc gửi qua mạng chịu ảnh hưởng **endianness** và giao thức serialization. Khi trao đổi bitset giữa hệ thống, phải thống nhất số bit logic, cách đánh chỉ số và thứ tự byte; không chỉ gửi vùng nhớ thô rồi giả định các bên hiểu giống nhau.

### 11.7. Thay đổi cùng một bitset từ nhiều luồng

Hai luồng cùng set/clear trên **cùng một từ** có thể làm mất cập nhật nếu phép đọc–sửa–ghi không được đồng bộ. Khi dùng bitset chia sẻ trong xử lý đồng thời, cần khóa hoặc các phép toán nguyên tử thích hợp theo thiết kế; phép toán bit về mặt cú pháp không mặc nhiên là một cập nhật nguyên tử.

## 12. Lựa chọn cấu trúc dữ liệu cho bài toán cụ thể

| Nhu cầu | Cấu trúc thường phù hợp | Lý do |
| --- | --- | --- |
| Vài chục cờ trạng thái với ID từ 0 | Một mask 32/64 bit | Set/clear/test và hợp/giao rất gọn |
| Hàng triệu vị trí liên tiếp, phần lớn có thể bật | Bitset nhiều từ | Dùng gần một bit mỗi vị trí |
| Miền ID rất lớn nhưng chỉ ít ID xuất hiện | Hash set hoặc bitset thưa | Tránh cấp vùng bit theo U |
| Cần tra cứu đối tượng theo ID kèm metadata | Hash map | Lưu khóa–giá trị, không chỉ bit trạng thái |
| Cần duyệt các ID theo thứ tự tăng dần | Bitset với active_indices, hoặc cây có thứ tự | Tùy độ lớn miền, mật độ và loại cập nhật |
| Các ID là chuỗi dài, không ánh xạ sẵn sang số | Hash set/map; hoặc thêm lớp ánh xạ ID → chỉ số | Bitset cần miền chỉ số xác định |
| Tập đỉnh đồ thị là số nguyên nhỏ | Bitset có thể làm tập visited | Giảm bộ nhớ so với set trong một số trường hợp |

Bitset không thay thế hoàn toàn **mảng**, **bảng băm** hay **đồ thị**. Nó lưu hiệu quả một **tập nhãn boolean trên chỉ số**. Nếu bài toán có giá trị phức tạp, cần quan hệ hoặc cần lưu thứ tự đến của phần tử, các cấu trúc khác vẫn cần thiết.

## 13. Ví dụ tích hợp: tập đỉnh đã thăm trong duyệt đồ thị

Với một đồ thị có đỉnh từ 0 đến U - 1, thuật toán BFS/DFS thường cần tập **visited**. Nếu U biết trước và không quá lớn, có thể dùng bitset để đánh dấu các đỉnh đã đi qua. Queue tiếp tục chịu trách nhiệm thứ tự xử lý BFS, còn bitset chỉ lưu trạng thái đã thăm.

~~~python
from collections import deque

def bfs_with_bitset(graph, start, vertex_count):
    if not 0 <= start < vertex_count:
        raise ValueError("đỉnh bắt đầu không hợp lệ")
    visited = FixedBitSet(vertex_count)
    pending = deque([start])
    visited.set(start)
    order = []

    while pending:
        u = pending.popleft()
        order.append(u)
        for v in graph[u]:
            if not 0 <= v < vertex_count:
                raise ValueError("đỉnh kề ngoài miền")
            if not visited.test(v):
                visited.set(v)
                pending.append(v)
    return order, list(visited.active_indices())

graph = [[1, 2], [3], [3], []]
order, seen = bfs_with_bitset(graph, 0, 4)
assert order == [0, 1, 2, 3]
assert seen == [0, 1, 2, 3]
~~~

**Liên hệ độ phức tạp:** BFS trên danh sách kề vẫn duyệt các đỉnh/cạnh với chi phí theo O(V + E) trong mô hình thao tác visited O(1). Dùng bitset nhiều từ thay hash set chủ yếu đổi **biểu diễn tập visited** và chi phí bộ nhớ; không làm biến mất công việc đọc cạnh. Trên Python với integer mask rất dài, chi phí kiểm tra bit có thể phụ thuộc độ dài biểu diễn, nên không được áp dụng O(1) một cách máy móc cho mọi V.

## 14. Bài tập thực hành và gợi ý

### Bài 1 — Set, clear và test

Cho mask ban đầu 0b00101010 với miền 8 bit. Thực hiện lần lượt: set(4), clear(1), test(5), test(1). Hãy viết mask nhị phân sau mỗi bước và tập vị trí đang bật.

**Gợi ý:** Ban đầu {1, 3, 5}; sau set(4) là {1, 3, 4, 5}; sau clear(1) là {3, 4, 5}. Test(5) đúng và test(1) sai.

### Bài 2 — Duyệt bằng lowbit

Cho M = 0b10110000. Hãy ghi mỗi giá trị của lowbit và M sau khi xóa bit thấp nhất. Có bao nhiêu vòng lặp?

**Gợi ý:** Các vị trí là 4, 5, 7; số vòng lặp đúng bằng số bit 1, tức 3.

### Bài 3 — Dãy bit nhiều từ

Một bitset có U = 130, mỗi từ có 64 bit. Xác định wordIndex và bitOffset cho các vị trí 0, 63, 64, 65 và 129. Có bao nhiêu từ, bao nhiêu bit dư ở từ cuối?

**Gợi ý:** Cần ba từ; các offset lần lượt 0, 63, 0, 1, 1. Từ cuối có hai bit hợp lệ, vậy có 62 bit dư.

### Bài 4 — Phủ định trong miền hữu hạn

Cho U = 6 và M = 0b001011. Hãy tính tập các vị trí **tắt**. Tại sao chỉ viết NOT(M) trong Python là chưa đủ?

**Gợi ý:** Những bit bật là 0, 1, 3; những bit tắt là 2, 4, 5. Cần AND với validMask = 0b111111 để bỏ các bit ngoài miền.

### Bài 5 — So sánh bitset và hash set

Hai hệ thống có miền ID từ 0 đến 10 triệu. Hệ thống A có phần lớn ID đang bật; hệ thống B chỉ có khoảng 100 ID đang bật. Với cùng nhu cầu set/test/duyệt ID bật, hãy đề xuất cấu trúc cho từng hệ thống và nêu điều kiện cần đo.

**Gợi ý:** A phù hợp bitset dày; B có thể phù hợp hash set/bitset thưa. Cần xét giới hạn bộ nhớ, tần suất truy vấn, cách ánh xạ ID và chi phí duyệt.

### Bài 6 — Bảo toàn bất biến

Viết phép **toggle(i)** cho FixedBitSet và một phép **clear_all()**. Thêm kiểm tra chỉ số và bảo đảm không có bit nào ngoài U được tạo ra.

**Gợi ý:** Toggle dùng XOR với một mask một bit; clear_all có thể đặt _bits thành 0.

### Bài 7 — Duyệt đỉnh trong đồ thị

Thay visited set của BFS bằng bitset với đỉnh số nguyên liên tiếp. Hãy thử đồ thị có đỉnh không đến được và một chu trình, rồi xác nhận không đỉnh nào được đưa vào queue hai lần.

**Gợi ý:** Đặt visited ngay khi **đưa đỉnh vào queue**, không chờ đến lúc lấy ra, để ngăn thêm lặp trong các cạnh hội tụ.

## 15. Checklist trước khi dùng thao tác bit

1. **Miền chỉ số:** U là bao nhiêu, có phải 0-based, mọi i có được kiểm tra không?
2. **Kiểu và độ rộng:** dùng uint64_t, mảng từ hay integer nhiều độ dài? Có nguy cơ dịch vượt độ rộng không?
3. **Ý nghĩa mặt nạ:** đang truyền chỉ số i hay giá trị \(1\ll i\)?
4. **Bất biến:** set/clear/test chỉ tác động bit i; các bit ngoài miền luôn bằng 0?
5. **Duyệt:** cần mọi vị trí, hay chỉ các bit 1? Chi phí dựa vào U, W hay k?
6. **Độ phức tạp:** đang giả định phép toán từ máy O(1) hay dùng số nguyên nhiều từ?
7. **Dữ liệu thưa/dày:** cấp U bit có hợp lý so với hash set lưu k chỉ số?
8. **Phép NOT:** có che phần bù về đúng U bit khi dùng Python hoặc từ cuối?
9. **Lưu trữ/truyền tải:** đã thống nhất thứ tự byte, chỉ số bit và kích thước logic?
10. **Cập nhật đồng thời:** có cơ chế đồng bộ nếu nhiều luồng cùng đổi một từ dữ liệu?

## 16. Tự đánh giá và tổng kết

Hãy tự trả lời: Vì sao OR dùng để set và AND với NOT dùng để clear? Tại sao lặp theo lowbit chỉ cần k lượt xử lý bit nhưng duyệt bitset nhiều từ vẫn có thể tốn O(W + k)? Vì sao một integer mask trong Python không đương nhiên có chi phí thao tác O(1) khi U rất lớn? Khi nào hash set phù hợp hơn một bitset dày?

**Kết luận:** Đặt, xóa và kiểm tra bit là các phép cập nhật **cục bộ một vị trí**; duyệt bit đang bật có thể thực hiện bằng cách quét miền hoặc liên tiếp loại bỏ **bit 1 thấp nhất**. Khi giữ đúng bất biến về **chỉ số, độ rộng và bit dư**, bitset có thể biểu diễn các tập trạng thái gọn và hỗ trợ nhiều phép toán tập hợp hiệu quả. Lựa chọn giữa mask một từ, bitset nhiều từ và hash set cần dựa trên **U, k, loại thao tác, mô hình thời gian và giới hạn bộ nhớ** của bài toán.
