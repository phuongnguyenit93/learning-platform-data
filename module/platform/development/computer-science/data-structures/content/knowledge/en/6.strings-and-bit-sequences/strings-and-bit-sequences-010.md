# Hợp, giao, hiệu và đếm phần tử bằng phép toán bit

Giả sử một hệ thống phải liên tục hỏi: “Hai nhóm người dùng có bao nhiêu thành viên chung?”, “Những quyền nào đã được cấp cho vai trò A nhưng chưa có ở vai trò B?”, hoặc “Đỉnh `u` và `v` trong đồ thị có bao nhiêu hàng xóm chung?”. Nếu các phần tử thuộc một miền hữu hạn và có thể đánh số, ta có thể biểu diễn mỗi tập hợp bằng **một dãy bit** rồi thực hiện những phép toán tập hợp bằng các phép toán bit rất ngắn gọn.

Bài học thuộc chương **Chuỗi và dãy bit** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần nghiên cứu mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; cách duy trì bất biến, thực hiện thao tác và phân tích độ phức tạp thời gian, bộ nhớ để chọn biểu diễn phù hợp. Ở đây, mục tiêu là hiểu cả **ý nghĩa toán học** lẫn **chi phí thực thi** của các phép hợp, giao, hiệu và đếm phần tử trên biểu diễn bit.

Sau bài này, bạn có thể:

- Biểu diễn một tập con của miền hữu hạn bằng **bitset/bitmask** với ánh xạ phần tử–vị trí bit nhất quán.
- Tính **hợp** bằng OR, **giao** bằng AND, **hiệu** bằng AND kết hợp NOT và **hiệu đối xứng** bằng XOR.
- Đếm số phần tử bằng **population count** (`popcount`); kiểm tra thành viên, quan hệ tập con và hai tập rời nhau.
- Xử lý đúng phép bù trong **miền hữu hạn**, đặc biệt khi dùng số nguyên không giới hạn độ rộng như Python `int`.
- Viết và hiểu ví dụ Python, C++ `std::bitset`; phân tích số từ máy cần dùng khi tập lớn hơn một từ.
- So sánh bitset với tập hợp băm/danh sách phần tử theo kích thước miền, mật độ và tần suất thao tác.

## 1. Từ tập hợp toán học đến dãy bit

### 1.1. Miền phần tử và phép ánh xạ

Giả sử **miền chung** (*universe*) là:

\[
U=\{0,1,2,3,4,5,6,7\}.
\]

Một tập hợp `A ⊆ U` được biểu diễn bởi dãy 8 bit \(b_7b_6\ldots b_1b_0\). Ta thống nhất:

\[
b_i=\begin{cases}
1 & \text{khi }i\in A,\\
0 & \text{khi }i\notin A.
\end{cases}
\]

**Bit ở vị trí `i` quyết định phần tử `i` có thuộc tập hay không.** Trong cách viết nhị phân thông thường, bit `0` (bit thấp nhất, `LSB`) nằm bên **phải** và bit `7` nằm bên trái. Vì thế chuỗi nhị phân hiển thị từ trái sang phải không cùng chiều với thứ tự chỉ số tăng.

Nếu phần tử thực tế là tên hoặc mã, cần ánh xạ cố định `id(element) -> i`. Ví dụ: `"đọc" -> 0`, `"ghi" -> 1`, `"xóa" -> 2`. Hai bitset chỉ có thể thao tác cùng nhau khi **cùng miền và cùng quy tắc gán chỉ số**. Không thể OR trực tiếp hai dãy bit mà một bên gán bit `2` cho “xóa”, bên kia gán bit `2` cho “quản trị”.

### 1.2. Đặt một bit là thêm phần tử vào tập

Với một mặt nạ số nguyên `mask`, bit thứ `i` có giá trị `2^i`. Ta có:

\[
\operatorname{mask}(A)=\sum_{i\in A}2^i.
\]

Ví dụ `A = \{0,2,3,6\}`:

```text
Thứ tự bit:   7 6 5 4 3 2 1 0
A có phần tử: 0 1 0 0 1 1 0 1

A = 0b01001101 = 64 + 8 + 4 + 1 = 77 = 0x4D
```

Với `B = \{1,2,6,7\}`:

```text
Thứ tự bit:   7 6 5 4 3 2 1 0
B có phần tử: 1 1 0 0 0 1 1 0

B = 0b11000110 = 128 + 64 + 4 + 2 = 198 = 0xC6
```

Với biểu diễn này, một tập hợp hữu hạn trở thành một **vector các giá trị 0/1**. Cập nhật hoặc truy vấn tập hợp tương ứng với thao tác trên những vị trí bit cụ thể.

## 2. Bốn phép toán bit cơ bản

Đối với hai bit `a` và `b`, các phép toán cho kết quả theo bảng chân trị sau:

| `a` | `b` | `a AND b` | `a OR b` | `a XOR b` |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 0 | 0 | 0 | 0 |
| 0 | 1 | 0 | 1 | 1 |
| 1 | 0 | 0 | 1 | 1 |
| 1 | 1 | 1 | 1 | 0 |

