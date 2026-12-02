# Dãy bit và đóng gói nhiều giá trị Boolean trong một từ máy

## 1. Vì sao cần đóng gói các giá trị Boolean?

Giả sử một hệ thống theo dõi **một triệu trạng thái bật/tắt**: vị trí đã được thăm trong đồ thị, quyền được cấp cho người dùng, bài học đã hoàn thành hoặc cảm biến có đang hoạt động. Mỗi trạng thái chỉ cần **một bit thông tin**: `0` (sai/tắt) hoặc `1` (đúng/bật).

Nếu mỗi trạng thái được lưu trong một ô một byte, một triệu trạng thái cần khoảng **1.000.000 byte** cho dữ liệu. Nếu đóng gói tám trạng thái vào một byte, phần dữ liệu chỉ cần **125.000 byte**. Trên máy có từ 64 bit, ta có thể thao tác trên **64 giá trị Boolean cùng nằm trong một từ máy** bằng các phép toán bit.

Trong chương **Chuỗi và dãy bit** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**, mục đích của chủ đề này là hiểu một cách **biểu diễn dữ liệu** có thể thay đổi hiệu quả bộ nhớ và tốc độ thao tác. Kiến thức đó liên hệ với mảng, stack, queue, bảng băm, cây, heap và đặc biệt là các thuật toán đồ thị cần tập trạng thái `visited`. Lựa chọn cấu trúc phải đáp ứng bất biến và yêu cầu truy cập, đồng thời cân đối chi phí thời gian, bộ nhớ và độ phức tạp cài đặt.

**Sau bài học, bạn có thể:**

1. Diễn giải dãy bit (*bit sequence/bit vector*) và từ máy (*machine word*).
2. Dùng mặt nạ bit (*bitmask*) để đọc, đặt, xóa và đảo từng Boolean.
3. Ánh xạ chỉ số của một dãy bit dài sang **chỉ số từ máy** và **vị trí bit trong từ**.
4. Tính bộ nhớ, độ phức tạp và những điều kiện biên khi dãy không chia hết cho độ rộng từ.
5. Chọn bitset khi nào, và khi nào mảng Boolean, bảng băm hay biểu diễn thưa phù hợp hơn.

## 2. Mô hình dữ liệu: từ một Boolean đến dãy bit

### 2.1. Bit và từ máy

Một bit nhận giá trị `0` hoặc `1`. **Từ máy** là nhóm bit mà bộ xử lý có thể xử lý thuận tiện trong một số thao tác nguyên hoặc bitwise. Ta thường xét từ rộng `w = 32` hoặc `w = 64` bit; `w` phải được xác định theo loại dữ liệu và môi trường thực thi, không được tự cho rằng mọi máy đều có cùng độ rộng.

Ví dụ một từ **8 bit** để dễ quan sát:

```text
Vị trí bit:  7  6  5  4  3  2  1  0
Giá trị:     0  0  1  0  1  0  0  0
            └─────── 00101000 ────┘

Các bit đang bật: vị trí 3 và 5.
Giá trị nguyên không dấu: 2^3 + 2^5 = 8 + 32 = 40.
```

Trong bài này, quy ước **bit 0 là bit thấp nhất** (*least significant bit*, LSB) và có trọng số `2^0`; bit `k` có trọng số `2^k`. Nếu `x` là một từ không dấu, giá trị Boolean tại vị trí `k` được trích bằng:

\[
\operatorname{get}(x,k)=(x\gg k)\ \&\ 1
\]

Ký hiệu `>>` là dịch phải; `&` là phép AND theo bit. Trong mã Python, C, C++ và nhiều ngôn ngữ khác, các toán tử này cũng được viết là `>>` và `&`.

**Lưu ý về thứ tự:** cách viết số nhị phân đặt bit cao ở **bên trái**, còn chỉ số bit 0 lại ở **bên phải**. Đây là quy ước mô tả giá trị số; thứ tự byte trong bộ nhớ (*endianness*) là vấn đề riêng khi tuần tự hóa.

### 2.2. Dãy bit dài hơn một từ

Giả sử cần lưu `n` Boolean trong các từ không dấu, mỗi từ rộng `w` bit. Số từ cần thiết là:

\[
m=\left\lceil\frac{n}{w}\right\rceil
\]

Đối với Boolean ở **chỉ số logic** `i`, bắt đầu đếm từ 0:

\[
\operatorname{wordIndex}(i)=\left\lfloor\frac{i}{w}\right\rfloor,\qquad
\operatorname{bitIndex}(i)=i\bmod w
\]

Ví dụ `n = 130` và `w = 64`, ta cần `m = 3` từ:

| Chỉ số logic | Từ chứa bit | Vị trí trong từ |
| --- | --- | --- |
| `0` | `0` | `0` |
| `63` | `0` | `63` |
| `64` | `1` | `0` |
| `127` | `1` | `63` |
| `128` | `2` | `0` |
| `129` | `2` | `1` |

