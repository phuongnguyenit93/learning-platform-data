# Đánh đổi của bitset khi miền giá trị dày hoặc thưa

> **Chương:** Chuỗi và dãy bit  
> **Học phần:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

Giả sử cần lưu một tập hợp các mã số nguyên và trả lời câu hỏi: “Mã `x` đã xuất hiện chưa?”. Một cách lưu rất gọn là **bitset** (*bitmap*, *bit vector*): dành đúng **một bit cho mỗi giá trị có thể xuất hiện**, đặt bit bằng `1` nếu giá trị thuộc tập hợp và `0` nếu không.

Cách này có thể tiết kiệm bộ nhớ và hỗ trợ nhiều phép tập hợp cực nhanh khi miền mã số nhỏ hoặc đủ **dày**. Nhưng nếu chỉ có vài mã nằm rải rác trong một miền số nguyên khổng lồ, bitset thông thường có thể lãng phí bộ nhớ nghiêm trọng. Để chọn đúng giữa bitset, bảng băm, mảng sắp xếp và bitmap nén, cần xét **kích thước miền**, **mật độ phần tử**, **loại thao tác** và **chi phí mở rộng miền**.

Bài học kết nối biểu diễn bit với các chủ đề của `COMPUTER_SCIENCE_DATA_STRUCTURES`: bất biến và thao tác của mảng, stack, queue, bảng băm, cây, heap và đồ thị; mục tiêu là lựa chọn cấu trúc dữ liệu dựa trên độ phức tạp thời gian và bộ nhớ thực tế.

## 1. Bitset biểu diễn tập hợp bằng một ánh xạ bit

Giả sử tập giá trị được phép là một miền số nguyên liên tiếp:

```text
D = {L, L+1, ..., H}
U = H - L + 1  (số giá trị có thể có)
```

Ta ánh xạ mỗi giá trị `x` trong `D` tới một vị trí bit duy nhất:

```text
offset(x) = x - L
bit[offset(x)] = 1  ⇔  x thuộc tập S
bit[offset(x)] = 0  ⇔  x không thuộc tập S
```

Ví dụ, miền `D = {0,1,2,3,4,5,6,7}` và tập `S = {1,3,6}`:

```text
Giá trị x:     0   1   2   3   4   5   6   7
Bit S[x]:      0   1   0   1   0   0   1   0

                  ↑       ↑           ↑
                x = 1   x = 3       x = 6
```

Chỉ cần **8 bit**, tức một byte, để biểu diễn sự có mặt/vắng mặt của cả tám giá trị. Đây là một **tập hợp** (*set*): thêm cùng một mã hai lần không tạo hai bản sao. Nếu ứng dụng cần biết mã xuất hiện **bao nhiêu lần**, cần thêm cấu trúc đếm (chẳng hạn mảng số đếm hoặc bảng băm).

Bitset thông thường cũng không lưu trực tiếp dữ liệu đi kèm mã, như tên khách hàng hoặc trọng số; khi mỗi khóa phải ánh xạ đến một giá trị bất kỳ, mảng chỉ số hoặc bảng băm có thể cần thiết.

### 1.1. Phân biệt kích thước miền, số phần tử và mật độ

Ba đại lượng quyết định chi phí:

- `U = |D|`: **kích thước miền giá trị khả dĩ** (*universe size*).
- `n = |S|`: **số giá trị khác nhau thực sự xuất hiện**, với `0 ≤ n ≤ U`.
- `p = n / U`: **mật độ chiếm dụng** của tập hợp trong miền, khi `U > 0`.

Ví dụ:

| Trường hợp | Miền cho phép `D` | `U` | Tập đang có `S` | `n` | `p` |
|---|---|---:|---|---:|---:|
| Khá dày | `0..7` | 8 | `{0,1,3,4,5,6}` | 6 | 75% |
| Thưa trong miền nhỏ | `0..7` | 8 | `{1,6}` | 2 | 25% |
| Rất thưa trong miền lớn | `0..999999` | 1.000.000 | Chỉ 1.000 giá trị | 1.000 | 0,1% |

“**Miền dày**” đôi khi được dùng để chỉ các khóa nguyên có phạm vi **nhỏ, liên tiếp** và thuận lợi để lập chỉ số trực tiếp. “**Tập dày**” mô tả tỷ lệ `n/U` cao. Hai ý này liên quan nhưng không giống nhau: một tập có rất ít phần tử vẫn có thể dùng bitset hợp lý nếu `U` cực nhỏ; ngược lại một tập có 100.000 phần tử vẫn có thể rất thưa nếu `U` lên tới hàng tỷ.

Để tránh nhầm, bài học sẽ luôn nêu cả `U` và `n` khi so sánh.

### 1.2. Miền có số âm và miền không bắt đầu từ 0

Không cần bắt đầu ở 0. Với `D = {-2,-1,0,1,2,3,4,5}`:

```text
Giá trị:      -2  -1   0   1   2   3   4   5
Offset x-L:    0   1   2   3   4   5   6   7
Bit:           1   0   1   0   0   0   0   1

S = {-2, 0, 5}
```

Công thức `x-L` đưa mã số âm về chỉ số không âm. Trước khi đọc/ghi bit phải kiểm tra `L ≤ x ≤ H`. Nếu chỉ biết khóa âm/dương rất xa nhau, dùng `max-min+1` có thể khiến bitset không còn khả thi.