- **AND** (`&`): bit kết quả là 1 khi **cả hai** bit đầu vào đều bằng 1.
- **OR** (`|`): bit kết quả là 1 khi **ít nhất một** bit đầu vào bằng 1.
- **XOR** (`^`): bit kết quả là 1 khi **chính xác một** bit đầu vào bằng 1.
- **NOT** (`~`): đảo từng bit 0 thành 1 và 1 thành 0; phải xác định **độ rộng miền bit hợp lệ** trước khi diễn giải thành phép bù tập hợp.

Các phép trên áp dụng **đồng thời, độc lập theo từng vị trí** đối với hai chuỗi bit cùng độ dài. Vì thế chúng mô tả rất tự nhiên các phép toán tập hợp.

### 2.1. Hợp: bitwise OR

Hợp của hai tập chứa mọi phần tử thuộc ít nhất một tập:

\[
A\cup B=\{x\in U\mid x\in A\;\lor\;x\in B\}.
\]

Biểu diễn bitset: `mask(A ∪ B) = a | b`. Tại vị trí `i`, bit OR là 1 đúng khi phần tử `i` thuộc `A` hoặc `B`.

### 2.2. Giao: bitwise AND

Giao chứa các phần tử nằm trong cả hai tập:

\[
A\cap B=\{x\in U\mid x\in A\;\land\;x\in B\}.
\]

Biểu diễn bitset: `mask(A ∩ B) = a & b`. Bit AND là 1 đúng khi cả hai tập đều chứa phần tử tương ứng.

### 2.3. Hiệu: AND với NOT

Hiệu `A ∖ B` chứa những phần tử thuộc `A` nhưng **không** thuộc `B`:

\[
A\setminus B=\{x\in U\mid x\in A\;\land\;x\notin B\}.
\]

Biểu diễn: `mask(A ∖ B) = a & ~b`. Phải đọc biểu thức từ trái sang phải về ý nghĩa: giữ các bit 1 của `a` tại những nơi `b` có bit 0.

**Hiệu không giao hoán:** `A ∖ B` thường khác `B ∖ A`. Tính hiệu bằng `a ^ b` là sai, bởi XOR còn giữ cả những phần tử chỉ thuộc `B`.

### 2.4. Hiệu đối xứng: XOR

Hiệu đối xứng gồm các phần tử thuộc đúng một trong hai tập:

\[
A\triangle B=(A\setminus B)\cup(B\setminus A).
\]

Biểu diễn: `mask(A △ B) = a ^ b`. Khi một phần tử xuất hiện trong cả hai tập, XOR trả 0 và loại nó ra.

**Phép bù** `U ∖ A` dùng `~a` với **giới hạn đúng `|U|` bit**. Đây là phép toán khác với hiệu có vế trái cụ thể `A ∖ B`; phần giới hạn độ rộng sẽ được làm rõ ở mục 4.

## 3. Ví dụ tính tay: hợp, giao, hiệu và hiệu đối xứng

Đặt:

```text
U = {0, 1, 2, 3, 4, 5, 6, 7}
A = {0, 2, 3, 6}
B = {1, 2, 6, 7}

Vị trí bit:  7 6 5 4 3 2 1 0
A:          0 1 0 0 1 1 0 1  = 0b01001101 = 0x4D
B:          1 1 0 0 0 1 1 0  = 0b11000110 = 0xC6
-----------------------------------------------------
A OR B:     1 1 0 0 1 1 1 1  = 0b11001111 = 0xCF
A AND B:    0 1 0 0 0 1 0 0  = 0b01000100 = 0x44
A AND ~B:   0 0 0 0 1 0 0 1  = 0b00001001 = 0x09
B AND ~A:   1 0 0 0 0 0 1 0  = 0b10000010 = 0x82
A XOR B:    1 0 0 0 1 0 1 1  = 0b10001011 = 0x8B
```

Kết quả theo tập phần tử:

| Phép tập hợp | Biểu thức bit | Phần tử kết quả | Số phần tử |
| --- | --- | --- | ---: |
| `A ∪ B` | `a OR b` | `{0,1,2,3,6,7}` | 6 |
| `A ∩ B` | `a AND b` | `{2,6}` | 2 |
| `A ∖ B` | `a AND (NOT b)` | `{0,3}` | 2 |
| `B ∖ A` | `b AND (NOT a)` | `{1,7}` | 2 |
| `A △ B` | `a XOR b` | `{0,1,3,7}` | 4 |

Nếu một chương trình trả `A ∖ B = {1,7}`, nó đã đảo nhầm thứ tự toán hạng. Nếu kết quả hợp chứa phần tử `4` hoặc `5`, có lỗi ánh xạ bit, thao tác hoặc đọc chiều bit.

Một cách tự kiểm tra nhanh:

\[
|A\cup B|=|A|+|B|-|A\cap B|=4+4-2=6.
\]

Đây là nguyên lý bao hàm–loại trừ cho hai tập; ta sẽ dùng lại khi đếm số bit 1.

## 4. Phép NOT và miền hữu hạn: tránh bit “thừa”

Bitset không chỉ là một số nguyên: đó là một **số nguyên kèm ngữ nghĩa miền**. Nếu `U=\{0,\ldots,m-1\}`, chỉ **`m` bit thấp nhất** tương ứng với các phần tử hợp lệ.