Hai từ đầu có đủ 64 bit hợp lệ. Từ cuối chỉ có **hai bit hợp lệ**; 62 bit còn lại là **bit đệm** (*padding bits*). Các bit đệm phải được loại khỏi phép đếm hoặc chuẩn hóa về `0` để tránh tạo ra “phần tử ma” ngoài độ dài logic.

Đặc tả dãy bit gồm ít nhất **độ dài logic `n`** và **quy ước ánh xạ chỉ số vào từ**. Chỉ biết có ba từ 64 bit là chưa đủ để phân biệt dãy dài 129, 130 hay 192 bit.

## 3. Bốn thao tác cơ bản với mặt nạ bit

Với một từ `x` và vị trí hợp lệ `k`, đặt:

\[
\operatorname{mask}=1\ll k
\]

`mask` chỉ có một bit `1` tại vị trí `k`. Các phép toán:

| Mục tiêu | Biểu thức | Giải thích |
| --- | --- | --- |
| Đọc bit `k` | `(x >> k) & 1` | Dịch bit cần đọc về vị trí thấp nhất |
| Kiểm tra bit `k` đang bật | `(x & mask) != 0` | Chỉ giữ giao với bit cần kiểm tra |
| Đặt bit `k` thành `1` | `x \|= mask` | OR giữ nguyên các bit khác, bật bit được chọn |
| Xóa bit `k` thành `0` | `x &= ~mask` | AND với mặt nạ đảo để bỏ bit được chọn |
| Đảo bit `k` | `x ^= mask` | XOR đổi `0 → 1` hoặc `1 → 0` |

Trong bảng, ký hiệu `|` là OR, `^` là XOR, `~` là NOT theo bit. Các phép đặt và xóa có tính **idempotent**: đặt một bit đã là `1` không đổi kết quả; xóa một bit đã là `0` cũng vậy. Phép đảo bit thì **không idempotent**: đảo hai lần trở về giá trị ban đầu.

### 3.1. Minh họa từng bước

```text
Ban đầu:             00101000   (40; bit 3 và 5 bật)
Đặt bit 1:           00101010   (42)
Xóa bit 5:           00001010   (10)
Đảo bit 3:          00000010   (2)
```

Ví dụ Python:

```python
x = 0b00101000
print((x >> 3) & 1)      # 1
print((x >> 2) & 1)      # 0

x |= 1 << 1             # Đặt bit 1
print(f"{x:08b}")       # 00101010

x &= ~(1 << 5)          # Xóa bit 5
print(f"{x:08b}")       # 00001010

x ^= 1 << 3             # Đảo bit 3
print(f"{x:08b}")       # 00000010
```

### 3.2. Gán bit theo một giá trị Boolean

Khi có `enabled` (đúng/sai), ta thường viết:

```python
def write_bit(word, index, enabled):
    if index < 0:
        raise IndexError("Vị trí bit không hợp lệ")
    mask = 1 << index
    if enabled:
        return word | mask
    return word & ~mask

flags = 0
flags = write_bit(flags, 2, True)
flags = write_bit(flags, 5, True)
flags = write_bit(flags, 2, False)
print(flags)               # 32: chỉ còn bit 5 bật
```

Mã trên hoạt động với **số nguyên không âm có độ rộng tùy ý của Python**, nên không áp đặt giới hạn 64 bit. Khi làm việc với từ cố định trong C/C++ hoặc các thư viện bitset, phải bảo đảm `0 <= index < w` trước khi dịch bit.

## 4. Ví dụ thực tế: đóng gói cờ quyền hạn

Một ứng dụng có các quyền `READ`, `WRITE`, `DELETE`, `EXPORT`. Thay vì tạo bốn trường Boolean riêng, có thể quy ước mỗi quyền ứng với một bit:

| Quyền | Vị trí bit | Mặt nạ |
| --- | --- | --- |
| READ | `0` | `0b0001` |
| WRITE | `1` | `0b0010` |
| DELETE | `2` | `0b0100` |
| EXPORT | `3` | `0b1000` |

```python
READ   = 1 << 0
WRITE  = 1 << 1
DELETE = 1 << 2
EXPORT = 1 << 3

permissions = READ | EXPORT
print(f"{permissions:04b}")       # 1001

can_read = (permissions & READ) != 0
can_write = (permissions & WRITE) != 0
print(can_read, can_write)        # True False

permissions |= WRITE             # Thêm quyền WRITE
permissions &= ~EXPORT           # Thu hồi quyền EXPORT
print(f"{permissions:04b}")       # 0011

required = READ | WRITE
has_all_required = (permissions & required) == required
print(has_all_required)           # True
```