## 2. Bộ nhớ bitset phụ thuộc vào miền, không phụ thuộc số phần tử đang có

Một bitset không nén cần đúng `U` bit hữu ích; nếu lưu bằng byte thì cần:

\[
B_{\text{bitset}}=\left\lceil\frac{U}{8}\right\rceil\text{ byte}.
\]

Nếu dùng mảng các từ máy có `W` bit mỗi từ, cần `\lceil U/W\rceil` từ. Một số bit ở cuối từ/byte cuối có thể là **bit đệm** và phải được bỏ qua khi đọc hoặc thực hiện phép bù.

| `U`: số giá trị trong miền | Dung lượng bit hữu ích | Bộ nhớ tối thiểu khi đóng gói theo byte |
|---:|---:|---:|
| 64 | 64 bit | 8 byte |
| 1.000 | 1.000 bit | 125 byte |
| 1.000.000 | 1.000.000 bit | 125.000 byte ≈ 122,1 KiB |
| 100.000.000 | 100.000.000 bit | 12.500.000 byte ≈ 11,9 MiB |
| 1.000.000.000 | 1.000.000.000 bit | 125.000.000 byte ≈ 119,2 MiB |

Đây là chi phí **riêng vùng bit**, chưa tính metadata của đối tượng, bộ cấp phát hay phần bộ nhớ phụ của chương trình. Lợi thế lớn nhất là **mỗi giá trị có thể có chỉ tiêu tốn một bit**, không cần thêm một đối tượng hoặc nút cho từng phần tử đang hiện diện.

Nhưng đặc điểm ấy đồng thời là điểm yếu của bitset thô: dù tập rỗng, nếu đã cấp cố định miền `U` thì vẫn dùng chừng ấy bit. Đối với `U = 1.000.000.000` và chỉ `n = 100` mã xuất hiện, bitset vẫn cần khoảng **119 MiB** chỉ cho dữ liệu bit.

### 2.1. So sánh với bảng băm và mảng sắp xếp

Giả sử `n` khóa số nguyên riêng biệt:

| Biểu diễn | Bộ nhớ khái quát | Phần phụ thuộc vào |
|---|---|---|
| Bitset không nén | `Θ(U)` **bit** | Kích thước miền cho phép |
| Tập hợp bảng băm (*hash set*) | `Θ(n)` mục, hệ số hằng phụ thuộc container | Số khóa thực sự có; bucket, metadata, khoảng trống |
| Mảng chứa `n` khóa sắp xếp | `Θ(n)` phần tử | Số khóa thực sự có và kích thước mỗi khóa |
| Danh sách liên kết các khóa | `Θ(n)` nút | Số khóa và overhead liên kết mỗi nút |
| Bitmap nén thích nghi | Phụ thuộc phân bố khóa và cách nén | Số phần tử, các đoạn liên tiếp, cấu trúc các nhóm bit |

Bảng băm và mảng sắp xếp **không cấp slot cho mọi giá trị vắng mặt** trong miền rộng. Vì vậy, chúng thường phù hợp hơn nếu mã số cực lớn và phân tán.

Bitset cũng có thể được dùng làm **mảng đánh dấu trực tiếp** khi khóa chỉ là các ID nguyên trong phạm vi nhỏ. Nhưng với khóa chuỗi, UUID hoặc số nguyên cực lớn, cần cơ chế ánh xạ khóa sang ID gọn; nếu đã cần bảng băm cho phép ánh xạ đó, phải tính chi phí của bảng băm vào giải pháp tổng thể.

### 2.2. Tính ngưỡng hòa vốn về bộ nhớ

Để ước lượng, giả sử một cách lưu thưa tiêu tốn trung bình `h` byte cho **mỗi khóa đang có** (đã gộp overhead), thì:

```text
Bitset:       khoảng U / 8 byte
Lưu thưa:     khoảng h × n byte

Bitset nhỏ hơn khi:
    U / 8 < h × n
⇔   n / U > 1 / (8h)
⇔   p > 1 / (8h)
```

Ví dụ **minh họa** nếu `h = 32 byte/khóa`:

```text
Ngưỡng lý thuyết:
p > 1 / (8 × 32) = 1 / 256 ≈ 0,39%
```

Với `U = 1.000.000`, bitset khoảng `125.000 byte`. Nếu có `n = 1.000` khóa và giả định lưu thưa mất `32.000 byte` thì lưu thưa tiết kiệm hơn; nếu `n = 50.000` khóa thì ước lượng lưu thưa là `1.600.000 byte`, vượt xa bitset.

**Không dùng 0,39% như một ngưỡng cố định cho mọi hệ thống.** Giá trị `h` ở đây do giả định để tính toán, không phải kích thước chuẩn của `set` Python, `unordered_set` C++ hay bất kỳ container cụ thể nào. Overhead, hệ số tải, loại khóa, allocator, bitmap nén và yêu cầu hiệu năng đều có thể thay đổi kết quả.

## 3. Thao tác cơ bản trên bitset

Cho khóa `x` có offset `i = x-L`, số thứ tự byte và vị trí bit trong byte là:

```text
byte_index = i // 8
bit_index  = i % 8
mask       = 1 << bit_index
```

Các thao tác:

```text
contains(x): (data[byte_index] & mask) != 0
add(x):      data[byte_index] |= mask
remove(x):   data[byte_index] &= ~mask
toggle(x):   data[byte_index] ^= mask   (đảo trạng thái bit)
```