Đặt mặt nạ phủ miền:

\[
\mathrm{FULL}=(1\ll m)-1.
\]

Ở đây `1 << m` nghĩa là dịch bit 1 sang trái `m` vị trí, tạo giá trị `2^m`. Khi đó:

- Phần bù trong miền: `complement = (~a) & FULL`.
- Hiệu: `difference = a & (~b)`. Khi `a` chỉ có bit hợp lệ, kết quả vẫn không thể có bit ngoài miền; có thể viết `a & ((~b) & FULL)` để làm rõ ý nghĩa.
- Bất biến biểu diễn: `mask & ~FULL == 0`, tức không có bit 1 ngoài miền. Với `mask` không âm, có thể kiểm tra đơn giản `mask < 1 << m`.

### 4.1. Vì sao Python `~x` có thể là số âm?

Python `int` có độ dài tùy ý và phép bitwise NOT được định nghĩa theo biểu diễn bù hai với vô hạn bit dấu về mặt ngữ nghĩa số học:

```python
width = 8
full = (1 << width) - 1      # 0b11111111 = 255
a = 0b01001101              # 77

assert ~a == -78             # Không phải số nguyên dương 8 bit!
assert ((~a) & full) == 0b10110010
```

Tập bù của `A=\{0,2,3,6\}` trong `U=\{0,...,7\}` là `\{1,4,5,7\}`, tương ứng `0b10110010`. Nếu viết `~a` mà không giới hạn miền rồi diễn giải trực tiếp như tập hữu hạn, kết quả sẽ sai ý nghĩa.

Đối với phép hiệu `a & ~b`, các bit 1 của `a` tự giới hạn miền khi `a` hợp lệ và không âm. Nhưng **phép bù riêng lẻ** hoặc biểu thức dẫn đến dùng `~b` như một tập thường phải cắt bằng `FULL`.

### 4.2. Khi miền không chia hết độ rộng từ

Nếu lưu bitset dài `m=10` bit bằng các từ 8 bit, cần hai từ:

```text
Word 0: bit  0..7  -> 8 bit đều hợp lệ
Word 1: bit  8..9  -> chỉ 2 bit thấp hợp lệ
                       6 bit còn lại là padding
```

Với từ cuối, phải che bit đệm khi lấy bù, nạp dữ liệu hoặc cần bảo đảm bất biến:

```text
last_word_mask = (1 << (m % word_bits)) - 1
Khi m % word_bits == 0: từ cuối được dùng hết, không áp mặt nạ 0.
```

Ở C/C++, biểu thức dịch bằng đúng hoặc hơn độ rộng kiểu nguyên thủy, ví dụ `1ULL << 64` với `unsigned long long` 64 bit, là **không hợp lệ** theo quy tắc phép dịch của ngôn ngữ. Phải xử lý riêng trường hợp đủ độ rộng hoặc dùng mặt nạ toàn bit 1 thích hợp.

## 5. Đếm phần tử: `popcount`

Một bitset có đúng một bit 1 cho mỗi phần tử hiện diện. Do đó **số phần tử trong tập** là số bit 1:

\[
|A|=\operatorname{popcount}(a).
\]

Tên gọi thường gặp là `popcount`, `population count` hoặc `Hamming weight`. Phần cứng và thư viện hiện đại thường có hỗ trợ tính số bit 1 hiệu quả; tên API cụ thể khác nhau theo ngôn ngữ.

Với ví dụ trước:

```text
A       = 01001101    popcount(A)       = 4
B       = 11000110    popcount(B)       = 4
A AND B = 01000100    popcount(A AND B) = 2
A OR B  = 11001111    popcount(A OR B)  = 6
A XOR B = 10001011    popcount(A XOR B) = 4
```

Suy ra các công thức hữu ích:

\[
\begin{aligned}
|A\cap B| &= \operatorname{popcount}(a\mathbin{\&}b),\\
|A\cup B| &= \operatorname{popcount}(a\mathbin{|}b),\\
|A\setminus B| &= \operatorname{popcount}(a\mathbin{\&}\mathord{\sim}b),\\
|A\triangle B| &= \operatorname{popcount}(a\mathbin{\hat{}}b).
\end{aligned}
\]

Hai phép kiểm tra tính nhất quán thường dùng:

\[
|A\cup B|=|A|+|B|-|A\cap B|,
\]

\[
|A\triangle B|=|A|+|B|-2|A\cap B|.
\]

Đây là các đẳng thức trên **tập hợp**, đúng độc lập với cách lưu trữ. Khi code bitset sai ở một trong các biểu thức, các đẳng thức có thể giúp phát hiện vấn đề.

### 5.1. Đếm bit 1 trong Python và C++

Python từ phiên bản 3.10 có `int.bit_count()`:

```python
a = 0b01001101
b = 0b11000110

assert a.bit_count() == 4
assert (a & b).bit_count() == 2
assert (a | b).bit_count() == 6
assert (a & ~b).bit_count() == 2
assert (a ^ b).bit_count() == 4
```