**Kiểm tra có đủ tất cả các cờ** bằng `(permissions & required) == required`; còn **có ít nhất một cờ** bằng `(permissions & required) != 0`. Hai điều kiện khác nhau khi `required` có nhiều bit bật. Nếu `required = 0`, phép kiểm tra “đủ mọi cờ” đúng theo logic tập rỗng, còn “có ít nhất một cờ” là sai.

Đây là cách biểu diễn phù hợp khi **số quyền ít, chỉ số quyền cố định, các quyền độc lập**. Nếu quyền có điều kiện phức tạp, quan hệ kế thừa hoặc cần diễn giải theo ngữ cảnh, bitmask chỉ là một phần dữ liệu; việc đánh giá quyền vẫn cần logic nghiệp vụ tương ứng.

## 5. Giới hạn trong C: dùng kiểu không dấu và kiểm tra vị trí dịch

Trong C, `uint64_t` (khi có trên nền tảng) là kiểu số nguyên không dấu **đúng 64 bit**. Để tạo mặt nạ, dùng một giá trị 64 bit như `UINT64_C(1)` hoặc ép kiểu `(uint64_t)1`; tránh dịch số `1` kiểu `int` tới bit cao.

```c
#include <stdbool.h>
#include <stdint.h>

bool read_bit64(uint64_t word, unsigned bit) {
    if (bit >= 64) return false;  // Chương trình quy ước ngoài phạm vi là false
    return ((word >> bit) & UINT64_C(1)) != 0;
}

bool write_bit64(uint64_t *word, unsigned bit, bool enabled) {
    if (word == 0 || bit >= 64) return false;
    const uint64_t mask = UINT64_C(1) << bit;

    if (enabled) {
        *word |= mask;
    } else {
        *word &= ~mask;
    }
    return true;
}

int main(void) {
    uint64_t flags = 0;
    write_bit64(&flags, 3, true);
    write_bit64(&flags, 63, true);
    write_bit64(&flags, 3, false);
    return read_bit64(flags, 63) ? 0 : 1;
}
```

**Các điểm bắt buộc chú ý:**

- Dịch trái hoặc phải với số lượng bit **lớn hơn hoặc bằng độ rộng kiểu** là hành vi không xác định trong C/C++; vì thế `1ULL << 64` **không hợp lệ** nếu `unsigned long long` rộng 64 bit.
- Dùng **kiểu không dấu** tránh những rủi ro về cách dịch và biểu diễn số có dấu; không mặc định `int` có 64 bit.
- Với dãy dài hơn 64 bit, phải xác định **từ chứa bit** rồi dịch trong khoảng `0..63`; không thể truy cập bit 95 bằng dịch trực tiếp một từ 64 bit.
- Trong đoạn C, hàm đọc trả `false` nếu vị trí không hợp lệ là **quy ước API minh họa**; ở ứng dụng khác có thể cần báo lỗi riêng, để không nhầm “ngoài phạm vi” với “bit bằng 0”.

## 6. Cài đặt bitset nhiều từ

**Bitset** là tập trạng thái Boolean được ánh xạ vào các vị trí bit. Khi cần nhiều hơn một từ, ta lưu các từ trong một mảng có thể truy cập chỉ số:

```text
n = 130, w = 64

words[0]: bit logic   0 .. 63
words[1]: bit logic  64 .. 127
words[2]: bit logic 128 .. 129, sau đó là bit đệm
```

Đối với chỉ số `i`:

```python
word_index, bit_index = divmod(i, 64)
mask = 1 << bit_index
```

### 6.1. Ví dụ lớp BitSet bằng Python

Lớp dưới đây minh họa cách tổ chức **từng từ 64 bit logic**. Python sử dụng đối tượng `int` có độ rộng tùy ý, vì vậy đây là **mô hình thuật toán**, không phải phép đo tiết kiệm RAM thực tế tối đa như một mảng `uint64_t` liên tục.

```python
class BitSet:
    WORD_BITS = 64

    def __init__(self, length):
        if length < 0:
            raise ValueError("length không được âm")
        self.length = length
        word_count = (length + self.WORD_BITS - 1) // self.WORD_BITS
        self.words = [0] * word_count

    def _position(self, index):
        if not 0 <= index < self.length:
            raise IndexError("Chỉ số bit không hợp lệ")
        return divmod(index, self.WORD_BITS)

    def get(self, index):
        word_index, bit_index = self._position(index)
        return bool(self.words[word_index] & (1 << bit_index))

    def set(self, index, enabled=True):
        word_index, bit_index = self._position(index)
        mask = 1 << bit_index
        if enabled:
            self.words[word_index] |= mask
        else:
            self.words[word_index] &= ~mask

    def toggle(self, index):
        word_index, bit_index = self._position(index)
        self.words[word_index] ^= 1 << bit_index

    def count(self):
        return sum(word.bit_count() for word in self.words)

    def indices(self):
        for word_index, original_word in enumerate(self.words):
            word = original_word
            while word:
                low_bit = word & -word
                bit_index = low_bit.bit_length() - 1
                yield word_index * self.WORD_BITS + bit_index
                word ^= low_bit

visited = BitSet(130)
visited.set(0)
visited.set(64)
visited.set(129)
print(visited.get(64))       # True
print(visited.get(65))       # False
print(visited.count())       # 3
print(list(visited.indices()))  # [0, 64, 129]

visited.toggle(64)
print(list(visited.indices()))  # [0, 129]
```

