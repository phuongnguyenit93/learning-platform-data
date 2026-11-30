# Nén danh sách số tăng dần và biểu diễn Elias–Fano

Một danh sách số nguyên đã được sắp xếp có thể lưu gọn hơn nhiều so với việc dành cùng một số bit cho mọi phần tử. Khi các số nằm trong một miền lớn nhưng số phần tử tương đối ít, khoảng cách giữa các giá trị thường mang nhiều thông tin hơn chính giá trị tuyệt đối. **Elias–Fano** khai thác tính đơn điệu đó bằng cách tách mỗi số thành phần thấp có độ rộng cố định và phần cao được mã hóa bằng một bitvector unary.

Giả sử ta lưu n số nguyên phân biệt theo thứ tự tăng dần trong miền [0, U). Thay vì lưu n số với khoảng log₂U bit mỗi số, Elias–Fano chọn l bit thấp cho mỗi số và gom phần cao thành một bitvector có n bit 1 cùng một số bit 0. Với lựa chọn l xấp xỉ log₂(U/n), biểu diễn cần khoảng n log₂(U/n) + O(n) bit. Đây là lợi thế lớn khi dãy thưa trong miền khóa.

Bài thuộc chương **Biểu diễn gọn** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; đồng thời học bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này tập trung vào **nén danh sách số tăng dần và biểu diễn Elias–Fano**, từ cách chia low/high, unary bitvector, phép select để khôi phục phần cao, tới truy vấn rank/select và chi phí lưu trữ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao danh sách số nguyên tăng dần có thể nén tốt hơn mảng số nguyên thông thường.
2. Phân biệt miền giá trị U với số phần tử n.
3. Chia mỗi số thành phần thấp và phần cao theo l bit.
4. Mã hóa dãy phần cao bằng unary bitvector.
5. Dùng select₁ để khôi phục phần cao của phần tử thứ i.
6. Tính số bit cần dùng và chọn l phù hợp.
7. Cài đặt một encoder/decoder Elias–Fano tham khảo.
8. Giải thích random access, lower_bound, rank và truy vấn khoảng.
9. Mở rộng từ dãy tăng nghiêm ngặt sang dãy không giảm có phần tử trùng.
10. So sánh Elias–Fano với fixed-width packing, delta coding, varint và bitset.
11. Nhận diện overhead của select support và layout thực tế.
12. Chọn Elias–Fano khi dữ liệu lớn, thưa và cần truy cập theo thứ tự.

## 2. Vì sao dãy tăng dần dễ nén?

Xét danh sách:

```text
3, 5, 8, 9, 15, 18, 21, 24
```

Nếu biết các số đã tăng dần, ta biết mỗi giá trị sau không nhỏ hơn giá trị trước. Dãy có thể được mô tả bằng giá trị đầu và các khoảng cách:

```text
Giá trị:   3, 5, 8, 9, 15, 18, 21, 24
Khoảng:    3, 2, 3, 1,  6,  3,  3,  3
```

Các khoảng cách thường nhỏ hơn miền giá trị U. Ta có thể mã hóa chúng bằng số bit thay đổi theo độ lớn. Elias–Fano đi theo hướng khác: nó tách từng giá trị thành low/high, sau đó mã hóa phần high theo thứ tự đơn điệu. Cách này hỗ trợ truy cập phần tử theo chỉ số mà không phải giải mã tuần tự toàn bộ dãy như một số dạng delta coding.

## 3. Mô hình dữ liệu và ký hiệu

Ta bắt đầu với dãy số nguyên phân biệt, tăng nghiêm ngặt:

\[
0\le x_0 < x_1 < \cdots < x_{n-1}<U.
\]

Trong đó:

- n là số phần tử.
- U là cận trên loại trừ của miền giá trị; giá trị hợp lệ nằm trong [0,U).
- l là số bit dành cho phần thấp.
- L=2^l là kích thước mỗi bucket của phần cao.

Ví dụ, nếu U=32 thì các giá trị hợp lệ từ 0 tới 31. Nếu n=8, dãy có 8 giá trị phân biệt trong miền 32 phần tử.

Điều kiện tăng nghiêm ngặt bảo đảm n≤U. Phần sau sẽ trình bày cách chuyển dãy không giảm có phần tử trùng về dạng này.

## 4. Chọn số bit thấp l

Elias–Fano chọn:

\[
l=\left\lfloor\log_2\frac{U}{n}\right\rfloor
\]

với n>0. Trong cài đặt số nguyên, có thể tính bằng:

```python
low_bits = (universe // count).bit_length() - 1
```

Nếu U/n nhỏ hơn 2, l có thể bằng 0; khi đó không lưu low bits. Với dãy rỗng n=0, xử lý riêng vì không thể chia U cho n.

Vì l là số bit thấp, mỗi phần tử dùng đúng l bit cho low. Lựa chọn này cân bằng hai phần:

- l quá lớn làm mảng low chiếm nhiều bit.
- l quá nhỏ làm phần high có nhiều bucket, nên unary bitvector dài hơn.

Khi l=floor(log₂(U/n)), ta có xấp xỉ n≤U/2^l<2n. Vì vậy số bucket của high là O(n), giúp tổng số bit đạt n log₂(U/n)+O(n).

## 5. Tách một số thành low và high

Với mỗi giá trị xᵢ, đặt:

\[
low_i=x_i\bmod 2^l
\]

\[
high_i=\left\lfloor\frac{x_i}{2^l}\right\rfloor
\]

Tương đương với phép bit:

```python
low = x & ((1 << low_bits) - 1)
high = x >> low_bits
```

Ta có thể khôi phục giá trị ban đầu bằng:

\[
x_i=high_i\cdot 2^l+low_i.
\]

Vì l giống nhau cho mọi phần tử, toàn bộ low parts có thể được pack liên tiếp thành một mảng bit với đúng n·l bit, không cần một word đầy đủ cho từng số.

## 6. Ví dụ tách low/high

Với U=32, n=8:

\[
l=\lfloor\log_2(32/8)\rfloor=2.
\]

Do đó L=4. Mỗi số có 2 bit thấp; phần còn lại là high:

| i | xᵢ | Nhị phân 5 bit | highᵢ | lowᵢ |
|---:|---:|---|---:|---:|
| 0 | 3 | 00011 | 0 | 3 |
| 1 | 5 | 00101 | 1 | 1 |
| 2 | 8 | 01000 | 2 | 0 |
| 3 | 9 | 01001 | 2 | 1 |
| 4 | 15 | 01111 | 3 | 3 |
| 5 | 18 | 10010 | 4 | 2 |
| 6 | 21 | 10101 | 5 | 1 |
| 7 | 24 | 11000 | 6 | 0 |

Mảng low là:

```text
low = [3, 1, 0, 1, 3, 2, 1, 0]
```

Mảng high là:

```text
high = [0, 1, 2, 2, 3, 4, 5, 6]
```

High vẫn tăng không giảm. Elias–Fano tận dụng tính chất này để mã hóa high bằng unary bitvector.

## 7. Unary encoding cho phần high

Unary biểu diễn số nguyên q bằng q bit 0 theo sau một bit 1:

```text
0 -> 1
1 -> 01
2 -> 001
3 -> 0001
4 -> 00001
```

Nếu ghép riêng unary code của từng highᵢ, ta sẽ có một dãy bit dài bằng tổng highᵢ+n, có thể rất lớn. Elias–Fano không ghép các mã unary độc lập theo cách đó. Nó đặt các bit 1 vào một bitvector chung, tại vị trí:

\[
p_i=high_i+i.
\]

Chỉ số i tạo khoảng cách giữa các bit 1, bảo đảm thứ tự và mã hóa các giá trị high.

## 8. Xây dựng high bitvector

Đặt B là số bucket của phần high:

\[
B=\left\lceil\frac{U}{2^l}\right\rceil.
\]

Mỗi highᵢ nằm trong [0,B). Tạo bitvector H có độ dài:

\[
|H|=n+B.
\]

Đặt bit 1 tại vị trí pᵢ=highᵢ+i, dùng chỉ số bắt đầu từ 0. Các vị trí còn lại là bit 0.

Với ví dụ high=[0,1,2,2,3,4,5,6], n=8, U=32, l=2:

\[
B=32/4=8,\qquad |H|=8+8=16.
\]

Các vị trí bit 1 là:

```text
i:       0  1  2  3  4  5  6  7
highᵢ:   0  1  2  2  3  4  5  6
pᵢ:      0  2  4  5  7  9 11 13

H index: 0 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15
H bit:   1 0 1 0 1 1 0 1 0 1  0  1  0  1  0  0
```

Bitvector H có đúng n bit 1. Các bit 0 biểu diễn khoảng cách giữa những giá trị high liên tiếp.

## 9. Khôi phục high bằng select₁

select₁(i) trả về vị trí của bit 1 thứ i trong H, với i bắt đầu từ 0. Vì bit 1 thứ i được đặt tại:

\[
p_i=high_i+i,
\]

ta suy ra:

\[
high_i=select_1(H,i)-i.
\]

Đây là bước then chốt giúp khôi phục phần high mà không phải giải mã từ đầu. Nếu bitvector có hỗ trợ select₁ hiệu quả, ta truy cập được highᵢ theo chỉ số.

Với ví dụ:

| i | select₁(H,i) | highᵢ = select₁(H,i)-i |
|---:|---:|---:|
| 0 | 0 | 0 |
| 1 | 2 | 1 |
| 2 | 4 | 2 |
| 3 | 5 | 2 |
| 4 | 7 | 3 |
| 5 | 9 | 4 |
| 6 | 11 | 5 |
| 7 | 13 | 6 |

Khi đã có highᵢ và lowᵢ, ta ghép lại để lấy xᵢ.

## 10. Công thức giải mã đầy đủ

Phần tử ở chỉ số i được giải mã như sau:

\[
x_i=(select_1(H,i)-i)\cdot 2^l+low_i.
\]

Quy trình:

1. Kiểm tra 0≤i<n.
2. Đọc lowᵢ từ mảng bit đã pack.
3. Tính highᵢ bằng select₁(H,i)-i.
4. Ghép highᵢ và lowᵢ.

Nếu select₁ và truy cập packed low đều có hỗ trợ phù hợp, random access có thể đạt O(1) trên mô hình word-RAM với word đủ chứa chỉ số/giá trị. Nếu select support chỉ là scan tuyến tính, thời gian thực tế sẽ cao hơn; không thể bỏ qua chi phí của cấu trúc phụ trợ.

## 11. Phân tích số bit

Low parts dùng chính xác:

\[
S_{low}=n\cdot l\text{ bits}.
\]

High bitvector dùng:

\[
S_{high}=n+\left\lceil\frac{U}{2^l}\right\rceil\text{ bits}.
\]

Tổng cốt lõi:

\[
S=n\cdot l+n+\left\lceil\frac{U}{2^l}\right\rceil.
\]

Với l=floor(log₂(U/n)), ta có U/2^l<2n, nên:

\[
S\le n\log_2(U/n)+3n+O(1).
\]

Vì vậy, Elias–Fano dùng:

\[
S=n\log_2(U/n)+O(n)\text{ bits}.
\]

Đây là số bit của low array và high bitvector, chưa tính select index, header, căn chỉnh bộ nhớ hoặc metadata của implementation thực tế.

## 12. So sánh với fixed-width packing

Nếu lưu mỗi xᵢ bằng đủ w=ceil(log₂U) bit, tổng là:

\[
S_{fixed}=n\lceil\log_2 U\rceil.
\]

Elias–Fano dùng gần:

\[
n\log_2(U/n)+O(n).
\]

Khi U lớn hơn n nhiều lần, log₂(U/n) nhỏ hơn log₂U. Ví dụ U=2³² và n=2²⁰:

- Fixed-width cần khoảng 32 bit/phần tử.
- Elias–Fano có l xấp xỉ 12 bit thấp/phần tử, cộng khoảng 2–3 bit high amortized.

Phần tiết kiệm phụ thuộc mật độ dãy và overhead select support. Với dãy dày, Elias–Fano có thể không hơn đáng kể so với fixed-width packing.

## 13. Ví dụ tính dung lượng cụ thể

Với dãy:

```text
[3, 5, 8, 9, 15, 18, 21, 24]
```

Ta có U=32, n=8, l=2:

| Thành phần | Số bit |
|---|---:|
| Low: 8 × 2 | 16 |
| High bitvector: n + B = 8 + 8 | 16 |
| Tổng cốt lõi Elias–Fano | 32 |
| Fixed-width: 8 × 5 | 40 |

Ở ví dụ nhỏ này, biểu diễn cốt lõi tiết kiệm 8 bit, tức 20%, trước khi tính select index và overhead lưu trữ. Với dữ liệu lớn, metadata cố định được amortize trên nhiều phần tử nên so sánh thường có ý nghĩa hơn.

## 14. Truy cập ngẫu nhiên theo chỉ số

Elias–Fano được thiết kế để truy cập xᵢ theo chỉ số i:

- Low part lấy từ packed array.
- High part lấy từ select₁ trên H.
- Ghép hai phần để thu lại xᵢ.

Nếu có select₁ hỗ trợ O(1), truy cập phần tử là O(1). Một số implementation dùng select sampling hoặc cấu trúc rank/select hai tầng để đạt thời gian hằng số với overhead nhỏ.