C++20 cung cấp `std::popcount` trong `<bit>` dành cho các kiểu nguyên không dấu được hỗ trợ; `std::bitset<N>` có phương thức `count()`. Việc tính `popcount` trên một từ máy thường được coi là `O(1)` **nếu mô hình tính toán có phép toán nguyên thủy tương ứng**; nếu không, phải tính chi phí triển khai đếm bit.

Không nên suy “`bit_count` luôn `O(1)`” cho số nguyên Python có hàng triệu bit: số lượng từ máy phải đọc cũng tăng theo độ dài biểu diễn.

## 6. Code Python: bộ thao tác tập hợp bằng bitmask

Ví dụ dưới đây đóng gói các phép cơ bản để tránh nhầm ánh xạ và chiều hiệu. Các phần tử là chỉ số nguyên trong miền `0..width-1`:

```python
def encode(elements: set[int], width: int) -> int:
    """Biến tập chỉ số thành mặt nạ bit width bit."""
    if width < 0:
        raise ValueError("width phải không âm")

    mask = 0
    for i in elements:
        if not 0 <= i < width:
            raise ValueError(f"phần tử {i} ngoài miền 0..{width-1}")
        mask |= 1 << i
    return mask


def decode(mask: int, width: int) -> set[int]:
    """Đọc các bit 1 thành tập chỉ số trong miền."""
    if width < 0 or not 0 <= mask < (1 << width):
        raise ValueError("mặt nạ hoặc chiều rộng không hợp lệ")
    return {i for i in range(width) if mask & (1 << i)}


width = 8
full = (1 << width) - 1
a = encode({0, 2, 3, 6}, width)  # 0x4D
b = encode({1, 2, 6, 7}, width)  # 0xC6

union = a | b                    # Hợp
intersection = a & b             # Giao
difference_ab = a & ~b           # Hiệu A trừ B
difference_ba = b & ~a           # Hiệu B trừ A
symmetric_difference = a ^ b     # Hiệu đối xứng
complement_a = (~a) & full        # Phần bù của A trong U

assert decode(union, width) == {0, 1, 2, 3, 6, 7}
assert decode(intersection, width) == {2, 6}
assert decode(difference_ab, width) == {0, 3}
assert decode(difference_ba, width) == {1, 7}
assert decode(symmetric_difference, width) == {0, 1, 3, 7}
assert decode(complement_a, width) == {1, 4, 5, 7}

assert union.bit_count() == 6
assert intersection.bit_count() == 2
assert union.bit_count() == (
    a.bit_count() + b.bit_count() - intersection.bit_count()
)
```

Ở đây `set[int]` của Python chỉ phục vụ chuyển đổi và minh họa; các kết quả `union`, `intersection` và `difference_ab` thực chất là **số nguyên dùng làm bitset**. Trên tập nguyên trong một miền cố định, các phép toán bit có thể xử lý nhiều phần tử cùng lúc theo từ máy.

### 6.1. Kiểm tra, thêm, xóa và đảo trạng thái một phần tử

Giả sử `i` là vị trí hợp lệ (`0 <= i < width`):

| Nhu cầu | Công thức | Ý nghĩa |
| --- | --- | --- |
| Kiểm tra `i ∈ A` | `bool(a & (1 << i))` | Kiểm tra bit `i` |
| Thêm `i` vào `A` | `a \|= 1 << i` | Đặt bit `i` thành 1 |
| Loại `i` khỏi `A` | `a &= ~(1 << i)` | Đặt bit `i` thành 0 |
| Đảo trạng thái `i` | `a ^= 1 << i` | Đảo bit `i` từ 0↔1 |
| Kiểm tra rỗng | `a == 0` | Không có bit 1 |
| Kiểm tra `A ⊆ B` | `(a & ~b) == 0` | Không có phần tử thuộc `A` mà vắng ở `B` |
| Kiểm tra rời nhau | `(a & b) == 0` | Không có phần tử chung |

Ví dụ cập nhật tập quyền:

```python
READ, WRITE, DELETE, ADMIN = 0, 1, 2, 3
permissions = 0

permissions |= 1 << READ
permissions |= 1 << WRITE
assert permissions == 0b0011
assert permissions & (1 << READ)  # Có quyền đọc
assert not (permissions & (1 << DELETE))

permissions &= ~(1 << WRITE)      # Thu hồi quyền ghi
assert permissions == 0b0001

permissions ^= 1 << DELETE        # Bật quyền xóa
assert permissions == 0b0101
```

**Lưu ý:** thao tác XOR là “đảo trạng thái”, không tương đương “thêm” nếu bit đang là 1; gọi XOR hai lần sẽ trả về trạng thái ban đầu. Để bảo đảm phép thêm có tính lặp lại mà không đổi kết quả, dùng OR.

### 6.2. Tính chất đại số giúp tự kiểm tra

Với các bitset cùng miền hợp lệ:

```text
A | B == B | A                     (hợp giao hoán)
A & B == B & A                     (giao giao hoán)
A | A == A                         (hợp lũy đẳng)
A & A == A                         (giao lũy đẳng)
A & (B | C) == (A & B) | (A & C)   (phân phối)
(A & ~B) & B == 0                  (hiệu không giao với B)
(A ^ B) == ((A | B) & ~(A & B))    (hiệu đối xứng)
```