Ở đây mọi bit đệm đều bắt đầu bằng `0` và thao tác `set`/`toggle` chỉ chấp nhận `index < length`, nên chúng không bị bật. Với các thao tác trên **cả từ** như NOT, cần xử lý bit đệm riêng để giữ bất biến.

### 6.2. Xử lý bit đệm sau phép NOT

Nếu phép NOT đảo toàn bộ 64 bit mỗi từ, từ cuối có thể xuất hiện các bit `1` nằm ngoài độ dài logic. Ví dụ `n = 130` thì từ cuối chỉ có hai bit hợp lệ.

```python
WORD_BITS = 64
WORD_MASK = (1 << WORD_BITS) - 1

def invert_words(words, length):
    expected = (length + WORD_BITS - 1) // WORD_BITS
    if length < 0 or len(words) != expected:
        raise ValueError("Độ dài bitset không khớp")

    result = [(~word) & WORD_MASK for word in words]

    # Cắt bỏ các bit đệm của từ cuối nếu dãy không đủ 64 bit.
    tail_bits = length % WORD_BITS
    if result and tail_bits:
        result[-1] &= (1 << tail_bits) - 1
    return result

print(invert_words([0, 0, 0], 130))
# [18446744073709551615, 18446744073709551615, 3]
```

Để tạo mặt nạ `r` bit thấp hợp lệ trong một từ, dùng `(1 << r) - 1` với `0 <= r <= w` khi ngôn ngữ hỗ trợ số nguyên đủ rộng. **Trong C/C++ trên từ `w` bit, tránh biểu thức dịch `1 << w`**; khi `r = w`, hãy dùng hằng mặt nạ toàn bit `1` (như `UINT64_MAX`) thay vì dịch quá độ rộng.

## 7. Phép toán tập hợp trên dãy bit

Nếu mỗi chỉ số `i` biểu diễn một phần tử của **miền cố định** `U = {0, 1, ..., n - 1}`, thì một bitset tương đương một tập con của `U`: bit `1` nghĩa là phần tử thuộc tập.

Giả sử hai bitset `A` và `B` **cùng độ dài và cùng quy ước ánh xạ chỉ số**, ta có:

| Phép tập hợp | Phép bitwise | Ý nghĩa |
| --- | --- | --- |
| Giao `A ∩ B` | `A & B` | Chỉ các vị trí bật ở cả hai |
| Hợp `A ∪ B` | `A \| B` | Vị trí bật ở ít nhất một bên |
| Hiệu `A \ B` | `A & ~B` | Vị trí bật ở A và tắt ở B |
| Hiệu đối xứng `A △ B` | `A ^ B` | Vị trí bật ở đúng một bên |
| Phần bù trong miền `U` | `~A` cùng mặt nạ `n` bit | Tất cả vị trí hợp lệ không thuộc A |

Ví dụ một từ 8 bit:

```python
A = 0b00101100
B = 0b00011010
MASK = 0xFF

print(f"{A & B:08b}")            # 00001000
print(f"{A | B:08b}")            # 00111110
print(f"{A & ~B:08b}")           # 00100100
print(f"{A ^ B:08b}")            # 00110110
print(f"{(~A) & MASK:08b}")      # 11010011
```

Trong Python, `~A` trên số nguyên không âm cho ra **số nguyên âm** theo biểu diễn số có dấu vô hạn về mặt ngữ nghĩa. Vì vậy, khi muốn phần bù của **dãy chỉ có `n` bit**, phải dùng mặt nạ giới hạn miền, chẳng hạn `(~A) & ((1 << n) - 1)`. Trong mảng nhiều từ, cần cắt bit đệm của từ cuối sau thao tác NOT.

### 7.1. Tính bao hàm và kiểm tra rỗng

- `A` là tập con của `B` khi `(A & B) == A`, giả sử các bit ngoài miền đã được xử lý đúng.
- Hai tập rời nhau khi `(A & B) == 0`.
- Tập rỗng khi không có bit nào bật.

Với nhiều từ, thực hiện các phép AND/OR/XOR tương ứng trên **cùng chỉ số từ**. Nếu có `m = ceil(n/w)` từ, chi phí quét tất cả các từ là `O(m)` thao tác từ máy, tương đương `O(ceil(n/w))`.

### 7.2. Đếm số bit `1`: population count