Trong mô hình RAM, khi miền và vùng nhớ đã được cấp sẵn, **kiểm tra, thêm hoặc bỏ một giá trị có chỉ số hợp lệ** thực hiện số phép tính cố định và truy cập một byte/từ máy, nên có thời gian `O(1)`.

- `add(x)` có tính **idempotent**: thêm cùng `x` nhiều lần vẫn chỉ có một bit 1.
- `remove(x)` có thể định nghĩa là xóa nếu có, không làm gì nếu vắng mặt.
- `toggle(x)` **khác** với thêm: nếu bit đang bằng 1, thao tác này biến nó thành 0.
- Các phép dịch và mask phải sử dụng kiểu số đủ rộng, tránh dịch vượt số bit của từ máy theo quy tắc ngôn ngữ.

Cần ghi rõ hành vi với `x` **ngoài miền**. Một API có thể báo lỗi khi thêm khóa ngoài miền, nhưng trả `False` khi hỏi thành viên ngoài miền. Đây là lựa chọn hợp đồng; không được tính offset rồi truy cập bộ nhớ trước khi kiểm tra cận.

### 3.1. Ví dụ Python: bitset bằng `bytearray`

Mã dưới đây dùng `bytearray` để thấy rõ **mỗi byte chứa tám bit**, hỗ trợ miền có số âm. Dữ liệu bit luôn được cấp đúng `ceil(U/8)` byte. Ví dụ tương thích Python 3.10 trở lên.

```python
class BitSetRange:
    def __init__(self, low: int, high: int) -> None:
        if low > high:
            raise ValueError("empty domain is not supported here")
        self.low = low
        self.high = high
        self._width = high - low + 1
        self._data = bytearray((self._width + 7) // 8)
        self._count = 0

    def _locate(self, value: int) -> tuple[int, int]:
        if not self.low <= value <= self.high:
            raise ValueError("value outside the domain")
        return divmod(value - self.low, 8)

    def add(self, value: int) -> bool:
        byte_index, bit_index = self._locate(value)
        mask = 1 << bit_index
        if self._data[byte_index] & mask:
            return False  # đã có
        self._data[byte_index] |= mask
        self._count += 1
        return True

    def contains(self, value: int) -> bool:
        if not self.low <= value <= self.high:
            return False
        byte_index, bit_index = self._locate(value)
        return bool(self._data[byte_index] & (1 << bit_index))

    def discard(self, value: int) -> bool:
        if not self.contains(value):
            return False
        byte_index, bit_index = self._locate(value)
        self._data[byte_index] &= ~(1 << bit_index) & 0xFF
        self._count -= 1
        return True

    def intersection(self, other: "BitSetRange") -> "BitSetRange":
        if (self.low, self.high) != (other.low, other.high):
            raise ValueError("bitsets must have the same domain")
        result = BitSetRange(self.low, self.high)
        result._data = bytearray(
            left & right
            for left, right in zip(self._data, other._data)
        )
        result._count = sum(byte.bit_count() for byte in result._data)
        return result

    def __len__(self) -> int:
        return self._count

    def __iter__(self):
        for byte_index, word in enumerate(self._data):
            while word:
                lowest_bit = word & -word
                bit_index = lowest_bit.bit_length() - 1
                offset = byte_index * 8 + bit_index
                if offset < self._width:
                    yield self.low + offset
                word ^= lowest_bit


s = BitSetRange(-2, 5)
assert s.add(-2)
assert s.add(0)
assert s.add(5)
assert not s.add(0)       # không nhân đôi phần tử
assert len(s) == 3
assert s.contains(-2)
assert not s.contains(3)
assert not s.contains(100)  # ngoài miền trả False
assert list(s) == [-2, 0, 5]

t = BitSetRange(-2, 5)
t.add(0)
t.add(2)
common = s.intersection(t)
assert list(common) == [0]

assert s.discard(-2)
assert not s.discard(-2)
assert list(s) == [0, 5]
```

Trong lớp minh họa:

- `_count` đếm số bit đang bằng 1, không phải `_width`. Bất biến là `0 ≤ _count ≤ _width` và `_count` bằng số bit 1 trong miền.
- `_data` có `ceil(_width/8)` byte; các bit đệm của byte cuối luôn giữ bằng 0 vì chỉ thêm giá trị trong miền.
- `add`, `contains` và `discard` truy cập một byte: `O(1)` theo số giá trị trong miền trong mô hình truy cập mảng.
- `intersection` duyệt mọi byte: `O(ceil(U/8))` với mã Python này. Triển khai tối ưu dùng từ máy `W` bit có thể xử lý `W` giá trị trong một phép toán.
- `__iter__` phải quét qua mọi byte, kể cả byte hoàn toàn bằng 0, rồi phát ra các bit đang bật: `O(ceil(U/8) + n)` trong mô hình mã trên.

Dòng `_count` giúp trả số phần tử trong `O(1)`, nhưng yêu cầu mọi thao tác cập nhật phải giữ nó đồng bộ. Nếu bỏ `_count` và tính lại bằng cách đếm tất cả bit 1, việc đếm sẽ tốn thời gian tỷ lệ với số byte hoặc số từ máy.

**Lưu ý thực thi:** nếu yêu cầu miền trải dài hàng tỷ giá trị, không nên cấp `bytearray` khổng lồ chỉ để thử ví dụ; hãy đánh giá dung lượng cần thiết trước.