Trong các biểu thức này, `A`, `B`, `C` biểu diễn **giá trị bitmask**, không phải biến Python kiểu `set`. Các đẳng thức giúp viết kiểm thử thuộc tính (*property-based testing*) khi thiết kế một cấu trúc bitset.

## 7. C++: `std::bitset` và số nguyên không dấu

Khi kích thước miền `N` đã biết tại thời điểm biên dịch, `std::bitset<N>` trong C++ cung cấp cách biểu diễn dãy bit có độ rộng cố định, cùng các toán tử bit và `count()`.

```cpp
#include <bitset>
#include <cassert>
#include <cstddef>

int main() {
    std::bitset<8> a(0b01001101);
    std::bitset<8> b(0b11000110);

    auto uni   = a | b;
    auto inter = a & b;
    auto diff  = a & ~b;
    auto sym   = a ^ b;
    auto comp  = ~a;  // Tự động giới hạn trong 8 bit của bitset.

    assert(uni.to_string()   == "11001111");
    assert(inter.to_string() == "01000100");
    assert(diff.to_string()  == "00001001");
    assert(sym.to_string()   == "10001011");
    assert(comp.to_string()  == "10110010");

    assert(uni.count() == 6);
    assert(inter.count() == 2);

    a.set(5);               // Thêm phần tử 5.
    assert(a.test(5));
    a.reset(5);             // Xóa phần tử 5.
    assert(!a.test(5));
    a.flip(5);              // Đảo bit 5.
    assert(a.test(5));
}
```

Lợi ích của `std::bitset<8>` là `~a` **chỉ đảo 8 bit** đúng theo miền, nên không cần mặt nạ thủ công như với Python `int`. Tuy nhiên kích thước `N` phải là hằng số tại lúc biên dịch; khi miền thay đổi ở thời gian chạy, cần biểu diễn động, chẳng hạn mảng các từ `uint64_t` hoặc một thư viện dynamic bitset.

Khi dùng số nguyên không dấu có độ rộng cố định trong C++, cần tránh:

- Dịch trái hoặc phải một lượng âm, hoặc lượng **lớn hơn hay bằng độ rộng kiểu**.
- Suy rằng phép bù `~x` luôn chỉ có `N` bit nếu `N` nhỏ hơn độ rộng kiểu; phải giới hạn bằng mặt nạ miền khi cần.
- Dịch bit trên kiểu có dấu khi kết quả vượt phạm vi theo cách gây hành vi không xác định hoặc khác mong muốn; dùng kiểu không dấu cho bitmask số nguyên.
- Đọc ra ý nghĩa bit theo thứ tự byte trong bộ nhớ: `bitset.to_string()` hiển thị **bit cao ở bên trái**, còn vị trí phần tử `0` là bit thấp nhất.

## 8. Bitset dài nhiều từ máy và độ phức tạp

Với miền có `m` phần tử, một từ máy có `w` bit chỉ giữ được tối đa `w` cờ thành viên. Nếu `m > w`, ta cần:

\[
W=\left\lceil \frac{m}{w}\right\rceil
\]

từ máy. Phần tử có chỉ số `i` nằm ở:

```text
word_index = i // w
bit_offset = i % w
bit        = 1 << bit_offset
```

Khi hai bitset dùng cùng miền, ta thực hiện phép toán trên từng từ:

```text
for j in 0 .. W-1:
    union[j]        = a[j] | b[j]
    intersection[j] = a[j] & b[j]
    difference[j]   = a[j] & ~b[j]
    xor[j]          = a[j] ^ b[j]
```

Với phép **bù**, phải che bit đệm của từ cuối nếu `m` không chia hết `w`. Phải duy trì bất biến các bit đệm bằng 0, kể cả sau đọc dữ liệu thô từ bộ nhớ hoặc tệp.

### 8.1. Thời gian và bộ nhớ theo `m`, `w`

Giả sử RAM/word-RAM cho phép `AND`, `OR`, `XOR`, `NOT` và truy cập một từ trong `O(1)`. Đối với hai bitset dài `m` bit:

| Thao tác | Số phép trên từ | Thời gian | Bộ nhớ phụ |
| --- | ---: | --- | --- |
| Kiểm tra/thêm/xóa một phần tử | `O(1)` | `O(1)` | `O(1)` |
| Hợp/giao/hiệu/hiệu đối xứng của cả tập | `Θ(W)` | `Θ(⌈m/w⌉)` | `O(W)` nếu tạo kết quả mới; `O(1)` nếu cập nhật tại chỗ |
| Kiểm tra hai tập rời nhau | Tối đa `W` từ | `O(W)` xấu nhất; có thể dừng sớm | `O(1)` |
| Kiểm tra tập con | Tối đa `W` từ | `O(W)` xấu nhất; có thể dừng sớm | `O(1)` |
| Đếm tất cả phần tử | `W` từ cần quét | `O(W)` khi `popcount` một từ là `O(1)` | `O(1)` ngoài bộ đếm |
| Lưu một bitset | `W` từ | — | `Θ(W)` từ, tương ứng `Θ(Ww)` bit ở mức bộ nhớ từ; số bit có ý nghĩa là `m` |

