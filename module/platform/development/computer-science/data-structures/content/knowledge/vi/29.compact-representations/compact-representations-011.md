# Đánh đổi giữa nén, truy cập ngẫu nhiên và cập nhật

## 1. Vì sao cần biểu diễn dữ liệu gọn?

Một cấu trúc dữ liệu không chỉ được đánh giá bằng số phép so sánh hay số lần cập nhật. Cách lưu từng giá trị cũng ảnh hưởng trực tiếp tới:

- Bộ nhớ RAM và dung lượng lưu trữ.
- Lượng dữ liệu phải đọc từ đĩa hoặc truyền qua mạng.
- Khả năng truy cập trực tiếp phần tử thứ i.
- Chi phí thêm, sửa, xóa một phần tử.
- CPU dùng để mã hóa, giải mã và xây dựng chỉ mục.

Ví dụ, một mảng gồm một triệu số nguyên nhỏ có thể lưu mỗi phần tử bằng 64 bit theo kiểu thông thường. Nếu mọi giá trị chỉ nằm trong khoảng 0 đến 1000, 10 bit đã đủ để biểu diễn một giá trị. **Bit packing** có thể giảm đáng kể bộ nhớ, nhưng việc sửa một phần tử cần thao tác trên các bit và phải xử lý trường hợp phần tử nằm vắt qua hai byte.

Một dãy số đã sắp xếp có thể lưu hiệu giữa hai phần tử liên tiếp thay vì lưu từng giá trị tuyệt đối. Cách này thường nén tốt khi các khoảng cách nhỏ, nhưng muốn đọc phần tử thứ i có thể phải cộng dồn các hiệu từ đầu. Checkpoint giúp giới hạn số bước giải mã.

Đây là chủ đề của **compact representations**: chọn cách biểu diễn dùng ít bit/byte hơn trong khi vẫn giữ các thao tác cần thiết ở mức chi phí chấp nhận được.

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES**, người học xây dựng nền tảng qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; trọng tâm là bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài thuộc chương **Biểu diễn gọn** này tập trung vào đánh đổi giữa nén, truy cập ngẫu nhiên và cập nhật.

Sau bài học, bạn có thể:

1. Đọc các chỉ số cơ bản của một biểu diễn nén.
2. Chọn fixed-width bit packing khi miền giá trị đã biết.
3. Giải thích lợi ích và giới hạn của delta encoding.
4. Dùng dictionary encoding và run-length encoding cho dữ liệu phù hợp.
5. Kết hợp block compression với offset index hoặc checkpoint.
6. Phân tích chi phí đọc tuần tự, đọc ngẫu nhiên và cập nhật.
7. Chọn biểu diễn theo workload thay vì chỉ tối ưu tỷ lệ nén.

## 2. Ba mục tiêu thường xung đột

Ba mục tiêu chính:

1. **Nén tốt:** giảm số bit/byte để lưu dữ liệu.
2. **Truy cập ngẫu nhiên nhanh:** lấy phần tử hoặc vùng dữ liệu bất kỳ mà không phải giải mã từ đầu.
3. **Cập nhật rẻ:** thêm, sửa hoặc xóa mà không phải mã hóa lại quá nhiều dữ liệu.

Một biểu diễn có thể tối ưu hai mục tiêu nhưng làm mục tiêu thứ ba đắt hơn:

- Delta encoding nén dãy tăng tốt, nhưng truy cập ngẫu nhiên cần prefix sum hoặc checkpoint.
- Block compression cho phép giải mã một block độc lập, nhưng cập nhật block thường phải giải nén và nén lại cả block.
- Bit packing tiết kiệm bộ nhớ, nhưng chèn giữa mảng có thể phải dịch nhiều bit.
- RLE rất gọn khi có các đoạn lặp dài, nhưng dữ liệu thay đổi liên tục có thể tạo nhiều run nhỏ.

Không có một định dạng nén tốt nhất cho mọi workload.

## 3. Đo lường hiệu quả biểu diễn

Gọi:

- \(S_{raw}\): kích thước dữ liệu gốc.
- \(S_{encoded}\): kích thước sau mã hóa, bao gồm metadata và index.

**Compression ratio**:

\[
CR=\frac{S_{raw}}{S_{encoded}}.
\]

CR càng lớn thì dữ liệu nén càng gọn. Có thể báo cáo thêm phần trăm tiết kiệm:

\[
Saving=1-\frac{S_{encoded}}{S_{raw}}.
\]

Ví dụ dữ liệu gốc 8 MB, dữ liệu mã hóa 2 MB:

- CR = 4:1.
- Saving = 75%.

Không được bỏ qua metadata. Một mảng offset, dictionary hoặc checkpoint có thể làm kích thước thực tế lớn hơn payload nén.

### 3.1. Đo hiệu năng theo thao tác

Ít nhất nên đo:

| Chỉ số | Câu hỏi |
| --- | --- |
| Sequential decode throughput | Giải mã tuần tự được bao nhiêu MB/s hoặc phần tử/s? |
| Random access latency | Đọc một phần tử bất kỳ mất bao lâu? |
| Update latency | Sửa một phần tử hoặc một block mất bao lâu? |
| Insert/delete cost | Chèn/xóa có làm dịch dữ liệu hoặc index không? |
| Peak memory | Có cần buffer tạm lớn khi giải mã/nén lại không? |
| CPU cost | Tiết kiệm I/O có phải trả quá nhiều CPU không? |

Benchmark phải dùng cùng dữ liệu, cùng phần cứng và cùng kiểu truy cập. Một tỷ lệ nén cao không tự động đồng nghĩa hệ thống nhanh hơn.

## 4. Chọn biểu diễn theo kiểu dữ liệu

| Đặc điểm dữ liệu | Biểu diễn đáng cân nhắc |
| --- | --- |
| Số nguyên có miền nhỏ, cố định | Fixed-width bit packing |
| Số nguyên tăng dần, khoảng cách nhỏ | Delta encoding |
| Nhiều giá trị chuỗi lặp lại | Dictionary encoding |
| Nhiều giá trị liên tiếp giống nhau | Run-length encoding (RLE) |
| Dữ liệu lớn, cần seek theo vùng | Independent block compression |
| Tập ID thưa trong miền nguyên | Bitmap nén như Roaring Bitmap |
| Cần truy cập nhanh vào dãy delta | Checkpoint hoặc block index |

