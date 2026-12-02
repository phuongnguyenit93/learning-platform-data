# Biểu diễn gọn

## Mã hóa số nguyên có độ dài thay đổi và mã hóa chênh lệch

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES (Cấu trúc dữ liệu)**, ta học cách biểu diễn và tổ chức dữ liệu bằng mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị. Mỗi cấu trúc có bất biến, thao tác và chi phí thời gian, bộ nhớ riêng. Vì vậy, lựa chọn cấu trúc phù hợp còn phụ thuộc vào cách dữ liệu được lưu: một dãy số nguyên có thể chiếm nhiều byte nếu mọi phần tử dùng cùng độ rộng, dù phần lớn giá trị rất nhỏ.

Mã hóa số nguyên có độ dài thay đổi và mã hóa chênh lệch giúp giảm lượng dữ liệu cần lưu hoặc truyền. Chúng đặc biệt hữu ích với dãy số đã sắp xếp, mã định danh, vị trí trong tệp, dấu thời gian và danh sách kề của đồ thị. Đổi lại, việc giải mã và truy cập ngẫu nhiên có thể phức tạp hơn. Muốn dùng đúng, cần hiểu rõ định dạng byte, bất biến của dãy và chi phí phát sinh.

## 1. Hai ý tưởng cần phân biệt

**Mã hóa số nguyên có độ dài thay đổi** (variable-length integer, thường gọi là *varint*) biểu diễn một số nguyên bằng số byte phụ thuộc vào độ lớn của nó. Số nhỏ dùng ít byte; số lớn dùng nhiều byte. Giá trị logic không thay đổi.

**Mã hóa chênh lệch** (delta coding hoặc difference coding) biến một dãy số thành giá trị đầu tiên và các hiệu giữa những phần tử liên tiếp. Nếu dãy tăng chậm, các hiệu thường nhỏ hơn nhiều so với giá trị gốc.

Hai kỹ thuật có thể kết hợp: trước tiên biến dãy số đã sắp xếp thành các khoảng cách, sau đó mã hóa từng khoảng cách bằng varint. Cũng cần phân biệt *delta coding* với **mã Elias delta**. Elias delta là một mã tiền tố để mã hóa một số nguyên dương; bản thân nó không biến một dãy thành các hiệu liên tiếp.

## 2. Mã hóa số nguyên có độ dài thay đổi

### 2.1. Varint cơ số 128

Một định dạng varint phổ biến chia số nguyên không dấu thành các nhóm 7 bit. Mỗi nhóm được đặt trong một byte:

- 7 bit thấp chứa dữ liệu của nhóm.
- Bit cao nhất (bit 7, mặt nạ `0x80`) là bit tiếp diễn. Bit này bằng `1` nếu còn byte tiếp theo và bằng `0` nếu đây là byte cuối.
- Nhóm ít quan trọng nhất được ghi trước. Đây là thứ tự nhóm của varint kiểu LEB128, không phải thứ tự byte big-endian thường gặp ở một số định dạng số nguyên cố định.

Ví dụ, số `300` có dạng nhị phân `100101100`. Chia từ phải sang trái thành các nhóm 7 bit:

| Nhóm | 7 bit dữ liệu | Bit tiếp diễn | Byte |
|---|---|---:|---|
| Nhóm đầu | `0101100` (44) | 1 | `10101100` = `0xAC` |
| Nhóm cuối | `0000010` (2) | 0 | `00000010` = `0x02` |

Vì vậy, varint của `300` là hai byte `AC 02`. Khi giải mã, lấy `0xAC & 0x7F = 44`, sau đó lấy `0x02 & 0x7F = 2` và dịch trái nhóm thứ hai 7 bit:

\[
44 + (2 \ll 7) = 44 + 256 = 300.
\]

Một ví dụ lớn hơn: `624485` được mã hóa thành `E5 8E 26`. Mỗi byte đóng góp 7 bit dữ liệu; bit tiếp diễn cho biết bộ giải mã cần đọc tiếp hay đã đến cuối số.

Với số nguyên không dấu `n`, số byte cần thiết là:

\[
\max\left(1,\left\lceil\frac{\operatorname{bit\_length}(n)}{7}\right\rceil\right).
\]

Do đó, một byte biểu diễn được các giá trị từ `0` đến `127`; hai byte biểu diễn được đến `2^14 - 1`. Với số nguyên 64 bit không dấu, tối đa cần 10 byte. Ở byte thứ 10 chỉ còn một bit dữ liệu hợp lệ, vì vậy bộ giải mã phải kiểm tra tràn số thay vì chấp nhận mọi chuỗi byte có bit tiếp diễn.