Nếu `m <= w`, các phép hợp/giao/hiệu có thể chỉ cần một lệnh từ máy, thường được xem là `O(1)`. Khi `m` rất lớn, không được nói “giao của hai tập luôn `O(1)`” vì phải đi qua `W` từ.

Đếm tổng số bit 1 có thể thực hiện:

```text
count = 0
for each word in bitset:
    count += popcount(word)
```

Giả định `popcount(word)` là phép nguyên thủy hằng số là một lựa chọn mô hình; trên môi trường không có hỗ trợ như vậy, chi phí mỗi từ còn phụ thuộc thuật toán đếm bit. Với `m` rất lớn, bộ đếm `count` cũng cần đủ bit để biểu diễn số đến `m`.

### 8.2. So sánh với tập hợp băm và danh sách phần tử

**Bitset** dùng bộ nhớ phụ thuộc kích thước **toàn miền `m`**, kể cả khi chỉ vài phần tử xuất hiện. Tập hợp băm hoặc danh sách các phần tử có thể dùng bộ nhớ gần với số phần tử thực tế `k`.

| Đặc điểm | Bitset trên miền `m` | Hash set gồm `k` phần tử | Dãy chỉ số đã sắp gồm `k` phần tử |
| --- | --- | --- | --- |
| Bộ nhớ | `Θ(m)` bit cho vùng bit, cộng metadata | `O(k)` phần tử/ô và overhead của bảng | `O(k)` chỉ số; mỗi chỉ số cần đủ bit |
| Kiểm tra một phần tử | `O(1)` với địa chỉ từ máy | `O(1)` kỳ vọng nếu băm tốt | `O(log k)` bằng tìm nhị phân nếu truy cập ngẫu nhiên |
| Giao hai tập | `O(m/w)` bằng AND theo từ | Thường duyệt tập nhỏ và tra tập kia, phụ thuộc kích thước và chi phí băm | Có thể duyệt hai dãy đã sắp trong `O(k_A+k_B)` |
| Phù hợp | Miền hữu hạn quản lý được; thao tác tập hợp hàng loạt nhiều lần | Miền rất rộng, phần tử thưa | Cần phần tử theo thứ tự và dữ liệu tương đối tĩnh |

Đánh đổi thực tế còn liên quan cache và chi phí cấp phát. Bitset có thể tận dụng lưu trữ liên tiếp và phép toán vector hóa; hash set tốn thông tin bucket/con trỏ nhưng chỉ lưu phần tử thực sự có. Nếu miền có hàng tỷ chỉ số mà tập chỉ chứa vài chục phần tử, bitset toàn miền thường lãng phí.

**Mật độ** có thể định nghĩa là `density = k/m`. Khi mật độ cao hoặc cần nhiều phép hợp/giao giữa các tập trên cùng miền, bitset thường đáng cân nhắc. Khi mật độ cực thấp và miền rất lớn, biểu diễn danh sách hoặc set có thể hợp lý hơn. Không có một ngưỡng mật độ duy nhất đúng cho mọi hệ thống.

## 9. Ứng dụng: quyền truy cập và đồ thị

### 9.1. Quyền truy cập dùng một bit cho mỗi quyền

Giả sử miền quyền `U = \{READ, WRITE, DELETE, ADMIN\}` được gán lần lượt các bit `0,1,2,3`:

```text
Người dùng A: READ, WRITE           -> 0011
Vai trò B:   READ, DELETE, ADMIN   -> 1101

Hợp quyền     A | B  -> 1111  (đủ bốn quyền)
Quyền chung   A & B  -> 0001  (READ)
Chỉ A có      A & ~B -> 0010  (WRITE)
Số quyền A         -> popcount(0011) = 2
```

Đây là mô hình **bitflags**: mỗi quyền được gán một vị trí bất biến. Nó phù hợp với tập quyền nhỏ, có mã hóa ổn định giữa các thành phần. Khi quy tắc quyền có điều kiện, vai trò phân cấp, từ chối ưu tiên hoặc thuộc tính theo ngữ cảnh, một bitset đơn giản không tự giải quyết toàn bộ chính sách phân quyền.

### 9.2. Giao các tập hàng xóm trong đồ thị

Với đồ thị vô hướng đơn có `V` đỉnh đánh số `0..V-1`, lưu mỗi danh sách hàng xóm của đỉnh `v` bằng bitset `adj[v]` có `V` bit. Khi đó:

\[
\text{Số hàng xóm chung của }u,v
=\operatorname{popcount}(adj[u]\mathbin{\&}adj[v]).
\]

Ví dụ:

```text
V = {0,1,2,3,4,5}
N(1) = {0,2,4,5} -> bitset 110101
N(3) = {2,4,5}   -> bitset 110100
Giao              -> bitset 110100
Số hàng xóm chung = 3
```

Ở cách viết bit từ cao xuống thấp, `N(1)` có bit `5,4,2,0`; `N(3)` có bit `5,4,2`. Để lấy số hàng xóm chung của hai đỉnh, ta AND hai hàng bit rồi đếm số bit 1.