Các kỹ thuật có thể kết hợp. Ví dụ, một block chứa delta-encoded integers, sau đó block được nén độc lập và có offset trong index.

## 5. Fixed-width bit packing

Nếu biết mọi giá trị nằm trong một miền nhỏ, ta có thể cấp cho mỗi giá trị đúng số bit cần thiết.

Với giá trị không âm tối đa \(M\), số bit cần dùng:

\[
w=\lceil\log_2(M+1)\rceil.
\]

Ví dụ:

| Miền giá trị | Số bit tối thiểu |
| --- | ---: |
| 0–1 | 1 |
| 0–7 | 3 |
| 0–15 | 4 |
| 0–255 | 8 |
| 0–1000 | 10 |
| 0–65.535 | 16 |

Nếu dùng 64 bit cho giá trị trong khoảng 0–1000, ta lãng phí 54 bit mỗi phần tử. Bit packing dùng 10 bit cho mỗi giá trị.

### 5.1. Kích thước lý thuyết

Với n giá trị, mỗi giá trị w bit:

\[
S=\left\lceil\frac{nw}{8}\right\rceil\text{ byte}.
\]

Không tính header, alignment và metadata. Nếu n = 1.000.000 và w = 10, payload cần khoảng 1.250.000 byte, thay vì 8.000.000 byte nếu mỗi giá trị lưu bằng 64 bit.

### 5.2. Phần tử vắt qua ranh giới byte

Bit packing không yêu cầu mỗi giá trị bắt đầu ở đầu byte. Ví dụ, giá trị thứ hai có thể bắt đầu ở bit thứ 3 của một byte và kết thúc ở byte tiếp theo. Khi đọc hoặc ghi, cần ghép đủ các byte chứa trường bit.

## 6. Cài đặt fixed-width bit packing

Đoạn mã sau dùng quy ước little-endian ở mức bit: bit thấp của giá trị được đặt ở vị trí thấp hơn trong dãy bit. Mỗi giá trị chiếm đúng width bit, không căn chỉnh theo byte.