### 2.2. Mã hóa và giải mã

Quy trình mã hóa một số không dấu:

1. Lấy 7 bit thấp bằng phép AND với `0x7F`.
2. Nếu phần còn lại sau khi dịch phải 7 bit vẫn khác 0, đặt bit tiếp diễn và ghi byte.
3. Lặp lại với phần còn lại.
4. Ghi nhóm cuối cùng với bit tiếp diễn bằng 0.

Khi giải mã, đọc từng byte, tách 7 bit dữ liệu, dịch nhóm đó theo vị trí của nó rồi OR vào kết quả. Dừng khi gặp byte có bit tiếp diễn bằng 0.

```python
def encode_uvarint(value: int, max_bits: int = 64) -> bytes:
    """Mã hóa số nguyên không dấu tối đa max_bits bit, nhóm thấp trước."""
    if max_bits < 1:
        raise ValueError("max_bits phải dương")
    if value < 0:
        raise ValueError("uvarint chỉ nhận số không âm")
    if value >= (1 << max_bits):
        raise OverflowError("giá trị vượt quá giới hạn bit")

    encoded = bytearray()
    while value >= 0x80:
        encoded.append((value & 0x7F) | 0x80)
        value >>= 7
    encoded.append(value)
    return bytes(encoded)


def decode_uvarint(data: bytes, offset: int = 0, max_bits: int = 64):
    """Trả về (giá trị, vị trí byte kế tiếp), có kiểm tra dữ liệu lỗi."""
    if max_bits < 1 or offset < 0:
        raise ValueError("max_bits hoặc offset không hợp lệ")

    value = 0
    max_bytes = (max_bits + 6) // 7

    for group in range(max_bytes):
        if offset >= len(data):
            raise ValueError("varint bị cắt cụt")

        byte = data[offset]
        offset += 1
        payload = byte & 0x7F
        remaining_bits = max_bits - 7 * group

        if payload >= (1 << remaining_bits):
            raise OverflowError("giá trị vượt quá giới hạn bit")
        if group > 0 and payload == 0 and (byte & 0x80) == 0:
            raise ValueError("biểu diễn varint không tối giản")

        value |= payload << (7 * group)
        if (byte & 0x80) == 0:
            return value, offset

    raise OverflowError("varint có quá nhiều byte hoặc không có byte kết thúc")
```

Hàm giải mã nhận `offset` để có thể đọc nhiều số liên tiếp trong cùng một vùng byte. Kết quả trả về gồm giá trị và vị trí bắt đầu của số kế tiếp. Bộ giải mã cũng cần xử lý dữ liệu không đầy đủ, số vượt giới hạn bit và biểu diễn dài hơn mức cần thiết. Những kiểm tra này quan trọng khi đọc tệp hoặc gói tin do nguồn bên ngoài tạo ra.

### 2.3. Số nguyên có dấu

Varint cơ bản ở trên dành cho số không dấu. Nếu áp dụng trực tiếp cho số âm theo biểu diễn bù hai 64 bit, một số âm có thể cần đủ 10 byte dù độ lớn của nó nhỏ. Một cách phổ biến để xử lý là **ZigZag encoding**: ánh xạ số nguyên có dấu sang số nguyên không dấu sao cho các số gần 0, ở cả hai phía, có mã nhỏ.

Với số nguyên `x`:

\[
Z(x)=\begin{cases}
2x & x\geq 0,\\
-2x-1 & x<0.
\end{cases}
\]

Một vài giá trị đầu tiên:

| Số có dấu | Giá trị ZigZag |
|---:|---:|
| 0 | 0 |
| -1 | 1 |
| 1 | 2 |
| -2 | 3 |
| 2 | 4 |

Giải mã số không dấu `u` bằng `u // 2` nếu `u` chẵn, hoặc `-(u // 2) - 1` nếu `u` lẻ.

```python
def zigzag_encode(value: int) -> int:
    return 2 * value if value >= 0 else -2 * value - 1


def zigzag_decode(value: int) -> int:
    if value < 0:
        raise ValueError("giá trị ZigZag phải không âm")
    return value // 2 if value % 2 == 0 else -(value // 2) - 1


def encode_svarint(value: int) -> bytes:
    return encode_uvarint(zigzag_encode(value))
```

ZigZag chỉ là bước ánh xạ; phần byte vẫn được xử lý bằng varint. Khi dùng một định dạng có sẵn, cần kiểm tra chính xác định dạng đó quy định số có dấu theo ZigZag, bù hai hay một quy tắc khác. Không thể giải mã đúng nếu hai phía chọn khác quy ước.