Số phần tử có trạng thái `True` là số bit `1` (*popcount* hoặc *population count*).

```python
mask = 0b10110100
print(mask.bit_count())      # 4
```

Trên một từ có độ rộng cố định, nhiều CPU có chỉ thị đếm bit hỗ trợ thao tác này rất nhanh. Một dãy dài `n` bit phải đếm các từ liên quan, thường **`O(ceil(n/w))` thao tác trên từ**. Trong Python, `int.bit_count()` xử lý các chữ số nội bộ của số nguyên; với số nguyên rất lớn, không nên coi chi phí của nó luôn là `O(1)`.

### 7.3. Duyệt các vị trí bật

Một cách hữu ích khi ít bit bật là liên tục lấy bit thấp nhất đang bật:

```python
mask = 0b10100100   # Các vị trí 2, 5, 7 bật
positions = []

while mask:
    lowest = mask & -mask
    position = lowest.bit_length() - 1
    positions.append(position)
    mask &= mask - 1

print(positions)      # [2, 5, 7]
```

Đẳng thức `mask & (mask - 1)` xóa bit `1` thấp nhất; `mask & -mask` cô lập chính bit đó. Trong mô hình thao tác từ máy `w` bit, vòng lặp chạy theo **số bit bật** thay vì mọi vị trí trong từ. Với số nguyên rất lớn của Python, chi phí từng phép toán còn phụ thuộc số chữ số máy nội bộ.

## 8. Ước lượng bộ nhớ và độ phức tạp

Nếu một mảng Boolean lưu mỗi phần tử bằng **một byte**, phần dữ liệu cần `n` byte. Dãy bit đóng gói lý tưởng cần:

\[
M_{\text{packed}}=\left\lceil\frac{n}{8}\right\rceil\ \text{byte}
\]

Nếu lưu thành từ `w` bit với `w` chia hết cho 8, phần vùng chứa từ cần:

\[
M_{\text{words}}=
\left\lceil\frac{n}{w}\right\rceil \times \frac{w}{8}
\quad \text{byte}
\]

| Số trạng thái `n` | Mỗi trạng thái 1 byte | Đóng gói theo từ 64 bit | Phần tiết kiệm trong mô hình |
| --- | ---: | ---: | ---: |
| `5` | 5 byte | 8 byte (1 từ) | Không tiết kiệm vì phải làm tròn 1 từ |
| `64` | 64 byte | 8 byte (1 từ) | 56 byte |
| `130` | 130 byte | 24 byte (3 từ) | 106 byte |
| `1.000.000` | 1.000.000 byte | 125.000 byte (15.625 từ) | 875.000 byte |

**Đây là số byte của vùng dữ liệu trong mô hình**, không phải tổng bộ nhớ tiến trình. Một mảng `bool` có thể dùng biểu diễn khác tùy ngôn ngữ, và bitset có thêm metadata như độ dài, con trỏ, sức chứa dư hoặc header cấp phát. Ví dụ trong Python, `list[bool]` giữ tham chiếu tới các đối tượng và `list[int]` chứa nhiều từ mô phỏng vẫn có overhead đáng kể; muốn đo RAM phải dùng công cụ và kiểu dữ liệu thực tế.

### Chi phí thao tác: nhìn theo số từ máy

Đặt `m = ceil(n/w)` với `w` là độ rộng từ cố định:

| Thao tác | Một từ `w` bit | Dãy `n` bit lưu trong `m` từ |
| --- | --- | --- |
| Đọc, đặt, xóa, đảo tại chỉ số hợp lệ | `O(1)` | `O(1)` để xác định và sửa một từ |
| Đếm tất cả bit bật | `O(1)` trong mô hình có popcount từ máy | `O(m)` |
| AND/OR/XOR hai dãy | `O(1)` | `O(m)` |
| Xóa toàn bộ về 0 | `O(1)` | `O(m)` |
| Duyệt toàn bộ `n` trạng thái | `O(w)` nếu kiểm tra từng bit | `O(n)` |
| Tìm bit bật đầu tiên | Có thể dùng phép tìm bit trên từ | Trường hợp xấu quét `O(m)` từ |
| Chèn hoặc xóa tại vị trí logic làm đổi thứ tự các bit phía sau | Có thể cần dịch trong từ | Thường `O(m)` do phải dịch và mang bit qua ranh giới từ |

Các ký hiệu `O(1)` trên **từ cố định** giả định các phép toán từ máy là hằng số. Với `int` có độ rộng tùy ý trong Python, đặt một bit rất cao hoặc thực hiện OR/NOT giữa các số nguyên dài có thể phải duyệt/cấp phát theo **số chữ số máy**; không được suy luận rằng mọi phép bitwise trên Python `int` đều hằng số.

## 9. So sánh bitset với các lựa chọn khác