~~~python
def pack_unsigned(values, width):
    if not 1 <= width <= 64:
        raise ValueError("width phải nằm trong [1, 64]")

    mask = (1 << width) - 1
    output = bytearray((len(values) * width + 7) // 8)

    for index, value in enumerate(values):
        if type(value) is not int or not 0 <= value <= mask:
            raise ValueError("giá trị không vừa width bit")

        bit_offset = index * width
        byte_index = bit_offset // 8
        shift = bit_offset % 8
        byte_count = (shift + width + 7) // 8

        word = int.from_bytes(
            output[byte_index:byte_index + byte_count],
            "little",
        )
        word |= value << shift
        output[byte_index:byte_index + byte_count] = word.to_bytes(
            byte_count,
            "little",
        )

    return bytes(output)


def get_packed(data, index, count, width):
    if not 1 <= width <= 64:
        raise ValueError("width phải nằm trong [1, 64]")
    if not 0 <= index < count:
        raise IndexError("index ngoài miền")
    if len(data) != (count * width + 7) // 8:
        raise ValueError("kích thước buffer không khớp count/width")

    bit_offset = index * width
    byte_index = bit_offset // 8
    shift = bit_offset % 8
    byte_count = (shift + width + 7) // 8

    word = int.from_bytes(
        data[byte_index:byte_index + byte_count],
        "little",
    )
    return (word >> shift) & ((1 << width) - 1)


def set_packed(data, index, count, width, value):
    if not 1 <= width <= 64:
        raise ValueError("width phải nằm trong [1, 64]")
    if not 0 <= index < count:
        raise IndexError("index ngoài miền")
    if type(value) is not int or not 0 <= value < (1 << width):
        raise ValueError("giá trị không vừa width bit")
    if len(data) != (count * width + 7) // 8:
        raise ValueError("kích thước buffer không khớp count/width")

    bit_offset = index * width
    byte_index = bit_offset // 8
    shift = bit_offset % 8
    byte_count = (shift + width + 7) // 8

    word = int.from_bytes(
        data[byte_index:byte_index + byte_count],
        "little",
    )
    field_mask = ((1 << width) - 1) << shift
    word = (word & ~field_mask) | (value << shift)
    data[byte_index:byte_index + byte_count] = word.to_bytes(
        byte_count,
        "little",
    )
~~~

### 6.1. Ví dụ sử dụng

~~~python
values = [3, 17, 1000, 7, 255]
width = 10
packed = bytearray(pack_unsigned(values, width))

decoded = [
    get_packed(packed, index, len(values), width)
    for index in range(len(values))
]
assert decoded == values

set_packed(packed, 2, len(values), width, 42)
assert get_packed(packed, 2, len(values), width) == 42
assert get_packed(packed, 1, len(values), width) == 17
~~~

Hàm set_packed cần buffer mutable như bytearray. pack_unsigned trả bytes bất biến; ví dụ chuyển kết quả sang bytearray trước khi sửa.

### 6.2. Chi phí

- Mã hóa n giá trị: O(n).
- Đọc một giá trị: O(1) thao tác trên tối đa một số byte cố định khi width ≤ 64.
- Ghi một giá trị: O(1) thao tác trên các byte chứa trường bit.
- Chèn/xóa ở giữa mảng: thường O(n) do phải dịch các trường bit phía sau.
- Bộ nhớ payload: O(nw) bit.

Python implementation dùng thao tác tạo integer tạm và slice bytearray. Hệ thống hiệu năng cao thường dùng SIMD, word-sized load/store hoặc thư viện native.

## 7. Variable-byte integer và varint

Fixed-width dành cùng số bit cho mọi giá trị. Nếu số nhỏ xuất hiện nhiều và một số ít giá trị lớn, có thể dùng mã hóa biến độ dài.

Varint chia số nguyên thành các nhóm 7 bit:

- 7 bit thấp mang payload.
- Bit cao nhất (continuation bit) bằng 1 nếu còn nhóm tiếp theo.
- Byte cuối có continuation bit bằng 0.

Số càng nhỏ thường dùng càng ít byte. Ví dụ 1 đến 127 cần một byte; 128 đến 16.383 cần hai byte.

### 7.1. Mã hóa và giải mã uint64

~~~python
def encode_varint(value):
    if type(value) is not int or not 0 <= value < (1 << 64):
        raise ValueError("value phải là uint64")

    output = bytearray()
    while value >= 0x80:
        output.append((value & 0x7F) | 0x80)
        value >>= 7
    output.append(value)
    return bytes(output)


def decode_varint(data, offset=0):
    value = 0

    for group in range(10):
        if offset >= len(data):
            raise ValueError("varint bị cắt cụt")

        byte = data[offset]
        offset += 1

        if group == 9 and byte > 1:
            raise ValueError("varint vượt uint64")

        value |= (byte & 0x7F) << (7 * group)
        if byte < 0x80:
            return value, offset

    raise ValueError("varint quá dài")
~~~

### 7.2. Ví dụ

~~~python
numbers = [0, 1, 127, 128, 300, 16_384, 1_000_000]
encoded = b"".join(encode_varint(value) for value in numbers)

decoded = []
offset = 0
while offset < len(encoded):
    value, offset = decode_varint(encoded, offset)
    decoded.append(value)

assert decoded == numbers
~~~

### 7.3. Đánh đổi

- Giá trị nhỏ tiết kiệm byte.
- Mã hóa/giải mã tuần tự đơn giản.
- Mỗi giá trị có độ dài khác nhau nên không thể tính offset phần tử i chỉ bằng i nhân một hằng số.
- Muốn random access cần offset table, checkpoint hoặc block index.
- Giá trị lớn có thể tốn nhiều byte hơn fixed-width hẹp nếu miền đã biết.

Varint thường được dùng cho protobuf, log, posting list và các định dạng lưu trữ số nguyên.

## 8. Delta encoding cho dãy tăng

Nếu dãy số đã sắp xếp tăng hoặc không giảm:

\[
x_0,x_1,\ldots,x_{n-1},
\]

ta có thể lưu:

\[
x_0,\quad \Delta_i=x_i-x_{i-1}\quad(i>0).
\]

Ví dụ:

~~~text
Giá trị gốc:  100, 103, 105, 110, 111
Delta:        100,   3,   2,   5,   1
~~~

Nếu khoảng cách nhỏ, delta thường có thể mã hóa bằng varint với ít byte hơn số tuyệt đối.

### 8.1. Khôi phục tuần tự

~~~python
def encode_deltas(values):
    values = list(values)
    if not values:
        return []

    if any(value < 0 for value in values):
        raise ValueError("chỉ hỗ trợ số không âm")
    if any(values[i] < values[i - 1] for i in range(1, len(values))):
        raise ValueError("dãy phải không giảm")

    deltas = [values[0]]
    deltas.extend(
        values[i] - values[i - 1]
        for i in range(1, len(values))
    )
    return deltas


def decode_deltas(deltas):
    values = []
    current = 0
    for delta in deltas:
        current += delta
        values.append(current)
    return values


source = [100, 103, 105, 110, 111]
delta_values = encode_deltas(source)
assert decode_deltas(delta_values) == source
~~~

### 8.2. Vấn đề random access

Muốn lấy x_i từ delta array, cần tính:

\[
x_i=\sum_{j=0}^{i}\Delta_j.
\]

Nếu không có metadata, truy cập phần tử cuối có thể phải cộng O(n) delta. Delta encoding tiết kiệm dữ liệu nhưng làm random access đắt hơn.

## 9. Checkpoint cho dãy delta

Checkpoint lưu một số giá trị tuyệt đối và vị trí byte tương ứng. Khi cần đọc một phần tử, ta nhảy tới checkpoint gần nhất rồi giải mã một đoạn ngắn.

Chọn stride B:

- Lưu checkpoint ở index 0, B, 2B, ...
- Mỗi checkpoint lưu index, giá trị tuyệt đối và offset ngay sau mã delta của phần tử đó.
- Để lấy phần tử i, bắt đầu từ checkpoint \(\lfloor i/B\rfloor B\) và giải mã tối đa B − 1 delta.

### 9.1. Delta sequence có checkpoint

~~~python
class DeltaSequence:
    def __init__(self, values, stride=128):
        if stride < 1:
            raise ValueError("stride phải dương")
        values = list(values)
        if any(value < 0 for value in values):
            raise ValueError("chỉ hỗ trợ số không âm")
        if any(values[i] < values[i - 1] for i in range(1, len(values))):
            raise ValueError("dãy phải không giảm")

        self.count = len(values)
        self.stride = stride
        self.data = bytearray()
        self.checkpoints = []
        previous = 0

        for index, value in enumerate(values):
            delta = value - previous
            self.data.extend(encode_varint(delta))
            previous = value

            if index % stride == 0:
                self.checkpoints.append(
                    (index, value, len(self.data))
                )

    def get(self, index):
        if not 0 <= index < self.count:
            raise IndexError("index ngoài miền")

        checkpoint_index = index // self.stride
        start_index, value, offset = self.checkpoints[checkpoint_index]

        if index == start_index:
            return value

        for _ in range(start_index + 1, index + 1):
            delta, offset = decode_varint(self.data, offset)
            value += delta
        return value
~~~

### 9.2. Đánh đổi stride

| Stride B | Metadata | Số delta phải giải mã khi get |
| --- | --- | --- |
| Nhỏ | Nhiều checkpoint | Ít |
| Lớn | Ít checkpoint | Nhiều |

Với B cố định:

- Dung lượng checkpoint: O(n/B).
- Truy cập ngẫu nhiên: O(B) lần giải mã varint sau khi tìm checkpoint.
- Đọc tuần tự toàn dãy: O(n).
- Nếu sửa trực tiếp một delta mà không bù delta kế tiếp, mọi giá trị tuyệt đối ở suffix sẽ thay đổi. Nếu muốn sửa riêng giá trị tuyệt đối x_i và giữ các giá trị sau nguyên vẹn, thường cần cập nhật delta_i và delta_(i+1); byte offset phía sau vẫn có thể đổi nếu độ dài varint thay đổi.

## 10. Delta-of-delta cho chuỗi thời gian

Chuỗi timestamp thường có khoảng cách tương đối ổn định. Thay vì lưu delta, ta lưu thay đổi giữa hai delta:

\[
\Delta_i=x_i-x_{i-1}
\]

\[
\Delta^2_i=\Delta_i-\Delta_{i-1}.
\]

Ví dụ timestamp cách nhau gần 1000 ms:

~~~text
Timestamp:   1000, 2001, 3001, 4002, 5002
Delta:          -, 1001, 1000, 1001, 1000
Delta-of-delta: -,    -,   -1,    1,   -1
~~~

Các delta-of-delta gần 0 có thể mã hóa rất gọn bằng signed integer coding như ZigZag rồi varint.

### 10.1. Khi nào phù hợp?

- Timestamp hoặc counter tăng gần đều.
- Dữ liệu append theo thứ tự thời gian.
- Có thể giải mã tuần tự theo block.
- Random access không cần xảy ra quá thường xuyên hoặc đã có checkpoint.

Nếu tốc độ thay đổi thất thường, delta-of-delta có thể không nhỏ hơn delta. Cần đo trên dữ liệu thật.

## 11. Dictionary encoding

Khi nhiều bản ghi lặp lại các chuỗi hoặc category, lưu toàn bộ chuỗi ở mỗi hàng là lãng phí. Dictionary encoding gán mỗi giá trị duy nhất một ID nguyên:

~~~text
Giá trị:   "red", "blue", "red", "green", "blue"
Dictionary:
  0 -> "red"
  1 -> "blue"
  2 -> "green"

ID:        0, 1, 0, 2, 1
~~~

Nếu dictionary có D giá trị duy nhất và n hàng, payload ID có thể dùng khoảng \(\lceil\log_2 D\rceil\) bit mỗi hàng bằng bit packing.

### 11.1. Ví dụ

~~~python
def dictionary_encode(values):
    dictionary = []
    ids_by_value = {}
    ids = []

    for value in values:
        if value not in ids_by_value:
            ids_by_value[value] = len(dictionary)
            dictionary.append(value)
        ids.append(ids_by_value[value])

    return dictionary, ids


def dictionary_decode(dictionary, ids):
    return [dictionary[value_id] for value_id in ids]


colors = ["red", "blue", "red", "green", "blue"]
dictionary, ids = dictionary_encode(colors)
assert dictionary_decode(dictionary, ids) == colors
~~~

### 11.2. Ưu điểm

- Chuỗi dài được lưu một lần.
- ID nguyên nhỏ dễ bit-pack và so sánh.
- Có thể lọc theo ID trước khi giải mã chuỗi.
- Hữu ích cho cột category trong columnar storage.

### 11.3. Hạn chế khi cập nhật

- Giá trị mới cần thêm entry vào dictionary.
- Nếu ID dùng fixed width và số giá trị duy nhất vượt ngưỡng, cần tăng width hoặc tái mã hóa ID.
- Xóa entry có thể làm ID bị hở; compact dictionary có thể phải remap nhiều hàng.
- Dictionary lớn làm tăng metadata và cache footprint.

Trong hệ thống append-only, có thể giữ ID ổn định và chấp nhận entry không còn được dùng. Với dữ liệu cập nhật nhiều, cần chính sách version hoặc dictionary theo block.

## 12. Run-length encoding (RLE)

RLE thay một đoạn gồm nhiều giá trị giống nhau bằng một cặp (giá trị, số lần lặp):

~~~text
Input:  A A A A B B C C C A
RLE:   (A,4), (B,2), (C,3), (A,1)
~~~

RLE hiệu quả khi dữ liệu có các run dài. Nếu dữ liệu luân phiên liên tục, mỗi phần tử có thể trở thành một run và metadata khiến kích thước tăng.

### 12.1. Mã hóa và giải mã

~~~python
def rle_encode(values):
    values = list(values)
    if not values:
        return []

    runs = []
    current = values[0]
    count = 1

    for value in values[1:]:
        if value == current:
            count += 1
        else:
            runs.append((current, count))
            current = value
            count = 1

    runs.append((current, count))
    return runs


def rle_decode(runs):
    output = []
    for value, count in runs:
        if count < 0:
            raise ValueError("run length không được âm")
        output.extend([value] * count)
    return output


source = [0, 0, 0, 1, 1, 2, 2, 2, 2, 0]
encoded = rle_encode(source)
assert rle_decode(encoded) == source
~~~

### 12.2. Random access

Nếu chỉ lưu (value, count), muốn lấy phần tử ở index i phải đi qua các run và cộng độ dài. Có thể tạo prefix end positions:

~~~python
from bisect import bisect_right


class IndexedRLE:
    def __init__(self, runs):
        self.runs = list(runs)
        self.ends = []
        total = 0

        for _, count in self.runs:
            if count <= 0:
                raise ValueError("run length phải dương")
            total += count
            self.ends.append(total)

        self.count = total

    def get(self, index):
        if not 0 <= index < self.count:
            raise IndexError("index ngoài miền")
        run_index = bisect_right(self.ends, index)
        return self.runs[run_index][0]
~~~

Với prefix index:

- Xây dựng index: O(r), r là số run.
- Random access: O(log r) bằng binary search.
- Bộ nhớ index: O(r).
- Sửa một phần tử: có thể tách một run thành tối đa ba run, rồi cập nhật prefix index; mảng prefix đơn giản có thể cần O(r) dịch/chỉnh.

## 13. Block compression

Một luồng nén liên tục thường phải giải mã từ đầu để tới vị trí giữa luồng. Block compression chia dữ liệu thành các block độc lập:

~~~text
Raw data:
|---------- block 0 ----------|
                              |---------- block 1 ----------|
                                                            |---------- block 2 ----------|

Encoded:
| compressed 0 | compressed 1 | compressed 2 |
       ^              ^              ^
     offset[0]     offset[1]     offset[2]
~~~

Mỗi block được nén riêng và lưu offset/length trong index. Để đọc một vùng:

1. Xác định block chứa byte hoặc phần tử cần đọc.
2. Nhảy tới offset của block.
3. Giải nén block đó.
4. Trả phần dữ liệu cần thiết.

### 13.1. Ví dụ với zlib

~~~python
import zlib


def compress_blocks(data, block_size=64 * 1024):
    if block_size <= 0:
        raise ValueError("block_size phải dương")

    encoded = bytearray()
    offsets = []

    for start in range(0, len(data), block_size):
        block = data[start:start + block_size]
        offsets.append(len(encoded))
        encoded.extend(zlib.compress(block))

    offsets.append(len(encoded))
    return bytes(encoded), offsets


def read_compressed_block(encoded, offsets, block_index):
    if not 0 <= block_index < len(offsets) - 1:
        raise IndexError("block index ngoài miền")

    start = offsets[block_index]
    end = offsets[block_index + 1]
    return zlib.decompress(encoded[start:end])


raw = (b"data structures " * 20_000)
compressed, offsets = compress_blocks(raw, block_size=4096)
restored = b"".join(
    read_compressed_block(compressed, offsets, i)
    for i in range(len(offsets) - 1)
)
assert restored == raw
~~~

### 13.2. Block size

| Block nhỏ | Block lớn |
| --- | --- |
| Seek và cập nhật cục bộ rẻ hơn | Tỷ lệ nén có thể tốt hơn |
| Nhiều header/offset hơn | Ít metadata hơn |
| Ít dữ liệu phải giải mã cho một lần đọc | Một lần đọc nhỏ có thể giải mã nhiều dữ liệu dư |
| Nhiều lần gọi codec hơn | Latency giải mã block có thể cao hơn |

Block size cần được chọn theo kích thước truy vấn, cache, codec và chi phí metadata.

### 13.3. Cập nhật block

Để sửa dữ liệu trong block:

1. Đọc và giải nén block.
2. Sửa dữ liệu gốc trong block.
3. Nén lại block.
4. Ghi block mới và cập nhật offset/length.

Nếu kích thước block nén thay đổi, các offset phía sau có thể phải cập nhật. Storage engine có thể dùng page table, append-only file, extent index hoặc B-tree để tránh phải dịch toàn bộ file.

## 14. Offset index cho dữ liệu biến độ dài

Varint và các mã hóa biến độ dài tiết kiệm không gian nhưng không có công thức offset bằng index nhân một width cố định. Muốn truy cập phần tử i trực tiếp, có thể lưu offset của từng phần tử:

~~~python
def encode_varint_sequence(values):
    payload = bytearray()
    offsets = []

    for value in values:
        offsets.append(len(payload))
        payload.extend(encode_varint(value))

    return bytes(payload), offsets


def get_varint_at(payload, offsets, index):
    if not 0 <= index < len(offsets):
        raise IndexError("index ngoài miền")
    value, _ = decode_varint(payload, offsets[index])
    return value


values = [1, 128, 300, 7, 50_000]
payload, offsets = encode_varint_sequence(values)
assert [get_varint_at(payload, offsets, i) for i in range(len(values))] == values
~~~

Offset index cho truy cập O(1) tới vị trí byte bắt đầu, sau đó decode một varint có tối đa 10 byte trong ví dụ uint64. Đổi lại, mỗi phần tử cần lưu một offset, có thể làm mất phần tiết kiệm từ nén.

Một lựa chọn trung gian là lưu checkpoint mỗi B phần tử. Khi đó:

- Metadata giảm từ O(n) xuống O(n/B).
- Tìm phần tử cần giải mã tối đa B − 1 giá trị sau checkpoint.
- Truy cập không còn O(1), nhưng giới hạn được lượng công việc.

## 15. Bitmap và compressed bitmap

Bitmap biểu diễn tập con của miền số nguyên bằng một bit cho mỗi giá trị:

- Bit i = 1 nếu i thuộc tập.
- Bit i = 0 nếu i không thuộc tập.

Với universe U, bitmap thô dùng U bit. Membership và bật/tắt một bit là O(1); phép hợp, giao và hiệu có thể xử lý bằng phép toán word-level.

### 15.1. Khi nào bitmap gọn?

Nếu tập khá dày trong miền U, bitmap thường rất hiệu quả. Ví dụ 1 triệu ID trong universe 2 triệu chỉ cần 250 KB payload bitmap.

Nếu chỉ có 100 ID trong universe 2³², bitmap thô cần 512 MiB và rất lãng phí.

### 15.2. Roaring Bitmap

Roaring Bitmap chia universe thành các chunk theo phần high bits. Mỗi chunk chọn kiểu container phù hợp với mật độ:

- Array container cho số phần tử thưa.
- Bitmap container cho chunk dày.
- Run container cho các đoạn liên tiếp.

Nhờ chọn representation theo từng chunk, Roaring thường cân bằng tốt giữa dung lượng và các phép toán tập hợp. Nó vẫn có metadata và quy tắc chuyển container; chi phí thực tế phụ thuộc phân bố ID.

### 15.3. Truy cập và cập nhật

| Biểu diễn | Membership | Thêm/xóa | Union/intersection |
| --- | --- | --- | --- |
| Bitmap thô | O(1) | O(1) bit update | Nhanh theo word, O(U / word_size) |
| Sorted integer array | O(log n) | O(n) dịch phần tử | Có thể merge tuyến tính |
| Hash set | O(1) kỳ vọng | O(1) kỳ vọng | Phụ thuộc kích thước tập |
| Roaring Bitmap | Thường nhanh | Cập nhật container | Có thuật toán theo container |

Nếu workload chủ yếu là phép toán tập hợp trên ID nguyên, compressed bitmap có thể phù hợp hơn một codec nén byte tổng quát.

## 16. Succinct bitvector: rank và select

Một bitvector lưu n bit. Ngoài truy cập bit i, một số cấu trúc cần:

- rank1(i): số bit 1 trong đoạn từ đầu tới vị trí i theo một quy ước biên xác định.
- select1(k): vị trí của bit 1 thứ k.

Rank/select xuất hiện trong succinct data structures, chỉ mục văn bản và biểu diễn cây gọn.

Để hỗ trợ rank nhanh, có thể chia bitvector thành block và lưu tổng số bit 1 trước mỗi block:

1. Tìm block chứa i.
2. Lấy prefix count của block.
3. Đếm bit 1 trong phần còn lại của block.

Metadata làm tăng bộ nhớ một ít, nhưng tránh quét từ đầu toàn bitvector. Các triển khai succinct tối ưu còn dùng sub-block và lookup table để giảm overhead.

Đây là ví dụ khác của cùng một nguyên tắc: thêm một ít metadata để giảm thời gian truy cập.

## 17. Cập nhật trên biểu diễn gọn

Chi phí update phụ thuộc dữ liệu có độ dài cố định hay biến đổi và cách metadata được tổ chức.

| Biểu diễn | Sửa một giá trị | Chèn/xóa giữa dãy | Lý do |
| --- | --- | --- | --- |
| Fixed-width bit packing | O(1) trường bit | Thường O(n) | Các trường sau vị trí phải dịch |
| Varint nối tiếp | O(k) nếu cùng độ dài; nếu đổi độ dài có thể O(n) | O(n) khi dịch byte | Offset sau vị trí thay đổi |
| Delta encoding | Sửa một giá trị tuyệt đối thường cập nhật hai delta kề; sửa delta trực tiếp ảnh hưởng suffix | Insert/delete có thể đổi offset suffix và cần tái mã hóa vùng | Giá trị tuyệt đối được khôi phục bằng prefix sum |
| Delta + checkpoint | Sửa trong block rồi cập nhật checkpoint | Tái mã hóa block hoặc suffix | Checkpoint giới hạn vùng giải mã |
| Dictionary encoding | O(1) nếu ID đã có và width không đổi | Thường append ID | Dictionary mới có thể buộc tăng width |
| RLE | Sửa run có thể split/merge | Thay đổi run và prefix index | Ranh giới run thay đổi |
| Block compression | Giải nén/sửa/nén lại block | Có thể cập nhật offset index | Block độc lập giới hạn phạm vi |
| Bitmap | O(1) bit update | Không có khái niệm dịch phần tử | Vị trí bit gắn với key |

### 17.1. In-place update

In-place update phù hợp khi:

- Độ dài trường không đổi.
- Không cần giữ snapshot cũ.
- Có thể sửa byte/bit tại vị trí đã biết.
- Metadata không cần dịch hoặc được cập nhật rẻ.

Bit packing fixed-width là ví dụ: sửa một giá trị không làm đổi offset các giá trị còn lại.

### 17.2. Append-only update

Với log hoặc time series, append-only thường đơn giản hơn chèn giữa:

- Ghi delta mới ở cuối.
- Ghi checkpoint định kỳ.
- Đóng block khi đạt ngưỡng.
- Nén block đã đóng.
- Dùng index để định vị block.

Append-only tránh phải dịch toàn bộ dữ liệu đã mã hóa. Khi cần sửa dữ liệu cũ, có thể ghi correction record hoặc tạo phiên bản block mới.

### 17.3. Immutable block replacement

Một cách cập nhật an toàn là tạo block mới thay block cũ và cập nhật index/root. Reader cũ tiếp tục dùng block cũ; reader mới nhìn block mới. Cách này kết hợp compact representation với copy-on-write hoặc persistent metadata tree.

## 18. Chọn block size và checkpoint stride

Block size và checkpoint stride là tham số thiết kế quan trọng:

| Tăng kích thước | Lợi ích | Chi phí |
| --- | --- | --- |
| Compression block | Ít header, có thể nén tốt hơn | Seek giải mã nhiều dữ liệu dư; update block đắt hơn |
| Delta checkpoint stride | Ít metadata | Phải giải mã nhiều delta hơn |
| RLE run grouping | Có thể gộp nhiều đoạn | Cập nhật cục bộ có thể thay đổi ranh giới |

### 18.1. Một cách chọn thực tế

1. Đo kích thước truy vấn thường gặp.
2. Đặt mục tiêu latency cho random access.
3. Đo throughput giải mã tuần tự.
4. Đo kích thước metadata và tỷ lệ nén.
5. Thử vài block size/stride trên dữ liệu đại diện.
6. Đo cả workload đọc/ghi hỗn hợp.

Ví dụ, nếu truy vấn thường đọc 4 KB và yêu cầu seek nhanh, block 1 MB có thể giải mã dư quá nhiều. Nếu dữ liệu chủ yếu được quét tuần tự, block lớn hơn có thể giảm metadata và cải thiện compression ratio.

## 19. Bảng độ phức tạp tổng hợp

Các cận dưới đây giả sử fixed-width value, block index hoặc metadata cần thiết đã có sẵn. Chi phí codec và payload có thể phụ thuộc kích thước dữ liệu thực.

| Biểu diễn | Sequential read | Random access | Sửa một giá trị | Chèn/xóa giữa |
| --- | --- | --- | --- | --- |
| Mảng 64-bit | O(n) | O(1) | O(1) | O(n) |
| Fixed-width packed | O(n) | O(1) | O(1) | O(n) |
| Varint không index | O(n) | O(n) để tìm offset | Phụ thuộc độ dài | O(n) |
| Varint + offset array | O(n) | O(1) + decode tối đa 10 byte (uint64) | Có thể O(n) nếu độ dài đổi | O(n) |
| Delta không checkpoint | O(n) | O(n) prefix decode | Có thể O(n) suffix | Có thể O(n) suffix |
| Delta + checkpoint B | O(n) | O(B) | O(B) hoặc tái mã hóa block | Phụ thuộc block |
| RLE + prefix index | O(n) output | O(log r) | Có thể O(r) cập nhật index | Có thể O(r) |
| Independent compressed blocks | O(n) | O(block decode) sau index | O(block decode + recompress) | Cần quản lý offset/index |
| Bitmap | O(U / word_size) quét | O(1) bit | O(1) | Không dịch phần tử |

Không so sánh trực tiếp O(1) của bit packing với O(1) của mảng nếu chưa tính decode, bounds check, memory bandwidth và cache behavior. Big-O chỉ mô tả xu hướng theo kích thước đầu vào.

## 20. Benchmark và kiểm chứng

Một benchmark hữu ích nên tách các workload:

### 20.1. Workload đọc

- Quét tuần tự toàn bộ dữ liệu.
- Đọc ngẫu nhiên uniform.
- Đọc ngẫu nhiên theo phân bố lệch (hot keys).
- Đọc range liên tiếp.
- Đọc phần tử đầu/cuối hoặc block cụ thể.

### 20.2. Workload ghi

- Sửa giá trị cùng độ dài.
- Sửa varint khiến số byte thay đổi.
- Chèn ở cuối.
- Chèn/xóa ở giữa.
- Cập nhật block rồi nén lại.
- Thêm category mới vào dictionary.

### 20.3. Chỉ số cần thu thập

- Kích thước payload và metadata.
- Compression ratio và phần trăm tiết kiệm.
- Throughput đọc/ghi.
- p50, p95 và p99 latency.
- CPU time cho encode/decode.
- Peak resident memory và allocation.
- Số byte thực sự copy hoặc rewrite khi update.

### 20.4. Đảm bảo so sánh công bằng

- Dùng cùng tập dữ liệu và cùng thứ tự truy cập.
- Warm up cache nhất quán.
- Tách thời gian build index khỏi thời gian query, nhưng báo cáo cả hai.
- Đo cold-cache và warm-cache nếu hệ thống có disk I/O.
- Chạy đủ lần và báo median/phân vị, không chỉ một mẫu.
- Xác minh dữ liệu decode đúng bằng checksum hoặc so sánh với bản gốc.

## 21. Entropy coding và nén tổng quát

Các kỹ thuật như Huffman coding hoặc arithmetic/range coding gán mã ngắn hơn cho symbol thường gặp và mã dài hơn cho symbol hiếm.

Nếu xác suất symbol là p(x), entropy Shannon:

\[
H(X)=-\sum_x p(x)\log_2 p(x)
\]

đưa ra giới hạn lý thuyết trung bình cho số bit cần thiết khi mã hóa symbol theo mô hình xác suất phù hợp.

### 21.1. Huffman coding

Huffman tạo mã prefix: không mã của symbol nào là prefix của mã symbol khác. Nhờ vậy có thể giải mã tuần tự mà không cần dấu phân cách giữa mã.

Ưu điểm:

- Nén tốt khi tần suất symbol lệch nhau.
- Giải mã tuần tự hiệu quả với bảng mã phù hợp.
- Có thể dùng trong codec block.

Hạn chế:

- Mã có độ dài biến đổi nên random access tới symbol thứ i cần điểm bắt đầu hoặc phải decode từ trước đó.
- Cập nhật tần suất có thể làm thay đổi codebook.
- Cần lưu hoặc tái tạo cây/bảng mã.

### 21.2. Kết hợp với block

Một định dạng thực tế thường chia dữ liệu thành block độc lập, xây codebook cho từng block hoặc dùng codebook cố định. Offset index cho phép nhảy tới block; decoder chỉ cần codebook và dữ liệu của block đó.

Block độc lập giảm phạm vi giải mã và cập nhật, đổi lại có thể giảm compression ratio vì mỗi block ít dữ liệu hơn để khai thác thống kê.

## 22. Lỗi thường gặp khi chọn compact representation

| Lỗi | Hậu quả | Cách tránh |
| --- | --- | --- |
| Chỉ đo compression ratio | Có thể chọn codec đọc/ghi quá chậm | Đo random access, update, CPU và peak memory |
| Dùng bit width nhỏ hơn giá trị lớn nhất | Tràn hoặc mất bit | Kiểm tra miền trước encode |
| Quên phần tử vắt qua byte | Đọc/ghi sai trường bit | Tính byte span từ bit offset và width |
| Coi varint có offset cố định | Tính sai vị trí phần tử | Dùng offset table hoặc checkpoint |
| Dùng delta cho dãy không có thứ tự | Delta có thể âm/lớn và khó nén | Kiểm tra monotonicity hoặc dùng signed coding |
| Không lưu checkpoint | Random access phải decode từ đầu | Chọn stride theo latency |
| Dictionary ID vượt width | Không biểu diễn được category mới | Tăng width hoặc dùng block dictionary/version |
| Dùng RLE trên dữ liệu ít run dài | Metadata có thể lớn hơn dữ liệu gốc | Đo số run và chọn representation thích hợp |
| Nén toàn bộ stream thành một block | Seek và update phải giải mã quá nhiều | Dùng independent blocks |
| Block quá nhỏ | Header và metadata tăng, nén kém | Benchmark nhiều block size |
| Block quá lớn | Random read và update đắt | Chọn theo kích thước truy vấn |
| Cập nhật varint giữa buffer mà không sửa offset | Mọi vị trí sau có thể sai | Cập nhật index hoặc dùng block/append-only |
| Bỏ metadata khỏi phép đo | Ước lượng sai dung lượng thực | Đo payload cộng index, dictionary và header |
| Nhầm bitmap thô luôn gọn | Tập thưa chiếm O(U) bit | Dùng sparse/compressed bitmap |
| Không xác minh dữ liệu giải mã | Corruption khó phát hiện | Checksum, round-trip test và test biên |

## 23. Mini project: lưu chỉ mục sự kiện theo thời gian

**Bối cảnh:** Một dịch vụ lưu hàng chục triệu sự kiện có timestamp tăng dần, category lặp lại và cần hai kiểu truy vấn: quét theo khoảng thời gian và đọc một sự kiện tại index bất kỳ.

### 23.1. Yêu cầu

- Timestamp được lưu theo thứ tự không giảm.
- Category được mã hóa bằng dictionary ID.
- Timestamp dùng delta + varint.
- Có checkpoint để lấy timestamp tại index i mà không decode từ đầu.
- Payload được chia block độc lập để đọc một vùng.
- Mỗi block có offset index.
- Có checksum hoặc so sánh round-trip để phát hiện lỗi.

### 23.2. Thiết kế đề xuất

1. Sắp xếp sự kiện theo timestamp.
2. Tạo dictionary cho category.
3. Mã hóa timestamp thành delta.
4. Mã hóa delta bằng varint.
5. Lưu checkpoint mỗi B sự kiện.
6. Gom các bản ghi thành block có kích thước mục tiêu.
7. Nén mỗi block độc lập.
8. Lưu offset, số sự kiện và timestamp min/max cho từng block.

Metadata min/max của block có thể giúp bỏ qua block không giao với truy vấn range. Offset giúp seek tới block; checkpoint giúp seek tới sự kiện bên trong block.

### 23.3. Cập nhật

Với sự kiện mới có timestamp lớn hơn hoặc bằng timestamp cuối:

- Append delta vào block hiện tại.
- Khi block đầy, đóng block, nén và ghi index.
- Bắt đầu block mới với timestamp tuyệt đối đầu tiên.

Nếu cần sửa sự kiện cũ, giải nén block chứa sự kiện, cập nhật bản ghi và nén lại block. Nếu kích thước thay đổi, cập nhật offset index hoặc ghi block mới vào append-only area rồi thay metadata trỏ tới block.

### 23.4. Tiêu chí hoàn thành

Project đạt yêu cầu khi:

- Giải mã toàn bộ cho kết quả bằng dữ liệu gốc.
- Random access chỉ giải mã checkpoint/block liên quan.
- Truy vấn range bỏ qua block ngoài khoảng.
- Báo cáo tỷ lệ nén có tính metadata.
- Đo được latency đọc ngẫu nhiên, throughput tuần tự và chi phí cập nhật block.

## 24. Bài tập tự luyện và gợi ý

### Bài 1 — Compression ratio

Dữ liệu gốc 12 MB, dữ liệu mã hóa 3 MB. Compression ratio là bao nhiêu?

**Gợi ý:** 4:1.

### Bài 2 — Bit width

Muốn lưu giá trị từ 0 đến 1000, cần tối thiểu bao nhiêu bit?

**Gợi ý:** 10 bit vì \(2^{10}=1024\).

### Bài 3 — Bit packing

Một triệu giá trị 10 bit cần bao nhiêu byte payload gần đúng?

**Gợi ý:** 1.250.000 byte.

### Bài 4 — Fixed width

Vì sao bit packing có thể get phần tử thứ i trong O(1)?

**Gợi ý:** Bit offset là i nhân width; chỉ cần đọc một số byte cố định.

### Bài 5 — Chèn giữa

Vì sao chèn giữa packed array thường tốn O(n)?

**Gợi ý:** Các trường bit sau vị trí chèn phải dịch.

### Bài 6 — Varint

Một số nguyên nhỏ thường dùng ít hay nhiều byte hơn số lớn?

**Gợi ý:** Ít byte hơn.

### Bài 7 — Varint random access

Vì sao không thể dùng index nhân width để tìm varint thứ i?

**Gợi ý:** Mỗi varint có độ dài khác nhau.

### Bài 8 — Delta

Dãy 100, 103, 105, 110 có dãy delta nào?

**Gợi ý:** 100, 3, 2, 5.

### Bài 9 — Delta access

Không có checkpoint, lấy phần tử cuối của dãy delta có thể cần bao nhiêu bước?

**Gợi ý:** O(n) phép cộng dồn.

### Bài 10 — Checkpoint

Checkpoint stride B = 64 giới hạn số delta cần decode cho random access ở mức nào?

**Gợi ý:** Tối đa 63 delta sau checkpoint.

### Bài 11 — Delta-of-delta

Khi nào delta-of-delta có thể nhỏ?

**Gợi ý:** Khi khoảng cách giữa timestamp liên tiếp gần ổn định.

### Bài 12 — Dictionary

Một cột có 1 triệu hàng nhưng chỉ 8 category. ID cần tối thiểu bao nhiêu bit?

**Gợi ý:** 3 bit.

### Bài 13 — Dictionary update

Điều gì xảy ra nếu dictionary có thêm category khiến số ID vượt miền của width hiện tại?

**Gợi ý:** Cần tăng width hoặc chuyển sang block/version mới.

### Bài 14 — RLE

RLE phù hợp nhất khi dữ liệu có đặc điểm gì?

**Gợi ý:** Các run liên tiếp dài của cùng một giá trị.

### Bài 15 — RLE random access

Prefix end index cho phép tìm run chứa index bằng cách nào?

**Gợi ý:** Binary search trên mảng cumulative run ends.

### Bài 16 — Block compression

Vì sao block độc lập hỗ trợ seek tốt hơn một stream nén liên tục?

**Gợi ý:** Có thể giải mã từ đầu block thay vì từ đầu toàn stream.

### Bài 17 — Block size

Block quá lớn gây bất lợi gì cho random access?

**Gợi ý:** Phải giải mã nhiều dữ liệu dư.

### Bài 18 — Bitmap

Bitmap thô cho universe U dùng bao nhiêu bit?

**Gợi ý:** U bit.

### Bài 19 — Roaring

Vì sao Roaring chọn nhiều loại container?

**Gợi ý:** Chunk thưa, dày và có run cần representation khác nhau.

### Bài 20 — Chọn biểu diễn

Một dãy timestamp tăng gần đều, cần đọc ngẫu nhiên mỗi vài trăm phần tử. Có thể kết hợp kỹ thuật nào?

**Gợi ý:** Delta + varint + checkpoint.

## 25. Checklist và tổng kết

Trước khi chọn biểu diễn gọn, hãy kiểm:

1. **Value range:** miền giá trị lớn nhất/nhỏ nhất là gì?
2. **Distribution:** giá trị nhỏ, lặp lại hoặc run dài xuất hiện nhiều không?
3. **Access pattern:** tuần tự, ngẫu nhiên hay range query?
4. **Update pattern:** sửa tại chỗ, append hay chèn/xóa giữa?
5. **Bit width:** fixed width có đủ biểu diễn mọi giá trị?
6. **Variable length:** có offset table hoặc checkpoint?
7. **Delta:** dữ liệu có thứ tự và delta có nhỏ?
8. **Dictionary:** cardinality có nhỏ so với số bản ghi?
9. **RLE:** run length có đủ dài?
10. **Block:** block size có phù hợp truy vấn và update?
11. **Metadata:** đã tính offset, checkpoint, dictionary và header?
12. **CPU:** encode/decode có làm tăng latency?
13. **Memory:** có buffer tạm hoặc peak memory lớn?
14. **Update amplification:** lượng dữ liệu copy/rewrite so với thay đổi logic?
15. **Correctness:** có round-trip và kiểm tra biên?
16. **Benchmark:** đã đo workload thực tế và p95/p99?

### Những điểm cần nhớ

- Nén tốt, random access nhanh và cập nhật rẻ thường là ba mục tiêu cạnh tranh.
- Fixed-width bit packing phù hợp khi miền giá trị hẹp và ổn định.
- Varint tiết kiệm cho số nhỏ nhưng cần offset/checkpoint để random access.
- Delta encoding rất hợp dãy tăng có khoảng cách nhỏ; checkpoint giới hạn prefix decode.
- Dictionary encoding giảm lặp chuỗi/category; ID width và dictionary lifecycle cần quản lý.
- RLE hiệu quả khi có run dài; prefix index giúp truy cập theo vị trí.
- Independent block compression giới hạn phạm vi giải mã và cập nhật.
- Bitmap phù hợp tập dày; Roaring chọn container theo mật độ từng chunk.
- Metadata tăng nhẹ có thể giảm đáng kể thời gian truy cập.
- Hãy đo payload cộng metadata, CPU, latency và chi phí cập nhật trên workload thật.

**Kết luận:** Biểu diễn gọn không chỉ là giảm số byte. Fixed-width packing giữ random access và sửa một trường nhanh khi miền giá trị ổn định; varint, delta, dictionary và RLE có thể nén tốt hơn nhưng cần index hoặc checkpoint để truy cập ngẫu nhiên. Block compression giới hạn lượng dữ liệu phải giải mã và ghi lại, còn bitmap/Roaring phù hợp cho tập ID nguyên. Hãy chọn codec theo phân bố dữ liệu, kiểu truy cập và tần suất cập nhật; đo cả metadata, CPU, peak memory và latency trước khi quyết định.