## 4. Phép tập hợp: nơi bitset thường có lợi thế lớn

Bitset xử lý các phép tập hợp bằng phép toán logic trên những từ bit tương ứng. Giả sử `A` và `B` được ánh xạ trên **cùng một miền** và cùng quy ước offset.

| Phép tập hợp | Phép toán bit | Ý nghĩa |
|---|---|---|
| Hợp `A ∪ B` | `bitsA OR bitsB` | Có mặt trong ít nhất một tập |
| Giao `A ∩ B` | `bitsA AND bitsB` | Có mặt trong cả hai tập |
| Hiệu `A \\ B` | `bitsA AND NOT bitsB` | Có trong A nhưng không có trong B |
| Hiệu đối xứng `A △ B` | `bitsA XOR bitsB` | Có trong đúng một tập |
| Bù `D \\ A` | `NOT bitsA`, **chặn trong U bit hợp lệ** | Những giá trị thuộc miền nhưng chưa có trong A |

Ví dụ:

```text
D = {0,1,2,3,4,5,6,7}
A = {0,2,5}       00100101   (hiển thị bit 7 ở bên trái)
B = {1,2,5,7}     10100110

A OR B            10100111   = {0,1,2,5,7}
A AND B           00100100   = {2,5}
A XOR B           10000011   = {0,1,7}
```

Khi lưu `U` bit trong các từ máy rộng `W` bit, một phép hợp/giao trên toàn miền có thể thực hiện bằng khoảng `ceil(U/W)` phép toán từ:

\[
T_{\mathrm{union}}(U)=\Theta\!\left(\left\lceil\frac{U}{W}\right\rceil\right).
\]

Với bảng băm, hợp/giao thường phải duyệt các phần tử thực sự có mặt và thực hiện các phép tìm/đưa vào tập, tốn trung bình theo `n_A` và `n_B` dưới giả định băm thích hợp. Vì thế:

- **Miền nhỏ hoặc tập dày, cần lặp nhiều lần phép giao/hợp:** bitset thường rất hiệu quả.
- **Miền rất rộng nhưng mỗi tập chỉ có vài phần tử:** bitset thô vẫn phải duyệt `U/W` từ, trong khi duyệt các tập thưa có thể rẻ hơn.

Một lưu ý quan trọng: nếu `U` không chia hết cho `W` hoặc 8, phép bù `NOT` còn đảo cả các **bit đệm ngoài miền**. Phải dùng mask để đặt chúng về 0 trước khi xem đó là tập hợp hợp lệ.

### 4.1. Đếm, liệt kê, tìm phần tử tiếp theo

Nhiều CPU hỗ trợ phép **population count** (*popcount*) để đếm số bit 1 trong một từ máy. Với `m = ceil(U/W)` từ, đếm số phần tử bằng tổng popcount các từ trong `O(m)`. Nếu duy trì bộ đếm được cập nhật chính xác sau thêm/xóa, có thể lấy `n` trong `O(1)`, đánh đổi thêm một trường và logic cập nhật.

Để **liệt kê mọi giá trị đang có**, một bitset đơn giản phải quét cả các phần không chứa phần tử. Với bitmap thô, giới hạn thường là `O(U/W + n)` nếu quét theo từ máy rồi trích từng bit bật. Trong bảng băm hoặc mảng chứa trực tiếp `n` khóa, duyệt tất cả khóa thường là `O(n)`.

Bitset **không tự động** hỗ trợ thao tác `rank(x)` (đếm số bit 1 tới vị trí x) hay `select(k)` (tìm vị trí của bit 1 thứ k) trong `O(1)`; những cấu trúc dữ liệu bit nén/có chỉ mục phụ trợ có thể hỗ trợ hiệu quả hơn nhưng cần thêm bộ nhớ và công xây dựng chỉ mục.

## 5. Khi miền dày: tình huống bitset có lợi

### 5.1. Các khóa nguyên nhỏ, liên tiếp và được tra cứu nhiều

Một hệ thống theo dõi ID phòng học từ 0 tới 4095 và cần đánh dấu phòng nào đang sử dụng. Miền `U = 4096` chỉ cần:

```text
4096 / 8 = 512 byte
```

Kể cả chỉ có một phần số phòng đang dùng, 512 byte là chi phí nhỏ để nhận được kiểm tra thành viên và cập nhật nhanh. Nếu có nhiều tập phòng (phòng được phép, phòng đang sửa, phòng đã đặt) và cần giao/hợp liên tục, phép bitwise còn là lợi thế rõ rệt.

### 5.2. Sàng số nguyên tố

Thuật toán sàng Eratosthenes đánh dấu số nguyên trong miền `0..N` là còn khả năng nguyên tố hay đã bị loại. Nếu dùng bitset, mỗi số cần khoảng một bit thay vì một byte hoặc một đối tượng Boolean riêng, tùy cách cài đặt.

Tuy nhiên, độ phức tạp của **thuật toán sàng** không biến thành `O(N/W)` chỉ vì dùng bitset: vẫn phải thực hiện các bước đánh dấu theo các bội số. Bitset giúp tiết kiệm vùng đánh dấu và có thể cải thiện locality, không xóa đi công việc thuật toán.

### 5.3. Tập đỉnh đã thăm trong đồ thị