| Tiêu chí | Mảng Boolean | Bitset đóng gói | Tập hợp chỉ số (`set`/bảng băm) |
| --- | --- | --- | --- |
| Phần dữ liệu | Thường một ô/Boolean; byte thực tùy biểu diễn | Khoảng 1 bit/Boolean cùng bit đệm | Lưu riêng các chỉ số đang thuộc tập |
| Truy cập theo chỉ số | Thường `O(1)` | `O(1)` với từ cố định | Kiểm tra thành viên kỳ vọng `O(1)` theo khóa |
| Đọc/sửa một phần tử | Dễ hiểu, thường trực tiếp | Cần mask và quy ước bit | Dùng thao tác thêm/xóa phần tử |
| Hợp/giao giữa các tập lớn | Thường phải duyệt phần tử | Xử lý `w` trạng thái mỗi từ | Duyệt các phần tử được lưu, hiệu quả tùy kích thước tập |
| Miền chỉ số cực lớn nhưng rất ít bit bật | Tốn bộ nhớ theo độ lớn miền | Vẫn tốn bộ nhớ theo độ lớn miền | Thường phù hợp hơn |
| Chèn/xóa theo vị trí làm dời chỉ số phía sau | Phải dời phần tử | Phải dịch bit qua các từ | Không phải biểu diễn thứ tự tuyến tính theo chỉ số |
| Tính minh bạch khi lập trình | Cao | Cần hiểu bitwise và biên từ | Cao khi thao tác như tập hợp |

Nếu **miền chỉ số dày đặc và ổn định**, ví dụ trạng thái của 100.000 đỉnh được đánh số từ `0`, bitset là một ứng viên tốt. Nếu chỉ có vài ID bật giữa hàng tỷ ID có thể có, bitset thường lãng phí khoảng trống và một `set` hoặc cấu trúc bitmap nén có thể hợp lý hơn.

Các **bitmap nén** có thể giảm bộ nhớ khi các bit `0`/`1` tạo những mẫu thuận lợi; đổi lại cần thuật toán giải mã và thao tác phức tạp hơn. Không có một lựa chọn đúng cho mọi mật độ dữ liệu và mọi kiểu truy vấn.

## 10. Ứng dụng: tập đỉnh đã thăm khi duyệt đồ thị

Trong BFS/DFS, ta thường cần biết **mỗi đỉnh đã được thăm hay chưa**. Với `V` đỉnh đánh số liên tiếp, có thể lưu `visited` bằng:

- Mảng Boolean độ dài `V`: đơn giản, thuận tiện.
- Bitset độ dài `V`: tiết kiệm vùng dữ liệu khi `V` lớn.
- Bảng băm/tập chỉ số: phù hợp nếu không gian ID lớn nhưng số đỉnh thực sự được thăm ít.

Ví dụ dùng một số nguyên Python làm bitmask cho đồ thị nhỏ:

```python
from collections import deque

# Đồ thị có 5 đỉnh, các nhãn là số 0..4.
adj = [
    [1, 2],     # 0
    [3],        # 1
    [3, 4],     # 2
    [],         # 3
    [0],        # 4
]

def bfs_bitmask(adj, start):
    if not 0 <= start < len(adj):
        raise IndexError("Đỉnh bắt đầu không hợp lệ")

    visited = 1 << start
    queue = deque([start])
    order = []

    while queue:
        u = queue.popleft()
        order.append(u)
        for v in adj[u]:
            if (visited & (1 << v)) == 0:
                visited |= 1 << v
                queue.append(v)
    return order

print(bfs_bitmask(adj, 0))   # [0, 1, 2, 3, 4]
```

**Bất biến BFS:** đánh dấu đỉnh `v` ngay khi đưa vào queue, để một đỉnh có nhiều cạnh đi vào không bị đưa vào queue lặp lại. Ví dụ giả định mọi nhãn `v` trong danh sách kề đều là chỉ số đỉnh hợp lệ, không âm.

Thuật toán BFS với danh sách kề thăm tối đa `V` đỉnh và `E` cạnh, nên có thời gian `O(V+E)` khi kiểm tra/đặt bit được xem là `O(1)` trên từ máy cố định hoặc bitset hỗ trợ truy cập từ trực tiếp. **Phiên bản dùng một số nguyên Python lớn** có chi phí phép bit phụ thuộc kích thước số, do đó không nên mặc nhiên áp dụng đúng cùng giới hạn thời gian cho mọi `V`. Queue vẫn có thể tốn `O(V)` bộ nhớ phụ, nên nén `visited` không có nghĩa toàn bộ BFS chỉ dùng `O(V/8)` byte.

## 11. Phân biệt dãy bit với chuỗi ký tự '0' và '1'

Ví dụ dữ liệu hiển thị `"10110001"` là **chuỗi văn bản gồm tám ký tự**, còn `0b10110001` là **giá trị số có tám bit có nghĩa ở phần biểu diễn nhị phân**. Không thể lấy độ dài chuỗi ký tự làm độ dài bit được đóng gói trong RAM.