Nếu mỗi hàng có `V` bit và từ máy `w` bit, một truy vấn này tốn `O(⌈V/w⌉)` phép trên từ (giả định `popcount` từ máy `O(1)`). Lưu hàng bit cho **toàn bộ `V` đỉnh** cần `Θ(V²)` bit, trong khi biểu diễn danh sách kề thường cần `O(V+E)` đơn vị chỉ mục trên đồ thị thưa. Vì vậy truy vấn giao hàng xóm nhiều lần trên đồ thị dày có thể hưởng lợi từ bitset; đồ thị rất thưa có thể ưu tiên danh sách kề hoặc biểu diễn nén.

### 9.3. Những thao tác có thể mở rộng

Phép bit còn hỗ trợ nhiều quy tắc mà không phải duyệt từng phần tử bằng lời gọi riêng:

- **Kiểm tra rời nhau:** hai nhóm không có phần tử chung khi `a & b == 0`.
- **Kiểm tra phủ đủ yêu cầu:** tập quyền `have` chứa tất cả quyền `required` khi `(required & ~have) == 0`.
- **Đếm số khác biệt:** `popcount(a ^ b)` là **khoảng cách Hamming** giữa hai dãy bit cùng chiều rộng.
- **Tính hợp nhiều tập:** khởi tạo bitmask 0 rồi OR lần lượt từng tập; các bit 1 cuối là phần tử xuất hiện ít nhất một lần.
- **Tính giao nhiều tập:** khởi tạo bằng FULL (hoặc bằng tập đầu tiên) rồi AND từng tập; các bit 1 cuối là phần tử có mặt ở tất cả tập được xét.

Với các phép toán trên nhiều tập, chi phí thường tăng theo **số bitset được kết hợp × số từ trong mỗi bitset**, trừ khi có điều kiện dừng sớm hoặc cấu trúc dữ liệu khác.

## 10. Lỗi thường gặp và quy trình chọn biểu diễn

| Lỗi | Vì sao sai? | Cách sửa |
| --- | --- | --- |
| Đọc `0b0101` như phần tử ở vị trí 1 và 3 | Bit 0 nằm bên phải; 1 nằm ở vị trí 0 và 2 | Viết hàng chỉ số bên trên dãy bit và thống nhất LSB |
| Dùng XOR để tính `A ∖ B` | XOR còn giữ phần tử chỉ thuộc `B` | Dùng `a & ~b` |
| Dùng `~a` của Python làm phần bù miền hữu hạn | Python `~a` là số âm với vô hạn bit dấu về mặt ngữ nghĩa | Dùng `(~a) & ((1 << m) - 1)` |
| OR hai tập dùng hai ánh xạ ID khác nhau | Cùng vị trí bit có thể đại diện hai đối tượng khác nhau | Chuẩn hóa miền và ánh xạ phần tử → chỉ số trước khi thao tác |
| Quên xóa bit đệm ở từ cuối | `NOT` có thể tạo phần tử ảo ngoài miền; `popcount` đếm sai | Mask các bit hợp lệ ở từ cuối |
| Dùng `1 << i` khi `i` vượt độ rộng kiểu nguyên C++ | Dịch sai hoặc không hợp lệ | Kiểm tra miền, dùng kiểu không dấu và/hoặc mảng nhiều từ |
| Cho rằng bitset giao nhau luôn `O(1)` | Với `m > w` phải xử lý `ceil(m/w)` từ | Nêu `m`, `w` và mô hình lệnh |
| Dùng bitset trên miền quá lớn nhưng dữ liệu rất thưa | Bộ nhớ phụ thuộc cả miền, không chỉ số phần tử | Cân nhắc hash set, danh sách chỉ số hoặc bitmap nén |
| Nhầm `&` với `and`, `\|` với `or` trong Python | Toán tử logic xử lý giá trị truthy và có thể trả toán hạng; không phải bitwise | Dùng toán tử bit cho bitmask |
| Không phân biệt bù và hiệu | `~b` tạo mọi bit không thuộc `B`, không giới hạn trong `A` | Viết rõ `A ∖ B` là `a & ~b`, bù là `FULL & ~b` |

Khi quyết định dùng bitset, hãy trả lời theo thứ tự:

1. **Miền là gì?** Số phần tử tối đa `m` có quản lý được không? Có ánh xạ ID ổn định không?
2. **Cần thao tác gì?** Chỉ tra cứu từng phần tử hay thường xuyên hợp, giao, hiệu, đếm, kiểm tra tập con?
3. **Dữ liệu thưa hay dày?** Tổng bit `m` so với số phần tử thực `k` có tạo gánh nặng bộ nhớ lớn không?
4. **Mỗi bitset dài một từ hay nhiều từ?** Tính `W=ceil(m/w)`; không tự coi thao tác hàng loạt là `O(1)`.
5. **Có cập nhật, lưu tệp hoặc truyền mạng không?** Thống nhất thứ tự bit, độ rộng, byte order nếu tuần tự hóa ở mức byte, và xử lý bit đệm.
6. **Có cần đồng thời?** Thao tác bit trên một từ không mặc nhiên là cập nhật nguyên tử giữa các luồng; dùng cơ chế đồng bộ hoặc thao tác nguyên tử theo yêu cầu.

## 11. Bài tập vận dụng