Với đồ thị có `V` đỉnh được gán mã liên tiếp `0..V-1`, thuật toán BFS/DFS cần một tập `visited` để đánh dấu đỉnh đã gặp. Bitset dùng khoảng `V/8` byte cho trạng thái đã thăm; truy cập đánh dấu theo ID trong `O(1)`.

Dù visited ban đầu rỗng, mảng bit vẫn hữu ích nếu `V` vừa phải và có thể sẽ thăm nhiều đỉnh. Ngược lại, khi đồ thị có tập ID rất lớn nhưng một truy vấn chỉ đi qua một cụm nhỏ, lưu thưa các đỉnh đã gặp có thể hợp lý hơn.

### 5.4. Ma trận kề dưới dạng các bitset

Nếu đồ thị có `V` đỉnh, ta có thể dành cho mỗi đỉnh một bitset dài `V` bit, trong đó bit `v` ở hàng `u` bằng 1 khi có cạnh `u → v`.

- Bộ nhớ: `Θ(V²)` bit cho toàn bộ ma trận bit.
- Kiểm tra cạnh `(u,v)`: `O(1)`.
- Giao các tập láng giềng của hai đỉnh: khoảng `O(V/W)` phép toán từ máy.

Mô hình này có thể hợp lý với **đồ thị dày** có nhiều cạnh hoặc ứng dụng thường xuyên cần phép giao tập láng giềng. Với đồ thị thưa có `E ≪ V²`, danh sách kề lưu `O(V+E)` thông tin (theo mô hình thông thường) thường tiết kiệm hơn đáng kể.

## 6. Khi miền thưa: vì sao bitset thô trở nên bất lợi?

### 6.1. Khoảng giá trị rất rộng, chỉ vài khóa được sử dụng

Giả sử tập mã đơn hàng là:

```text
S = {12, 1_000_000_000, 2_000_000_000}
```

Nếu chọn miền liên tiếp từ 0 tới 2 tỷ, một bitset cần trên **250 triệu byte** chỉ để lưu ba bit 1. Dùng `set` hoặc một mảng sắp xếp chứa đúng ba mã có chi phí nhỏ hơn rất nhiều.

Dù chọn `L = min(S) = 12`, độ rộng miền vẫn gần 2 tỷ, vì hiệu `max(S)-min(S)+1` vẫn cực lớn. **Dịch điểm bắt đầu không giải quyết được những khoảng trống khổng lồ giữa các khóa.**

### 6.2. Bài toán có vài phần tử nhưng thay đổi miền liên tục

Nếu mỗi ngày lại xuất hiện một ID lớn hơn nhiều so với ID cũ, bitset có thể phải mở rộng từ `U` bit lên một phạm vi mới, sao chép dữ liệu cũ và cấp thêm lượng lớn bit 0. Nếu xuất hiện khóa nhỏ hơn `L`, cần **đổi offset của mọi khóa** hoặc thiết kế biểu diễn linh hoạt hơn.

Bảng băm thường chỉ cần thêm khóa mới; kích thước phụ thuộc số khóa thực sự có, không phụ thuộc độ lớn số nguyên làm khóa. Vì vậy bảng băm thường thích hợp với ID rời rạc, khó dự đoán hoặc không tuần tự.

### 6.3. Quét tất cả phần tử đang có

Nếu `U = 10^9` và `n = 100`, việc quét một bitset thô để liệt kê 100 phần tử vẫn phải xem rất nhiều từ 0. Một bảng băm hoặc mảng chứa các khóa hiện có có thể duyệt khoảng `100` khóa.

Tính chất `O(1)` của phép `contains` **không** có nghĩa mọi phép trên bitset đều `O(1)`. Những thao tác liên quan toàn miền như đếm toàn bộ, hợp/giao, tìm bit bật tiếp theo hoặc liệt kê có thể trả giá theo `U`.

## 7. Bitset, hash set, mảng sắp xếp và bitmap nén: chọn thế nào?

Bảng sau dùng `U` là số giá trị có thể có, `n` là số giá trị đang lưu, `W` là số bit trong một từ máy. Các cận của bảng băm là **kỳ vọng/trung bình với giả định thích hợp**, không phải cam kết trường hợp xấu nhất cho mọi dữ liệu.

| Tiêu chí | Bitset thô | Hash set | Mảng khóa sắp xếp | Bitmap nén thích nghi |
|---|---|---|---|---|
| Bộ nhớ | `Θ(U)` bit | `Θ(n)` mục + bucket/metadata | `Θ(n)` khóa | Phụ thuộc phân bố và dạng nén |
| `contains(x)` | `O(1)` với chỉ số trong miền | `O(1)` kỳ vọng; xấu nhất có thể cao | `O(log n)` bằng tìm kiếm nhị phân | Phụ thuộc container/chỉ mục của dạng nén |
| `add(x)` | `O(1)` khi miền cố định | `O(1)` khấu hao kỳ vọng | `O(n)` để giữ thứ tự | Phụ thuộc biểu diễn và chuyển chế độ |
| `discard(x)` | `O(1)` khi miền cố định | `O(1)` kỳ vọng | `O(n)` trường hợp xấu nhất | Phụ thuộc biểu diễn |
| Hợp/giao hai tập | `O(ceil(U/W))` theo từ máy | Duyệt và tra cứu theo số phần tử, kỳ vọng | Có thể gộp hai dãy trong `O(n+m)` | Tùy dạng nén và phân bố |
| Liệt kê phần tử | `O(U/W+n)` | `O(n)` mục dưới giả định duyệt container | `O(n)` theo thứ tự tăng | Tùy dạng nén; có thể hiệu quả với tập thưa |
| Thứ tự tăng | Tự nhiên theo vị trí bit nếu quét từ trái sang phải | Không bảo đảm | Có sẵn | Thường có thể liệt kê theo thứ tự tùy API |
| Miền số nguyên rất rộng, rất thưa | Thường tốn nhiều bộ nhớ | Thường phù hợp | Thường phù hợp nếu ít cập nhật | Có thể phù hợp, cần kiểm chứng |