Nếu chỉ có bitvector thô, tìm bit 1 thứ i bằng cách quét từ đầu sẽ tốn O(|H|) trong trường hợp xấu. Vì vậy, độ phức tạp O(1) của Elias–Fano cần tính cả select support, không chỉ công thức tách low/high.

## 15. lower_bound và predecessor

Vì dãy được lưu theo thứ tự tăng, ta có thể tìm vị trí đầu tiên có giá trị ≥q bằng binary search trên thao tác access:

```text
LOWER_BOUND(q):
    left = 0
    right = n
    while left < right:
        mid = floor((left + right) / 2)
        if ACCESS(mid) < q:
            left = mid + 1
        else:
            right = mid
    return left
```

Nếu access là O(1), lower_bound là O(log n). Vị trí trả về cũng là số phần tử nhỏ hơn q, tức rank(q) theo quy ước đếm xᵢ<q.

Predecessor của q là phần tử lớn nhất nhỏ hơn q, nếu tồn tại; lấy ACCESS(rank(q)-1). Successor là phần tử nhỏ nhất lớn hơn hoặc bằng q, nếu rank(q)<n.

## 16. Truy vấn khoảng

Số phần tử thuộc khoảng nửa mở [a,b) là:

\[
count([a,b))=rank(b)-rank(a).
\]

Trong đó rank(q) là số phần tử nhỏ hơn q. Nếu rank được tính bằng binary search trên access O(1), truy vấn đếm khoảng tốn O(log n).

Để liệt kê tất cả phần tử trong khoảng:

1. Tính i=rank(a).
2. Đọc lần lượt xᵢ, xᵢ₊₁,... cho tới khi xⱼ≥b hoặc hết dãy.

Thời gian là O(log n+k), với k là số phần tử kết quả, nếu mỗi access O(1).

## 17. Dãy có phần tử trùng

Mô hình cơ bản yêu cầu tăng nghiêm ngặt. Nếu dãy không giảm và có phần tử trùng, có thể biến đổi:

\[
y_i=x_i+i.
\]

Vì xᵢ≤xᵢ₊₁ nên:

\[
y_{i+1}=x_{i+1}+i+1>x_i+i=y_i.
\]

Do đó y là dãy tăng nghiêm ngặt. Nếu xᵢ nằm trong [0,U), thì yᵢ nằm trong [0,U+n), nên có thể mã hóa y bằng Elias–Fano với universe U'=U+n. Khi đọc lại, lấy xᵢ=yᵢ-i.

Ví dụ:

```text
x = [4, 4, 7, 7, 7]
i = [0, 1, 2, 3, 4]
y = [4, 5, 9, 10, 11]

Giải mã:
xᵢ = yᵢ - i
```

Biến đổi này giữ nguyên thứ tự và số lần xuất hiện. Tuy nhiên universe lớn hơn, nên chi phí nén có thể tăng nhẹ.

## 18. Cài đặt Python tham khảo

Đoạn code sau lưu low parts trong bytearray đã pack và high bitvector trong một số nguyên Python. Nó minh họa chính xác phép mã hóa/giải mã và kiểm tra đầu vào. Hàm select₁ dùng phép xóa bit 1 thấp nhất lặp lại nên có thời gian O(i) cho lần truy cập thứ i; đây là implementation giáo dục, chưa có select index O(1) như một thư viện succinct chuyên dụng.