```python
text = "10110001"
packed = int(text, 2)
print(len(text))               # 8 ký tự
print(packed)                  # 177
print(packed.to_bytes(1, "big"))  # b'\xb1'
```

Một chuỗi gồm tám ký tự ASCII `0`/`1` cần tám byte mã hóa ASCII (chưa tính overhead của đối tượng chuỗi), còn một byte có thể mã hóa cả tám trạng thái. Mã hóa ký tự Unicode và biểu diễn chuỗi trong runtime có các quy tắc và chi phí riêng.

### 11.1. Gửi/nhận bitset dưới dạng byte

Khi bitset cần ghi tệp hoặc truyền qua mạng, phải đặc tả rõ:

1. **Độ dài logic `n`**: để biết bao nhiêu bit cuối thực sự có nghĩa.
2. **Vị trí bit trong byte/từ**: chẳng hạn bit 0 tương ứng bit thấp nhất.
3. **Thứ tự byte** trong dữ liệu truyền: little-endian hay big-endian.
4. **Quy tắc bit đệm**: thường yêu cầu các bit ngoài độ dài logic bằng 0.

Ví dụ Python tuần tự hóa một từ 16 bit:

```python
word = 0x1234
print(word.to_bytes(2, "little").hex())  # 3412
print(word.to_bytes(2, "big").hex())     # 1234
```

**Byte order** mô tả cách sắp xếp các byte của một giá trị nhiều byte; nó không tự thay đổi quy ước **bit `k` có trọng số `2^k`** bên trong giá trị số. Hai hệ thống phải thống nhất cả biểu diễn byte lẫn cách ánh xạ Boolean vào chỉ số logic mới có thể trao đổi bitset chính xác.

## 12. Các lỗi thường gặp

### Lỗi 1 — Dịch quá độ rộng hoặc dùng kiểu có dấu không phù hợp

`1 << 63` có thể không mang nghĩa mong đợi nếu `1` là `int` có dấu 32 bit. Dùng `UINT64_C(1) << bit` và chỉ khi `bit < 64`. Dịch đúng 64 bit trên kiểu 64 bit là không hợp lệ trong C/C++.

### Lỗi 2 — Nhầm chỉ số logic và vị trí trong từ

Với `i = 70`, `w = 64`, từ chứa bit là `1` và vị trí bên trong từ là `6`. Dịch một từ `words[1]` trực tiếp `1 << 70` là sai; phải dùng `1 << 6` theo kiểu phù hợp.

### Lỗi 3 — Quên bit đệm ở từ cuối

Khi `n` không chia hết cho `w`, NOT hoặc tải dữ liệu từ tệp có thể làm bit đệm bật thành `1`. Nếu đếm hoặc duyệt các bit đó, kết quả vượt quá `n` phần tử. Giữ chúng ở `0` hoặc luôn giới hạn phép toán vào miền hợp lệ.

### Lỗi 4 — Nhầm Python `~mask` với mặt nạ hữu hạn

`~0` trong Python là `-1`, không phải một byte `0b11111111`. Phải cắt bằng `& ((1 << n) - 1)` khi muốn phần bù hữu hạn `n` bit.

### Lỗi 5 — Dùng OR khi cần XOR hoặc ngược lại

`OR` dùng để **đặt bật**, còn `XOR` dùng để **đảo trạng thái**. Gọi `x ^= mask` hai lần sẽ đưa bit về giá trị cũ; dùng XOR thay cho OR có thể vô tình thu hồi cờ đã bật.

### Lỗi 6 — Giả định nhiều thao tác cập nhật bit đồng thời luôn an toàn

Nếu nhiều luồng cùng sửa các bit khác nhau trong **một từ dùng chung**, thao tác đọc–sửa–ghi như `word |= mask` có thể mất cập nhật nếu không được đồng bộ hóa. Khi cần đồng thời, phải dùng primitive atomic phù hợp, khóa hoặc phân vùng quyền ghi theo thiết kế. Sự khác biệt giữa bit logic không có nghĩa là các bản cập nhật lên cùng từ máy độc lập ở cấp phần cứng.

### Lỗi 7 — Nhầm độ phức tạp của một từ với số nguyên độ rộng tùy ý

Phép OR trên một từ 64 bit có thể xem là `O(1)`. Phép OR trên một số nguyên Python dài hàng triệu bit phải xử lý nhiều chữ số nội bộ và có thể cấp phát số mới; vì vậy chi phí tăng theo độ dài biểu diễn.

## 13. Quy trình lựa chọn cách lưu trạng thái Boolean