### 7.1. Bitmap nén: trung gian giữa bitset thô và danh sách khóa

Các họ **compressed bitmap**, chẳng hạn **Roaring bitmap**, tổ chức dữ liệu theo khối và có thể chọn biểu diễn khác nhau cho từng khối: danh sách giá trị ngắn, bitmap đặc, hoặc đoạn liên tiếp (*runs*), tùy phiên bản và cách cài đặt.

Ý tưởng là tránh phải cấp một bit cho **toàn bộ** miền cực lớn khi chỉ một số vùng có dữ liệu, nhưng vẫn tận dụng phép toán bit nhanh ở những vùng đủ dày. Trong những tập có nhiều dải giá trị liên tiếp, biểu diễn các dải có thể tiết kiệm hơn lưu từng khóa.

Không nên kết luận “bitmap nén luôn tốt nhất”: hiệu năng và bộ nhớ phụ thuộc phân bố khóa, thao tác cần dùng, chi phí nén/giải nén, kích thước khối và thư viện cụ thể. Khi cần đánh giá, nên thử với **phân bố dữ liệu thật**.

### 7.2. Trường hợp khóa không phải số nguyên gọn

Với khóa là chuỗi, UUID hoặc đối tượng, bitset cần một bước **mã hóa khóa thành chỉ số nguyên nhỏ**. Nếu gán ID liên tiếp cho từng đối tượng, cần duy trì ánh xạ giữa khóa ngoài và ID đó. Chi phí ánh xạ này có thể lớn hơn chính vùng bit.

Không được lấy `hash(key) mod U` rồi coi một bit bật là bằng chứng chắc chắn rằng **đúng khóa ấy** đã có: hai khóa khác nhau có thể va chạm cùng chỉ số. Cơ chế dùng nhiều hàm băm và chấp nhận *false positive* là ý tưởng của **Bloom filter** (cấu trúc xác suất), khác với bitset tập hợp chính xác đang xét.

## 8. Thời gian truy cập, mở rộng và các bất biến biểu diễn

### 8.1. Bất biến cần duy trì

Với miền cố định `[L,H]` có `U=H-L+1>0`, một bitset chính xác nên thỏa:

```text
len(buffer) = ceil(U / 8) byte
offset(x) = x - L, với L <= x <= H
bit ở offset(x) = 1 khi và chỉ khi x thuộc tập
các bit đệm ngoài U vị trí hợp lệ không được xem là phần tử
nếu có biến count: count = tổng số bit 1 trong miền, 0 <= count <= U
```

Sau `add(x)` thành công, bit của `x` phải bằng 1 và mọi bit khác không đổi. Sau `discard(x)`, bit của `x` bằng 0 và những bit khác không đổi. Nếu cấu trúc duy trì biến đếm phần tử thì **chỉ tăng/giảm khi trạng thái bit thật sự đổi**, không tăng đếm mỗi lần gọi `add`.

### 8.2. Miền tĩnh và miền mở rộng

**Miền tĩnh:** biết trước `L` và `H`; cấp một lần, truy cập trực tiếp. Rất phù hợp để làm tập đỉnh đã thăm, quyền theo ID gọn hoặc bộ lọc mã định sẵn.

**Miền mở rộng:** nếu khóa mới vượt `H`, có thể mở rộng cuối; nếu khóa mới nhỏ hơn `L`, có thể phải dịch toàn bộ bit để đổi ánh xạ. Chi phí mở rộng có thể là `Θ(U/W)` hoặc hơn tùy cách biểu diễn; không được mặc định `add` luôn `O(1)` khi miền không được cố định từ trước.

Cũng cần tránh tràn số khi tính `U = H-L+1` trong ngôn ngữ dùng số nguyên độ rộng cố định và tránh cấp bộ nhớ trước khi kiểm tra khả năng đáp ứng giới hạn hệ thống.

### 8.3. Bitset khác với `bool[]` và mảng byte

Một **mảng boolean** có thể dùng một byte hoặc nhiều hơn cho mỗi phần tử tùy ngôn ngữ/container. Bitset đóng gói **tám giá trị boolean vào một byte** hoặc nhiều bit trong một từ máy. Do vậy:

```text
1.000.000 giá trị:
- Mảng byte:  khoảng 1.000.000 byte (chưa overhead)
- Bitset:     khoảng   125.000 byte (chưa overhead)
```

Chỉ số trên bitset có thêm phép chia/lấy dư, shift/mask; CPU có thể xử lý hiệu quả nhưng ghi vào một bit đôi khi cần đọc–sửa–ghi cả từ chứa nó. Với truy cập đồng thời từ nhiều luồng, **hai bit khác nhau nằm cùng một từ** vẫn có thể tranh chấp; cần cơ chế đồng bộ hoặc atomic phù hợp. Không nên suy ra bitset tự an toàn cho ghi đồng thời chỉ vì các bit logic khác nhau.