```python
class EliasFano:
    """Reference Elias-Fano encoder for strictly increasing integers.

    Universe is exclusive: every value must satisfy 0 <= x < universe.
    The high bitvector is represented by bit positions in a Python int.
    """

    def __init__(self, values, universe):
        if (not isinstance(universe, int)
                or isinstance(universe, bool)
                or universe < 0):
            raise ValueError("universe must be a non-negative integer")

        data = list(values)
        for value in data:
            if not isinstance(value, int) or isinstance(value, bool):
                raise TypeError("all values must be integers")
            if not 0 <= value < universe:
                raise ValueError("value is outside the universe")

        if any(data[i - 1] >= data[i] for i in range(1, len(data))):
            raise ValueError("values must be strictly increasing")

        self.n = len(data)
        self.universe = universe

        if self.n == 0:
            self.low_bits = 0
            self.low_mask = 0
            self.low = bytearray()
            self.bucket_count = 0
            self.high_length = 0
            self.high_bits = 0
            return

        if universe < self.n:
            raise ValueError("strict sequence requires universe >= count")

        self.low_bits = (universe // self.n).bit_length() - 1
        self.low_mask = (1 << self.low_bits) - 1
        self.low = bytearray(
            (self.n * self.low_bits + 7) // 8
        )

        bucket_width = 1 << self.low_bits
        self.bucket_count = (
            universe + bucket_width - 1
        ) // bucket_width
        self.high_length = self.n + self.bucket_count
        self.high_bits = 0

        for index, value in enumerate(data):
            low_value = value & self.low_mask
            high_value = value >> self.low_bits
            self._write_low(index, low_value)
            unary_position = high_value + index
            self.high_bits |= 1 << unary_position

    def _write_low(self, index, value):
        width = self.low_bits
        if width == 0:
            return

        bit_position = index * width
        byte_index = bit_position // 8
        shift = bit_position % 8
        byte_count = (shift + width + 7) // 8

        chunk = int.from_bytes(
            self.low[byte_index:byte_index + byte_count],
            "little",
        )
        chunk |= value << shift
        self.low[byte_index:byte_index + byte_count] = chunk.to_bytes(
            byte_count, "little"
        )

    def _read_low(self, index):
        width = self.low_bits
        if width == 0:
            return 0

        bit_position = index * width
        byte_index = bit_position // 8
        shift = bit_position % 8
        byte_count = (shift + width + 7) // 8
        chunk = int.from_bytes(
            self.low[byte_index:byte_index + byte_count],
            "little",
        )
        return (chunk >> shift) & self.low_mask

    def select1(self, index):
        if not isinstance(index, int) or isinstance(index, bool):
            raise TypeError("select index must be an integer")
        if not 0 <= index < self.n:
            raise IndexError("select index out of range")

        remaining = self.high_bits
        for _ in range(index):
            remaining &= remaining - 1

        if remaining == 0:
            raise ValueError("corrupt high bitvector")
        return (remaining & -remaining).bit_length() - 1

    def access(self, index):
        if not isinstance(index, int) or isinstance(index, bool):
            raise TypeError("index must be an integer")
        if not 0 <= index < self.n:
            raise IndexError("index out of range")

        high_value = self.select1(index) - index
        low_value = self._read_low(index)
        return (high_value << self.low_bits) | low_value

    def to_list(self):
        return [self.access(i) for i in range(self.n)]

    @property
    def core_bits(self):
        return self.n * self.low_bits + self.high_length


values = [3, 5, 8, 9, 15, 18, 21, 24]
encoded = EliasFano(values, universe=32)

print(encoded.low_bits)
# 2
print(encoded.to_list())
# [3, 5, 8, 9, 15, 18, 21, 24]
print(encoded.core_bits)
# 32
```

Lớp trên giữ high bitvector trong Python integer để minh họa vị trí bit. Python integer có header và limb riêng; vì vậy không thể lấy core_bits chia 8 rồi coi đó là chính xác số byte RSS của object. Một implementation sản xuất thường dùng mảng word/byte cho H và một select structure chuyên dụng.

Vòng lặp trong select1 thực hiện i lần xóa bit 1 thấp nhất. Nếu xem mỗi phép toán trên bitvector là một bước, chi phí là O(i) bước; với Python integer độ dài tùy ý, mỗi phép AND/trừ còn phụ thuộc số limb của số nguyên. Vì thế đây là code tham khảo để hiểu encoding và round-trip, không phải implementation đạt giới hạn truy cập O(1).

## 19. Cài đặt lower_bound trên access

Khi có access theo chỉ số, binary search có thể viết độc lập với cách lưu:

```python
def lower_bound(encoded, query):
    left = 0
    right = encoded.n

    while left < right:
        middle = (left + right) // 2
        if encoded.access(middle) < query:
            left = middle + 1
        else:
            right = middle
    return left


def rank(encoded, query):
    return lower_bound(encoded, query)


def contains(encoded, query):
    index = lower_bound(encoded, query)
    return (
        index < encoded.n
        and encoded.access(index) == query
    )
```

Với implementation tham khảo ở trên, mỗi access có chi phí select₁ O(i), nên binary search không đạt O(log n) thực tế. Khi thay select₁ bằng cấu trúc hỗ trợ O(1), các hàm lower_bound/rank/contains có thời gian O(log n).

## 20. Dùng select support để tăng tốc

High bitvector có n bit 1 và O(n) bit tổng cộng với lựa chọn l phù hợp. Có thể bổ sung cấu trúc select bằng cách:

- Chia các lần xuất hiện bit 1 thành block.
- Lưu vị trí bit 1 đầu tiên của mỗi block.
- Quét trong block để tìm bit 1 thứ cần thiết.
- Với block quá thưa hoặc quá dày, dùng một cấp chỉ mục phụ.