**Bài 1 — Tính tay.** Với miền `U={0,...,7}`, `A={0,2,3,6}` và `B={1,2,6,7}`, hãy ghi dạng nhị phân 8 bit của `A`, `B`, `A∪B`, `A∩B`, `A∖B`, `B∖A` và `A△B`.

**Bài 2 — Đếm bằng bit.** Với hai mask ở bài 1, tính `popcount(a)`, `popcount(b)`, `popcount(a & b)` và `popcount(a | b)`. Dùng nguyên lý bao hàm–loại trừ để kiểm tra kết quả.

**Bài 3 — Phép bù.** Với `m=8` và `a=0b01001101`, tính `(~a) & 0xFF`. Giải thích tại sao `~a` riêng lẻ trong Python không cho ra số nguyên dương 8 bit mong muốn.

**Bài 4 — Kiểm tra tập con.** Cho `required = 0b0101` và `have = 0b1101`. Biểu thức nào cho biết `required ⊆ have`? Nếu `have` đổi thành `0b1001`, kết quả thay đổi ra sao?

**Bài 5 — Miền nhiều từ.** Một miền có `m=130` phần tử, từ máy rộng `w=64` bit. Cần bao nhiêu từ để lưu một bitset? Có bao nhiêu bit thực sự hợp lệ trong từ cuối? Phép giao và đếm phần tử cần xử lý tối đa bao nhiêu từ?

**Bài 6 — So sánh biểu diễn.** Bạn có các tập gồm khoảng 50 mã trong miền 10 triệu mã. Một hệ thống khác duy trì hàng nghìn tập con của miền 256 quyền và thường xuyên tính giao, hợp. Bài toán nào đáng cân nhắc bitset trực tiếp hơn? Giải thích theo mật độ và bộ nhớ.

**Bài 7 — Hàng xóm chung.** Đồ thị có sáu đỉnh; `N(1)={0,2,4,5}`, `N(3)={2,4,5}`. Hãy tính bitmask cho hai tập hàng xóm, giao và số hàng xóm chung.

**Bài 8 — Kiểm thử thuộc tính.** Viết ít nhất ba đẳng thức cho hai bitset hợp lệ cùng miền có thể dùng để kiểm tra tính đúng của các phép hợp, giao, hiệu, XOR và popcount.

<details>
<summary>Gợi ý đáp án</summary>

1. `A=01001101`, `B=11000110`, `A∪B=11001111`, `A∩B=01000100`, `A∖B=00001001`, `B∖A=10000010` và `A△B=10001011`.
2. `popcount(a)=4`, `popcount(b)=4`, `popcount(a&b)=2`, `popcount(a|b)=6`. Kiểm tra: `4+4-2=6`.
3. `(~a) & 0xFF = 0b10110010`, ứng với `{1,4,5,7}`. Python `~77=-78` vì cách định nghĩa NOT trên số nguyên có dấu, độ dài tùy ý; mặt nạ `0xFF` chỉ giữ tám bit thấp.
4. Kiểm tra `(required & ~have) == 0`. Với `have=1101` thì đúng: hai bit yêu cầu `0` và `2` đều có. Với `have=1001` thì sai vì thiếu bit `2`.
5. `W=ceil(130/64)=3` từ. Từ cuối dùng `130-2×64=2` bit hợp lệ. Giao và đếm đầy đủ quét ba từ, rồi che padding đúng khi cần.
6. Miền 10 triệu với mỗi tập chỉ 50 mã rất thưa: bitset trực tiếp khoảng 1,25 MB cho một tập trước metadata, nên cấu trúc thưa có thể hiệu quả hơn. Miền 256 quyền chỉ cần 256 bit (32 byte) cho một tập; phép hợp/giao thường xuyên rất thuận lợi cho bitset.
7. `N(1)=110101`, `N(3)=110100`; giao `110100` có ba bit 1, tức ba hàng xóm chung `{2,4,5}`.
8. Ví dụ: `a|b == b|a`; `a&b == b&a`; `(a&~b)&b == 0`; `popcount(a|b) == popcount(a)+popcount(b)-popcount(a&b)`; `a^b == (a|b)&~(a&b)`.

</details>

## 12. Ghi nhớ

**Một tập con của miền hữu hạn có thể được biểu diễn bằng một bit cho mỗi phần tử.** Khi đó: **hợp = OR**, **giao = AND**, **hiệu `A∖B` = AND với NOT của `B`**, **hiệu đối xứng = XOR**, và **số phần tử = popcount**. Các quy tắc là hệ quả trực tiếp của việc bit `i` bằng 1 khi và chỉ khi phần tử `i` hiện diện.

Trong thực tế, ba điều kiện quyết định tính đúng và hiệu quả là: **ánh xạ phần tử sang vị trí bit phải thống nhất; NOT phải giới hạn trong miền hợp lệ; và chi phí của bitset dài nhiều từ phụ thuộc `ceil(m/w)`**. Bitset đặc biệt hữu ích khi miền đủ nhỏ hoặc có mật độ cao và chương trình thường tính toán tập hợp hàng loạt; với miền rộng và phần tử thưa, hãy so sánh thêm bộ nhớ và thời gian với hash set, danh sách chỉ số hoặc biểu diễn nén.