## 9. Bốn tình huống thiết kế để ra quyết định

### Tình huống A — Quyền truy cập 2.048 tính năng

Một ứng dụng có 2.048 mã tính năng cố định; mỗi tài khoản được cấp một tập quyền và cần kiểm tra nhanh một quyền, đồng thời kết hợp các nhóm quyền bằng phép OR/AND.

- Miền `U=2048`; bitset một tài khoản dùng `2048/8 = 256` byte.
- `contains` theo ID là `O(1)`; hợp/giao hai nhóm quyền có thể xử lý theo từ máy.
- Nếu mỗi quyền còn phải lưu hạn dùng hoặc mô tả riêng theo tài khoản, cần dữ liệu bổ trợ; bitset chỉ lưu **có/không**.

**Lựa chọn gợi ý:** bitset khi mã tính năng ổn định, gọn và thao tác tập hợp nhiều.

### Tình huống B — Mã đơn hàng trải đến hàng tỷ

Một dịch vụ chỉ cần ghi nhận 500 ID đơn hàng đã xử lý, trong khi ID có thể từ 1 tới nhiều tỷ.

- Bitset thô dùng hàng trăm MB, kể cả với 500 khóa.
- Hash set chỉ cần không gian tỷ lệ với số ID đang có, hỗ trợ tra cứu nhanh kỳ vọng.
- Nếu số ID gần như không đổi, muốn duyệt theo thứ tự tăng, mảng sắp xếp cũng đáng cân nhắc.

**Lựa chọn gợi ý:** hash set hoặc mảng sắp xếp tùy tần suất cập nhật và yêu cầu thứ tự.

### Tình huống C — Nhiều phép giao láng giềng đồ thị

Một đồ thị có 10.000 đỉnh đánh số liên tiếp; thuật toán thường tính số hàng xóm chung của hai đỉnh. Nếu mỗi đỉnh lưu một bitset 10.000 bit:

- Mỗi hàng khoảng `1.250 byte`.
- Toàn bộ 10.000 hàng khoảng `12.500.000 byte ≈ 11,9 MiB`, chưa overhead.
- Hai hàng có thể lấy AND rồi popcount để tìm số hàng xóm chung với khoảng `ceil(10.000/W)` từ máy.

Nếu đồ thị rất thưa và mỗi đỉnh chỉ có vài hàng xóm, danh sách kề theo mảng hoặc cấu trúc nén có thể tiết kiệm bộ nhớ hơn. **Mật độ cạnh** và tần suất phép giao quyết định lựa chọn.

### Tình huống D — Các dải ID gần liên tiếp

Một hệ thống có ID được bật theo các khoảng dài, chẳng hạn 10.000–19.999 và 50.000–59.999, nhưng miền hợp lệ còn rộng hơn rất nhiều.

- Hash set phải lưu từng ID và có overhead cho mỗi mục.
- Bitset thô tốn chỗ cho toàn bộ khoảng trống ngoài hai dải.
- Bitmap nén theo đoạn (*run*) hoặc cấu trúc lưu các khoảng có thể biểu diễn gọn và hỗ trợ một số phép tập hợp hiệu quả.

**Lựa chọn gợi ý:** đánh giá bitmap nén hoặc tập các khoảng; yêu cầu tra cứu/chèn một giá trị giữa khoảng có thể thay đổi hiệu năng.

## 10. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Bitset có `n` phần tử thì dùng `n` bit.” | Bitset thô cần khoảng `U` bit, với `U` là số giá trị **có thể có** trong miền. |
| “Bitset luôn tốt hơn set vì một khóa chỉ cần một bit.” | Miền rộng và thưa khiến bitset cấp rất nhiều bit 0 không dùng đến. |
| “Cứ có rất nhiều phần tử là bitset phù hợp.” | Cần so cả `n` và `U`; hàng triệu phần tử vẫn có thể thưa trong miền cực lớn. |
| “Bitset chỉ chứa được số nguyên không âm.” | Có thể dùng offset `x-L` cho cả miền có số âm, miễn cận đã biết. |
| “Phép tra cứu `O(1)` nên liệt kê phần tử cũng `O(n)`.” | Bitset thô thường phải quét cả vùng bit, chi phí có thành phần `U/W`. |
| “Lấy mã lớn modulo kích thước bitset vẫn là tập hợp chính xác.” | Hai mã có thể va chạm; khi đó một bit không còn đại diện duy nhất cho một mã. |
| “Bitset lưu được tần suất xuất hiện.” | Một bit chỉ ghi **có/không**; muốn lưu số lần cần cấu trúc đếm. |
| “Bù một bitset là đảo vô hạn các bit.” | Phép bù chỉ có nghĩa trên **miền hữu hạn đã xác định**; phải bỏ bit đệm. |
| “Bitset và mảng byte giống nhau về bộ nhớ.” | Bitset đóng gói nhiều giá trị boolean trong một byte hoặc một từ máy. |
| “Bitset luôn an toàn khi nhiều luồng ghi các bit khác nhau.” | Những bit cùng một từ có thể cần thao tác đọc–sửa–ghi có đồng bộ phù hợp. |
| “Bitmap nén luôn rẻ hơn bitset thô.” | Nén có overhead; với miền dày, bitset thô có thể hiệu quả hơn. |