Một select structure succinct có thể hỗ trợ select₁ O(1) với overhead tiệm cận nhỏ so với bitvector. Cấu trúc cụ thể phụ thuộc word size, block size và mô hình tính toán; không nên coi một danh sách Python chứa mọi vị trí 1 là succinct vì nó dùng O(n log |H|) bit hoặc hơn.

## 21. Elias–Fano so với delta coding

Delta coding lưu khoảng cách giữa các giá trị liên tiếp:

\[
d_0=x_0,\qquad d_i=x_i-x_{i-1}.
\]

| Tiêu chí | Elias–Fano | Delta coding |
|---|---|---|
| Thông tin chính | Low/high của giá trị tuyệt đối | Khoảng cách liên tiếp |
| Random access | Có thể O(1) với select support | Thường phải giải mã từ checkpoint |
| Tuần tự decode | Đơn giản | Thường rất hiệu quả |
| Phụ thuộc phân bố | Miền U và mật độ n/U | Độ lớn của gap |
| Truy vấn thứ tự | Hỗ trợ access/rank qua binary search | Cần checkpoint hoặc index |

Nếu gap rất nhỏ và cần đọc tuần tự, delta hoặc variable-byte coding có thể gọn và đơn giản hơn. Nếu cần random access, successor hoặc rank trên dãy lớn, Elias–Fano thường hấp dẫn hơn.

## 22. Elias–Fano so với varint và fixed-width

| Biểu diễn | Kích thước | Truy cập | Điểm mạnh |
|---|---|---|---|
| Fixed-width | n·ceil(log₂U) bit | O(1) | Đơn giản, dễ vectorize |
| Varint | Thay đổi theo từng số | Có thể phải quét byte | Dễ serialize, phù hợp số nhỏ |
| Delta + varint | Phụ thuộc gap | Thường tuần tự | Nén tốt khi gap nhỏ |
| Elias–Fano | n log₂(U/n)+O(n) bit | O(1) với select support | Nén dãy tăng và giữ random access |
| Dense bitset | U bit | Membership O(1) | Tốt khi miền nhỏ/dữ liệu dày |

Không có một encoding tốt nhất cho mọi phân bố. Hãy đo mật độ, gap, tần suất truy vấn và chi phí giải mã trên workload thật.

## 23. Khi nào Elias–Fano phù hợp?

Elias–Fano phù hợp khi:

- Dãy số nguyên đã được sắp xếp tăng dần.
- Miền giá trị U lớn hơn số phần tử n đáng kể.
- Cần lưu posting list của inverted index.
- Cần truy vấn phần tử theo thứ tự, successor hoặc rank.
- Muốn giảm RAM mà vẫn truy cập trực tiếp theo index.

Ví dụ ứng dụng:

**Search engine:** danh sách document ID cho một term thường tăng dần. Elias–Fano có thể nén posting list và hỗ trợ nhảy tới vùng ID cần tìm.

**Đồ thị sparse:** neighbor ID của mỗi vertex có thể được lưu thành dãy tăng. Elias–Fano có thể giảm bộ nhớ cho adjacency list khi ID nằm trong miền lớn.

**Event index:** timestamp hoặc sequence number đã chuẩn hóa tăng dần có thể được lưu gọn, nhất là khi số sự kiện thưa trong một khoảng rộng.

## 24. Khi nào không nên dùng?

Không nên mặc định chọn Elias–Fano khi:

- Dữ liệu không có thứ tự và cần insert/delete tùy ý thường xuyên.
- Miền U nhỏ và dày; bitset có thể đơn giản hơn.
- Chỉ cần đọc tuần tự một lần; delta/varint có thể rẻ hơn.
- Cần update tại chỗ với độ trễ thấp; Elias–Fano thường được xây như biểu diễn tĩnh hoặc immutable block.
- Select support và metadata chiếm tỷ lệ lớn so với dữ liệu.
- Giá trị không thể biểu diễn trong một universe chung hoặc dãy không được chuẩn hóa.

Một lựa chọn thực tế là gom dữ liệu thành block tăng dần, nén từng block bằng Elias–Fano và xây index cấp cao cho các block. Cách này cho phép append block mới mà không phải rebuild toàn bộ dãy cũ.

## 25. Cập nhật và cấu trúc động

Elias–Fano cơ bản là biểu diễn tĩnh: thay một phần tử có thể làm thay đổi low packing, high bitvector và vị trí các bit 1 phía sau. Chèn hoặc xóa ở giữa thường cần xây lại phần đáng kể của encoding.