1. **Xác định miền chỉ số:** có `n` vị trí từ `0..n-1` hay ID thưa, không liên tục? Nếu ID thưa, cân nhắc ánh xạ sang chỉ số liên tiếp hoặc dùng tập hợp.
2. **Đo mật độ bit bật:** phần lớn `0`, phần lớn `1` hay thay đổi liên tục? Dãy dày đặc thường phù hợp bitset; dữ liệu cực thưa có thể hợp biểu diễn khác.
3. **Xác định thao tác chủ đạo:** đọc/đặt từng bit, popcount, hợp/giao hai tập, hay chèn vị trí mới làm các chỉ số sau đổi theo?
4. **Chọn độ rộng từ và kiểu dữ liệu:** `uint32_t`, `uint64_t`, mảng bit chuyên dụng hoặc thư viện bitset; lưu ý cách ngôn ngữ quản lý bộ nhớ và độ rộng số.
5. **Đặt bất biến rõ ràng:** `0 <= i < n`, `m = ceil(n/w)`, bit đệm không được tính như dữ liệu, các phép toán hai bitset phải cùng miền chỉ số.
6. **Kiểm tra tính đúng:** thử chỉ số `0`, `w-1`, `w`, `n-1`, `n`, dãy rỗng, số bit không chia hết cho từ máy và phép NOT trên từ cuối.
7. **Đánh giá hiệu năng thực tế:** tính cả metadata, chi phí cấp phát, việc quét nhiều từ, đồng bộ hóa và nhu cầu dùng chung với queue/stack trong thuật toán.

## 14. Bài tập tự kiểm tra

1. Một từ 8 bit có giá trị `0b01010010`. Những vị trí bit nào đang bật theo quy ước LSB là bit 0? Sau khi đặt bit 0 rồi xóa bit 4, từ còn giá trị nhị phân nào?
2. Cần lưu `n = 1.003` Boolean bằng các từ 64 bit. Cần bao nhiêu từ? Có bao nhiêu bit đệm ở từ cuối? Chỉ số logic `1.002` thuộc từ nào và vị trí nào trong từ?
3. Viết hàm `is_set(words, n, i)` kiểm tra một bit của dãy được đóng gói theo từ 64 bit, có báo lỗi khi chỉ số âm hoặc không nhỏ hơn `n`.
4. Có hai tập trong miền tám phần tử: `A = {0, 2, 5}` và `B = {2, 3}`. Hãy viết mask của từng tập và tính giao, hợp, hiệu `A \ B` bằng các toán tử bit.
5. Vì sao không được viết `1ULL << 64` để tạo bit thứ 64 của một từ 64 bit trong C/C++? Cần truy cập trạng thái chỉ số logic 64 như thế nào nếu dùng mảng các từ 64 bit?
6. Một bitset dài 130 bit có ba từ 64 bit. Nếu thực hiện NOT trên cả ba từ mà không cắt bit đệm, phép `count()` có thể sai ra sao?
7. Trong BFS trên một triệu đỉnh, việc thay mảng Boolean bằng bitset có giảm **toàn bộ** RAM của BFS xuống tám lần không? Giải thích bằng các phần dữ liệu khác cần lưu.
8. Một dịch vụ có miền ID lên tới một tỷ nhưng chỉ khoảng 10.000 ID đang bật. Nên bắt đầu thử bitset không nén, tập băm hay bitmap nén? Nêu tiêu chí thời gian, bộ nhớ và mức độ phức tạp cài đặt.

### Gợi ý đối chiếu một số kết quả

- **Câu 1:** các bit đang bật là `1, 4, 6`; đặt bit 0 được `01010011`, xóa bit 4 còn `01000011`.
- **Câu 2:** `ceil(1003 / 64) = 16` từ; tổng `1.024` vị trí nên có `21` bit đệm; `i = 1002` thuộc từ `15`, vị trí `42` vì `1002 = 15 × 64 + 42`.
- **Câu 4:** `A = 0b00100101`, `B = 0b00001100`; giao `0b00000100`, hợp `0b00101101`, hiệu `A \ B = 0b00100001`.

## 15. Ghi nhớ

**Dãy bit** biểu diễn nhiều giá trị Boolean bằng từng bit thay vì từng ô riêng. Với từ rộng `w` bit, vị trí logic `i` nằm tại `words[i // w]` và bit `i % w`; các phép `AND`, `OR`, `XOR` và `NOT` cho phép thao tác hiệu quả trên từng từ hoặc nhóm trạng thái. Cần bảo vệ giới hạn chỉ số, kiểm soát các **bit đệm**, phân biệt số nguyên độ rộng cố định với số nguyên độ rộng tùy ý và thống nhất cách tuần tự hóa. Bitset thường phù hợp cho **miền chỉ số dày đặc, ổn định và các phép toán tập hợp hàng loạt**; nếu miền cực thưa hoặc phải chèn/xóa vị trí liên tục, hãy cân nhắc cấu trúc khác theo bất biến và chi phí thực tế.