## 3. Mã hóa chênh lệch cho dãy số

### 3.1. Từ giá trị tuyệt đối sang khoảng cách

Cho dãy không giảm:

\[
x_0, x_1, \ldots, x_{n-1}.
\]

Mã hóa chênh lệch lưu phần tử đầu tiên và hiệu giữa hai phần tử liên tiếp:

\[
d_0=x_0,\qquad d_i=x_i-x_{i-1}\quad (i\geq 1).
\]

Ví dụ:

| Vị trí | Dãy gốc `x` | Dãy chênh lệch `d` |
|---:|---:|---:|
| 0 | 100 | 100 (giá trị đầu) |
| 1 | 103 | 3 |
| 2 | 109 | 6 |
| 3 | 110 | 1 |
| 4 | 130 | 20 |

Dãy `[100, 103, 109, 110, 130]` trở thành `[100, 3, 6, 1, 20]`. Khôi phục bằng tổng tiền tố:

\[
x_i=\sum_{j=0}^{i}d_j.
\]

Nếu các phần tử tăng nghiêm ngặt thì mọi hiệu sau phần tử đầu đều dương. Nếu dãy chỉ không giảm, hiệu có thể bằng 0 khi hai phần tử liên tiếp bằng nhau. Nếu dãy không được sắp xếp, hiệu có thể âm; khi đó cần mã hóa hiệu có dấu, chẳng hạn bằng ZigZag trước khi dùng varint.

### 3.2. Kết hợp delta coding với varint

Sau khi tạo dãy chênh lệch, mã hóa từng số bằng varint. Trong ví dụ trên, `100`, `3`, `6`, `1` và `20` đều nhỏ hơn `128`, nên mỗi số dùng một byte. Tổng cộng cần 5 byte cho các giá trị đã mã hóa. Nếu lưu 5 giá trị gốc bằng số nguyên cố định 32 bit, cần 20 byte, chưa tính chi phí phụ của định dạng lưu trữ.

```python
def encode_sorted_nonnegative(values) -> bytes:
    """Mã hóa dãy số nguyên không âm, không giảm: giá trị đầu + các hiệu."""
    iterator = iter(values)
    try:
        previous = next(iterator)
    except StopIteration:
        return b""

    if previous < 0:
        raise ValueError("giá trị phải không âm")

    encoded = bytearray(encode_uvarint(previous))
    for current in iterator:
        gap = current - previous
        if gap < 0:
            raise ValueError("dãy đầu vào phải được sắp xếp không giảm")
        encoded.extend(encode_uvarint(gap))
        previous = current
    return bytes(encoded)


def decode_sorted_nonnegative(data: bytes) -> list[int]:
    """Khôi phục dãy đã mã hóa bằng giá trị đầu và các hiệu không âm."""
    if not data:
        return []

    current, offset = decode_uvarint(data)
    values = [current]
    while offset < len(data):
        gap, offset = decode_uvarint(data, offset)
        current += gap
        values.append(current)
    return values


original = [100, 103, 109, 110, 130]
packed = encode_sorted_nonnegative(original)
assert decode_sorted_nonnegative(packed) == original
```

Hàm minh họa giả định đầu vào là dãy số nguyên không âm và không giảm. Kiểm tra thứ tự là một phần của hợp đồng hàm: nếu đầu vào vi phạm điều kiện, mã hóa phải báo lỗi thay vì âm thầm tạo dữ liệu không thể giải mã theo quy tắc này. Trong ứng dụng thực tế, cũng cần lưu số phần tử hoặc ranh giới khối nếu định dạng tệp không cung cấp thông tin đó ở nơi khác.

### 3.3. Khi nào chênh lệch có ích?

Kỹ thuật này hiệu quả khi các giá trị kế tiếp gần nhau. Một danh sách ID tăng đều, vị trí byte trong tệp, số thứ tự sự kiện hoặc dấu thời gian đã sắp xếp thường có khoảng cách nhỏ. Khi mã hóa các khoảng cách nhỏ bằng varint, nhiều phần tử chỉ cần một byte.

Nếu các giá trị phân bố rời rạc, khoảng cách có thể lớn và cần nhiều byte. Khi đó delta coding có thể không tiết kiệm đáng kể, thậm chí tốn thêm chi phí nếu phải lưu chỉ mục hoặc điểm khôi phục. Với dãy thay đổi quanh một xu hướng tuyến tính, có thể tiếp tục mã hóa **hiệu của các hiệu** (delta-of-delta). Cách này phù hợp với một số chuỗi dấu thời gian đều đặn, nhưng cần đánh giá phân bố dữ liệu và quy tắc mã hóa số âm.