Các chiến lược cho workload có cập nhật:

1. Giữ một block Elias–Fano bất biến cho dữ liệu cũ.
2. Ghi phần cập nhật mới vào buffer nhỏ có thể sửa.
3. Khi buffer đạt ngưỡng, merge hai dãy đã sắp xếp và encode thành block mới.
4. Thay root/index của block sau khi build hoàn tất.
5. Giữ block cũ nếu snapshot còn tham chiếu.

Cách này kết hợp nén tốt cho dữ liệu nền với cập nhật linh hoạt ở vùng mới. Chi phí merge phụ thuộc kích thước block và tần suất flush.

## 26. Offset và miền số nguyên tổng quát

Elias–Fano trong bài dùng số không âm. Nếu khóa có thể âm nhưng nằm trong một khoảng [A,B], chuyển offset:

\[
y_i=x_i-A.
\]

Khi đó yᵢ nằm trong [0,U), với U=B-A+1 nếu B là cận trên bao gồm. Sau giải mã:

\[
x_i=y_i+A.
\]

Nếu giá trị là timestamp lớn, có thể trừ timestamp gốc hoặc epoch gần nhất để giảm universe. Offset không đổi thứ tự, nhưng cần lưu A và đảm bảo phép trừ/cộng không tràn kiểu số.

## 27. Các trường hợp biên

| Trường hợp | Xử lý |
|---|---|
| Dãy rỗng | Lưu n=0, không tính log(U/n) |
| Một phần tử | l có thể gần log₂U; high vector vẫn rất ngắn |
| U=n | l=0, high bitvector chiếm khoảng 2n bit |
| Giá trị bằng U | Không hợp lệ vì U là cận trên loại trừ |
| Giá trị âm | Dùng offset hoặc encoding riêng |
| Dãy giảm hoặc không được sắp xếp | Sắp xếp trước hoặc chọn cấu trúc khác |
| Phần tử trùng | Dùng biến đổi yᵢ=xᵢ+i hoặc lưu multiplicity |
| Universe rất lớn | Kiểm tra kiểu số, độ rộng word và chi phí select |

## 28. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách đúng |
|---|---|---|
| Nhầm U là số phần tử | Chọn l và tính bit sai | U là cận miền; n là số giá trị |
| Dùng log₂(U/n) mà không xử lý n=0 | Chia cho 0 | Xử lý dãy rỗng riêng |
| Dùng l không nguyên | Packing không xác định | Chọn số bit nguyên không âm |
| Quên dùng highᵢ+i | Bit 1 không mã hóa thứ tự đúng | Đặt bit 1 tại highᵢ+i |
| Quên trừ i khi giải mã high | Khôi phục giá trị quá lớn | highᵢ=select₁(i)-i |
| Dùng select scan nhưng tuyên bố O(1) | Phân tích hiệu năng sai | Tính chi phí select support |
| Không pack low bits | Tốn word cho mỗi low value | Pack đúng n·l bit |
| Bỏ qua bit cuối trong high vector | Truy cập bit ngoài miền | Dùng độ dài n+ceil(U/2^l) |
| Không kiểm tra dãy tăng | Công thức và select không còn hợp lệ | Validate hoặc chuẩn hóa đầu vào |
| Xử lý duplicate như strict sequence | Mất số lần xuất hiện | Biến đổi xᵢ+i hoặc lưu multiplicity |
| Coi core bits là RSS | Ước lượng RAM quá thấp | Tính header, select index và allocator |
| Dùng Elias–Fano cho dữ liệu dày | Nén không hiệu quả | So sánh bitset/fixed-width |

## 29. Bài tập vận dụng

**Bài 1 — Universe.** Với dãy 10 phần tử phân biệt trong [0,1000), U và n là bao nhiêu?

**Gợi ý:** U=1000, n=10; l=floor(log₂100).

**Bài 2 — Chọn l.** Với U=64, n=8, chọn l bằng bao nhiêu?

**Gợi ý:** floor(log₂8)=3.

**Bài 3 — Tách low/high.** Với l=2 và x=19, low và high bằng bao nhiêu?

**Gợi ý:** low=3, high=4.

**Bài 4 — Vị trí unary.** Nếu highᵢ=5 và i=7, bit 1 được đặt ở vị trí nào?

**Gợi ý:** pᵢ=5+7=12.

**Bài 5 — Giải mã high.** Nếu select₁(H,i)=15 và i=6, highᵢ là bao nhiêu?