## 11. Câu hỏi tự luyện có gợi ý

**Bài 1 — Đọc mật độ.** Miền số nguyên từ 0 tới 999 có 100 giá trị khác nhau đã xuất hiện. Tính `U`, `n`, `p` và số byte vùng bit tối thiểu khi dùng bitset đóng gói.

*Gợi ý:* `U = 1000`, `n = 100`, `p = 10%`; `ceil(1000/8) = 125` byte.

**Bài 2 — Miền thưa.** Tập `{7, 1.000.000.007}` chỉ có hai khóa. Nếu dùng bitset với `L=7` và `H=1.000.000.007` thì cần khoảng bao nhiêu bộ nhớ? Vì sao đổi `L` thành giá trị nhỏ nhất vẫn chưa giải quyết vấn đề?

*Gợi ý:* `U=1.000.000.001`, cần `ceil(U/8)=125.000.001` byte; khoảng cách giữa hai khóa quá lớn.

**Bài 3 — Cài đặt thao tác.** Với `L=-3`, `H=12`, tính vị trí byte và bit của giá trị `x=5` theo quy tắc byte chứa tám bit, bit thấp nhất đánh số 0.

*Gợi ý:* `offset=5-(-3)=8`, `byte_index=1`, `bit_index=0`.

**Bài 4 — Hợp và giao.** Cho `D={0,...,7}`, `A={0,2,4,6}` và `B={1,2,3,6}`. Liệt kê `A∪B`, `A∩B` và `A\\B`.

*Gợi ý:* Hợp là `{0,1,2,3,4,6}`; giao là `{2,6}`; hiệu là `{0,4}`. Có thể tìm bằng OR/AND/AND-NOT trên hai byte bit.

**Bài 5 — Tính bộ nhớ.** Miền `U=8.000.000` chứa `n=5.000` mã. Bitset thô cần bao nhiêu byte? Nếu mô hình lưu thưa giả định trung bình 24 byte cho một khóa, phương án nào nhỏ hơn **theo các giả định này**?

*Gợi ý:* Bitset cần `1.000.000` byte; mô hình lưu thưa cần `5.000×24=120.000` byte. Không dùng hằng số 24 này làm kích thước của mọi hash set.

**Bài 6 — Độ phức tạp.** Hai tập có cùng miền `U=1.000.000` nhưng mỗi tập chỉ chứa 20 phần tử. So sánh thời gian giao của bitset thô theo từ máy `W=64` với giải pháp duyệt tập nhỏ và tra cứu ở hash set.

*Gợi ý:* Bitset cần xử lý khoảng `ceil(1.000.000/64)=15.625` từ; hash set có thể kiểm tra khoảng 20 khóa với chi phí kỳ vọng hằng số mỗi lần. Hệ số hằng thực tế tùy môi trường.

**Bài 7 — Bất biến.** Một phương thức `add(x)` của bitset tăng `count` mỗi lần gọi, kể cả nếu bit của `x` đã bằng 1. Sai ở đâu?

*Gợi ý:* `count` phải bằng số bit bật, tức số khóa **khác nhau**, nên chỉ tăng khi bit chuyển từ 0 sang 1.

**Bài 8 — Miền mở rộng.** Bitset lưu miền `[100,199]`, sau đó nhận khóa `x=-10^9`. Điều gì xảy ra nếu cố giữ biểu diễn miền nguyên liên tiếp? Khi nào nên chuyển sang hash set hoặc bitmap nén?

*Gợi ý:* Muốn chứa cả khóa mới phải mở rộng và thay offset, có thể tăng bộ nhớ rất lớn; nếu chỉ có ít khóa rời rạc nên xem cấu trúc lưu thưa.

**Bài 9 — Đồ thị.** Với `V=100.000` đỉnh nhưng chỉ `E=150.000` cạnh, tại sao ma trận kề bitset `V×V` có thể không hợp lý, dù tra cứu cạnh rất nhanh?

*Gợi ý:* Ma trận cần khoảng `V²/8 ≈ 1,25` tỷ byte vùng bit, trong khi danh sách kề lưu lượng thông tin theo `V+E` (còn tùy biểu diễn và đồ thị vô hướng/hữu hướng).

**Bài 10 — Chọn biểu diễn.** Một tập ID nằm chủ yếu trong hàng trăm đoạn số nguyên liên tiếp nhưng tổng miền có hàng tỷ giá trị. Hãy đề xuất hai cách lưu và nêu phép thao tác sẽ giúp phân biệt.

*Gợi ý:* Bitmap nén theo runs hoặc tập các khoảng; so sánh tra cứu thành viên, hợp/giao khoảng và tần suất chèn/xóa các giá trị giữa đoạn với dữ liệu thực tế.

---

**Điểm cần nắm:** Bitset thô tốn khoảng **`U/8` byte** để biểu diễn một tập trong miền `U` giá trị, bất kể hiện có `n` phần tử. Khi miền gọn và tập đủ dày hoặc thường xuyên cần các phép **OR/AND/XOR**, bitset có thể rất hiệu quả về bộ nhớ và CPU. Khi miền trải rộng và các giá trị hiện diện thưa, **hash set, mảng sắp xếp hoặc bitmap nén** thường phù hợp hơn. Muốn quyết định đúng, hãy tính `U`, `n`, mật độ `n/U` và chi phí của **những thao tác thực sự cần dùng**.