## 4. Mã Elias delta: một khái niệm có tên gần giống

Mã Elias delta cũng là một mã độ dài thay đổi cho số nguyên dương, nhưng nó hoạt động khác với mã hóa chênh lệch của một dãy. Với số nguyên dương `n`:

1. Viết `n` ở dạng nhị phân và gọi `L` là số bit của biểu diễn đó.
2. Mã hóa `L` bằng mã Elias gamma.
3. Bỏ bit `1` đầu tiên của biểu diễn nhị phân `n`, rồi nối phần còn lại vào sau mã của `L`.

Ví dụ `n = 13` có dạng nhị phân `1101`, nên `L = 4`. Mã Elias gamma của `4` là `00100`. Bỏ bit `1` đầu tiên của `1101` còn `101`; nối hai phần lại được mã Elias delta `00100101`.

Mã Elias delta hữu ích trong một số bộ mã hóa số nguyên dùng cho nén dữ liệu, chẳng hạn khi mã hóa các khoảng cách đã tạo ra từ một danh sách tăng dần. Tuy nhiên, bản thân mã Elias delta không thực hiện phép trừ giữa các phần tử liên tiếp. Khi đọc tài liệu kỹ thuật, hãy xem ngữ cảnh để biết từ “delta” đang chỉ phép biến đổi dãy hay tên của một mã tiền tố cụ thể.

## 5. Ảnh hưởng đến cấu trúc dữ liệu và thao tác truy cập

Các cách biểu diễn gọn có thể giảm bộ nhớ, nhưng làm thay đổi cách thao tác với dữ liệu:

- **Mảng hoặc danh sách ID đã sắp xếp:** delta coding kết hợp varint phù hợp khi thường đọc tuần tự và các khoảng cách nhỏ. Ví dụ điển hình là danh sách bài viết chứa một từ khóa trong hệ thống tìm kiếm.
- **Danh sách kề của đồ thị:** nếu ID đỉnh kề được lưu theo thứ tự tăng, có thể mã hóa khoảng cách giữa các ID. Cần giải mã danh sách khi thuật toán duyệt các cạnh.
- **Chỉ mục và vị trí trong tệp:** các offset tăng dần có thể được lưu bằng khoảng cách. Một bảng điểm khôi phục giúp tìm vị trí gần phần tử cần đọc.
- **Bảng băm hoặc cấu trúc cập nhật ngẫu nhiên:** varint có độ dài không cố định khiến vị trí bản ghi phía sau có thể thay đổi khi một giá trị cần thêm hoặc bớt byte. Vì vậy, cấu trúc cần cập nhật tại chỗ thường thích hợp hơn với trường có độ rộng cố định hoặc các khối có cơ chế quản lý kích thước riêng.

Một mảng số nguyên cố định cho phép tính địa chỉ phần tử thứ `i` trực tiếp bằng công thức dựa trên chỉ số và kích thước phần tử. Với varint, cần đọc qua các byte trước đó hoặc có một bảng offset để tìm ranh giới phần tử. Với delta coding, muốn khôi phục `x_i` phải cộng các hiệu từ một giá trị gốc gần nhất.

Có thể giảm chi phí truy cập bằng cách chia dãy thành các khối. Mỗi khối lưu một giá trị tuyệt đối làm **điểm khôi phục** (checkpoint), sau đó lưu các hiệu trong khối. Để đọc phần tử thứ `i`, tìm khối chứa nó, lấy giá trị gốc của khối rồi giải mã tối đa số phần tử còn lại trong khối. Khối nhỏ giúp truy cập nhanh hơn nhưng cần nhiều checkpoint; khối lớn tiết kiệm bộ nhớ phụ nhưng tốn nhiều phép giải mã hơn.

## 6. Độ phức tạp thời gian và bộ nhớ

Gọi `k` là số byte varint của một số nguyên. Với số không dấu `n`, `k` tăng theo số bit của `n`, xấp xỉ `ceil(bit_length(n) / 7)` và ít nhất là 1.