**Gợi ý:** 15-6=9.

**Bài 6 — Khôi phục x.** Với l=3, high=4 và low=5, x bằng bao nhiêu?

**Gợi ý:** 4·8+5=37.

**Bài 7 — Bit budget.** Low array cần bao nhiêu bit nếu n=100 và l=6?

**Gợi ý:** 600 bit.

**Bài 8 — High length.** Với n=100, U=10.000, l=6, high vector dài bao nhiêu bit?

**Gợi ý:** B=ceil(10.000/64)=157; H dài 257 bit.

**Bài 9 — Duplicate transform.** Chuyển [2,2,5,5] thành dãy tăng nghiêm ngặt yᵢ=xᵢ+i.

**Gợi ý:** [2,3,7,8].

**Bài 10 — Rank.** Nếu lower_bound(q) trả về 12, rank(q) có ý nghĩa gì?

**Gợi ý:** Có đúng 12 phần tử nhỏ hơn q.

**Bài 11 — Chọn encoding.** Một posting list tăng dần cần random access và successor. Vì sao Elias–Fano có thể phù hợp hơn delta-only?

**Gợi ý:** Select support cho phép truy cập phần tử theo index mà không phải giải mã tuần tự từ đầu.

**Bài 12 — Select support.** Vì sao high bitvector thô chưa đủ để đảm bảo access O(1)?

**Gợi ý:** Cần cấu trúc select₁ hiệu quả; scan bitvector có thể tốn tuyến tính.

## 30. Checklist triển khai Elias–Fano

Trước khi lưu dãy bằng Elias–Fano, hãy kiểm tra:

1. **Ordering:** dãy tăng nghiêm ngặt hay không giảm?
2. **Universe:** U là cận trên loại trừ và mọi xᵢ thuộc [0,U)?
3. **Count:** n có được xác định đúng?
4. **Empty input:** n=0 có được xử lý riêng?
5. **Low width:** l có dùng floor(log₂(U/n)) và giới hạn không âm?
6. **Low packing:** low parts có chiếm đúng n·l bit?
7. **High buckets:** B=ceil(U/2^l) có đúng?
8. **Unary positions:** bit 1 thứ i có ở highᵢ+i?
9. **High length:** H có n+B bit?
10. **Select:** select₁ trả vị trí bit 1 thứ i theo chỉ số 0?
11. **Decode:** highᵢ=select₁(i)-i?
12. **Access:** xᵢ=(highᵢ<<l)|lowᵢ?
13. **Duplicates:** có biến đổi xᵢ+i hoặc lưu multiplicity?
14. **Select support:** có index để đạt thời gian truy cập mục tiêu?
15. **Space accounting:** có tính metadata, alignment và allocator?
16. **Workload:** có cần insert/delete thường xuyên hay chủ yếu đọc?
17. **Alternatives:** đã so sánh fixed-width, varint, delta và bitset?
18. **Testing:** encode rồi decode có khôi phục chính xác toàn bộ dãy?

## 31. Tổng kết

**Elias–Fano nén dãy số nguyên tăng dần bằng cách tách mỗi giá trị thành low bits và high part, rồi mã hóa các high part trong một unary bitvector chung.** Low array dùng n·l bit; high vector có n+ceil(U/2^l) bit. Đặt bit 1 thứ i tại highᵢ+i giúp khôi phục highᵢ bằng select₁(H,i)-i, sau đó ghép với lowᵢ để lấy lại xᵢ.

Chọn l=floor(log₂(U/n)) làm số bit tổng thể đạt n log₂(U/n)+O(n), phù hợp với danh sách thưa trong universe lớn. Khi có select support hiệu quả, Elias–Fano hỗ trợ random access O(1), binary search lower_bound O(log n) và truy vấn khoảng O(log n+k). Với phần tử trùng, biến đổi yᵢ=xᵢ+i đưa dãy không giảm về dãy tăng nghiêm ngặt.

Biểu diễn cốt lõi không bao gồm toàn bộ overhead của implementation. Select index, metadata, header, căn chỉnh và allocator đều ảnh hưởng bộ nhớ thực tế. Hãy chọn Elias–Fano khi dữ liệu tăng dần, tương đối thưa và cần truy cập theo thứ tự; nếu workload chủ yếu cập nhật tùy ý hoặc đọc tuần tự, delta coding, varint, bitset hay cấu trúc khác có thể phù hợp hơn. **Giá trị của Elias–Fano nằm ở việc nén theo mật độ dãy mà vẫn giữ khả năng truy cập ngẫu nhiên.**