| Thao tác | Thời gian | Bộ nhớ phụ / lưu trữ |
|---|---|---|
| Mã hóa một số bằng varint | `O(k)` | `O(k)` byte đầu ra; `O(1)` phụ nếu ghi theo luồng |
| Giải mã một số bằng varint | `O(k)` | `O(1)` phụ |
| Mã hóa dãy `n` phần tử bằng delta + varint | `O(n + tổng số byte đầu ra)` | Đầu ra tỷ lệ với số byte đã mã hóa; có thể xử lý theo luồng |
| Giải mã toàn bộ dãy | `O(n + tổng số byte đầu vào)` | `O(n)` nếu giữ dãy khôi phục; `O(1)` phụ nếu chỉ phát từng phần tử |
| Truy cập phần tử thứ `i` không có checkpoint | `O(i)` phép giải mã hiệu trong trường hợp phải đi từ đầu | `O(1)` phụ |
| Truy cập với checkpoint mỗi `B` phần tử | `O(B)` phép giải mã sau khi tìm được khối | Khoảng `O(n/B)` checkpoint |

Với số nguyên có độ rộng tối đa cố định, chẳng hạn 64 bit, số byte varint bị chặn trên bởi 10; vì thế chi phí mã hóa hoặc giải mã một số cũng bị chặn trên bởi một hằng số trong mô hình này. Với số nguyên có độ dài tùy ý, cần xét số nhóm byte thực tế.

Khi so sánh với số nguyên cố định, đừng chỉ so số byte của dữ liệu. Hãy tính thêm checkpoint, bảng offset, số phần tử, căn chỉnh bộ nhớ, chi phí giải mã và cách cập nhật. Một biểu diễn tiết kiệm dung lượng trên đĩa có thể làm thao tác truy cập trong bộ nhớ chậm hơn.

## 7. Những lỗi thiết kế thường gặp

1. **Nhầm bit tiếp diễn:** trong varint kiểu LEB128, bit cao bằng `1` nghĩa là còn byte tiếp theo; byte có bit cao bằng `0` mới kết thúc số.
2. **Không kiểm tra tràn số:** dữ liệu có thể chứa quá nhiều nhóm hoặc có bit vượt độ rộng mà ứng dụng hỗ trợ. Bộ giải mã cần giới hạn số byte và số bit.
3. **Không xử lý dữ liệu bị cắt:** nếu luồng kết thúc khi bit tiếp diễn vẫn bằng `1`, số đó chưa hoàn chỉnh.
4. **Không thống nhất quy ước có dấu:** ZigZag, bù hai và các quy tắc khác không thể thay thế tùy ý cho nhau.
5. **Áp dụng delta coding cho dãy chưa sắp xếp:** hiệu âm làm sai giả định rằng khoảng cách là số không dấu. Hãy sắp xếp khi bài toán cho phép, hoặc dùng cách mã hóa hiệu có dấu phù hợp.
6. **Quên chi phí truy cập ngẫu nhiên:** giải mã tuần tự rất gọn, nhưng đọc một phần tử ở giữa có thể phải giải mã từ đầu. Hãy cân nhắc checkpoint hoặc khối độc lập.
7. **Không xác định ranh giới dữ liệu:** khi nối nhiều varint, bit tiếp diễn giúp tìm ranh giới từng số, nhưng định dạng vẫn cần quy định điểm kết thúc của dãy hoặc số phần tử.

## 8. Cách lựa chọn

Chọn varint khi dữ liệu có nhiều số nhỏ, cần lưu hoặc truyền tuần tự và chấp nhận giải mã theo từng byte. Chọn delta coding khi dãy đã có thứ tự và khoảng cách giữa các giá trị thường nhỏ. Kết hợp cả hai khi đặc điểm dữ liệu đáp ứng đồng thời hai điều kiện đó.

Nếu ứng dụng cần truy cập ngẫu nhiên thường xuyên, cập nhật từng phần tử hoặc tính địa chỉ trực tiếp, hãy cân nhắc số nguyên cố định, chia khối, checkpoint hay bảng offset. Với dữ liệu dấu thời gian gần đều, thử delta-of-delta; với khoảng cách dương cần một mã tiền tố khác, có thể đánh giá Elias gamma hoặc Elias delta. Quyết định cuối cùng nên dựa trên dữ liệu thực tế và phép đo cả dung lượng lẫn thời gian đọc, ghi, giải mã.

Điểm cốt lõi là biểu diễn gọn phải giữ nguyên bất biến mà cấu trúc dữ liệu dựa vào. Varint thay đổi số byte cần cho từng số; delta coding thay đổi giá trị được lưu bằng cách dựa vào phần tử trước. Hiểu rõ hai lớp biến đổi này giúp ta chọn cách lưu trữ phù hợp với thao tác của bài toán, thay vì chỉ tối ưu số byte một cách tách rời.
