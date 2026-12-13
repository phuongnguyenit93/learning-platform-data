# Dữ liệu có độ dài cố định và độ dài thay đổi

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **kích thước cố định** và **kích thước thay đổi** ở cấp giá trị, bản ghi, mảng và thông điệp dữ liệu.
- Giải thích tác động của kích thước phần tử đến **bố trí bộ nhớ (memory layout)**, cách truy cập, chi phí cập nhật và tính cục bộ.
- Mô tả các kỹ thuật lưu dữ liệu có độ dài thay đổi: **trường độ dài (length prefix)**, **dấu phân cách**, **bảng offset** và **tham chiếu đến vùng dữ liệu ngoài**.
- Thiết kế định dạng nhị phân đơn giản có **header cố định, payload biến độ dài**, xác thực độ dài và giải mã chuỗi UTF-8.
- Cân nhắc AoS/SoA, xử lý theo lô, ECS và SIMD mà không đánh đồng kiểu dữ liệu với cách bố trí vật lý.
- Đưa ra quyết định dựa trên hợp đồng, mẫu truy cập và phép đo thay vì mặc định “cố định luôn nhanh hơn”.

Bài nằm trong chương **Cấu trúc lưu trữ** của **DATA_ORIENTED_PROGRAMMING**. Trong tư duy lập trình lấy dữ liệu làm trung tâm, một cấu trúc tốt phải mô tả rõ **dữ liệu là gì, được kiểm tra ra sao, ai có quyền thay đổi và được xử lý theo mẫu nào**. Việc chọn độ dài cố định hay biến đổi là một quyết định thực tế ảnh hưởng đồng thời đến khả năng hiểu hợp đồng, cấp phát, tính cục bộ bộ nhớ, xử lý theo lô và hiệu năng.

## 1. “Độ dài” có thể nói đến những thứ khác nhau

Trước khi chọn định dạng, cần nói rõ **độ dài của cái gì**:

1. **Kích thước một giá trị:** ví dụ số nguyên 32 bit có bốn byte trong một biểu diễn nhị phân đã quy định.
2. **Kích thước một bản ghi:** tổng phần lưu trữ của các trường, bao gồm cả phần đệm hoặc dữ liệu tham chiếu nếu định dạng quy định.
3. **Số phần tử của một bộ sưu tập:** có thể cố định hoặc thay đổi, độc lập với kích thước mỗi phần tử.
4. **Độ dài logic và dung lượng được cấp phát:** một mảng động có thể chứa 10 phần tử nhưng đã dành chỗ cho 16 phần tử.
5. **Độ dài văn bản:** số ký tự người dùng nhìn thấy không nhất thiết bằng số code point Unicode hay số byte trong UTF-8.

Ví dụ, một mảng có **100 số nguyên 32 bit** có số phần tử cố định và kích thước dữ liệu số cố định là **400 byte** nếu lưu liên tục, không kèm metadata. Một danh sách có thể tăng/giảm số lượng nhưng mỗi giá trị số vẫn có kích thước bốn byte trong vùng lưu trữ ấy.

Ngược lại, một bộ sưu tập gồm **100 chuỗi** có số phần tử cố định nhưng độ dài từng chuỗi biến đổi. Không thể suy ra số byte chứa ký tự chỉ từ con số 100.

**Lưu ý:** Cách lưu trữ vật lý tùy ngôn ngữ và thư viện. Ví dụ, **list** của Python lưu tham chiếu tới đối tượng; không thể suy ra danh sách 100 số nguyên Python chiếm đúng 400 byte. Con số 400 byte chỉ đúng cho một định dạng gồm 100 số nguyên 32 bit xếp sát nhau.

### 1.1. Giá trị cố định không nhất thiết tạo bản ghi cố định

Một bản ghi có hai số nguyên cố định và một chuỗi biến độ dài vẫn có phần dữ liệu biến độ dài:

~~~text
OrderLine:
  item_id       uint32       4 byte
  quantity      uint32       4 byte
  description   UTF-8        0..N byte
~~~

Nếu lưu trực tiếp cả ba trường nối tiếp nhau, kích thước bản ghi sẽ phụ thuộc **description**. Nếu bản ghi chỉ giữ một **offset** hoặc một tham chiếu tới chuỗi ở vùng khác, phần bản ghi bên ngoài có thể có kích thước cố định, nhưng **tổng dữ liệu mà bản ghi dẫn tới vẫn có kích thước biến đổi**.

Do đó, khi nói một cấu trúc “fixed-size”, hãy xác định đang nói đến **header**, **slot của mỗi bản ghi**, hay **toàn bộ dữ liệu được tham chiếu**.

## 2. Dữ liệu có độ dài cố định

Dữ liệu có độ dài cố định là dữ liệu mà mỗi đơn vị lưu trữ trong một định dạng được quy định chiếm số byte xác định trước.

Ví dụ trong một định dạng nhị phân giả định:

| Trường | Kiểu biểu diễn | Kích thước |
|---|---|---:|
| Mã thiết bị | unsigned 32-bit | 4 byte |
| Nhiệt độ × 100 | signed 16-bit | 2 byte |
| Trạng thái | unsigned 8-bit | 1 byte |
| Cờ | unsigned 8-bit | 1 byte |
| **Tổng phần dữ liệu** | | **8 byte** |

Nếu các bản ghi được mã hóa liên tục theo định dạng đúng 8 byte/bản ghi, bản ghi thứ **i** bắt đầu tại:

\[
\mathrm{offset}(i) = \mathrm{base} + i \times 8
\]

Trong đó, **i** là chỉ số bắt đầu từ 0, **base** là vị trí bắt đầu dãy. Nếu mỗi bản ghi có cùng bước nhảy (stride), hệ thống có thể tính vị trí cần truy cập trực tiếp mà không phải duyệt các bản ghi trước.

### 2.1. Lợi ích thường gặp

- **Dễ tính địa chỉ:** biết vị trí phần tử từ chỉ số và stride.
- **Dễ duyệt theo lô:** các trường cùng định dạng có thể được xử lý bằng vòng lặp đều đặn.
- **Ít metadata về độ dài:** không cần lưu trường độ dài riêng cho từng giá trị nếu định dạng đã quy định.
- **Có thể thuận lợi cho cache:** khi các bản ghi hoặc cột dữ liệu được đặt liên tục và truy cập tuần tự.
- **Giới hạn bộ nhớ dự đoán được:** biết số phần tử thì tính được kích thước phần dữ liệu của một vùng lưu trữ cố định.

Tuy nhiên, một bản ghi có kích thước cố định không tự bảo đảm dữ liệu nằm liên tiếp trong bộ nhớ. Một danh sách **con trỏ đến các bản ghi rời rạc** vẫn có thể khiến CPU phải truy cập ngẫu nhiên.

### 2.2. Nhược điểm và giới hạn

- Một trường có giá trị ngắn có thể **lãng phí chỗ** nếu được cấp một ô cố định rất dài.
- Một trường vượt quá ô lưu trữ sẽ phải **báo lỗi, cắt bớt hoặc lưu ngoài**, tùy hợp đồng.
- Thay đổi sơ đồ bản ghi có thể làm thay đổi stride và ảnh hưởng tới tính tương thích.
- Những cấu trúc trong RAM được trình biên dịch sắp xếp tự động có thể có **padding và alignment**, không nhất thiết bằng tổng số byte lý thuyết của các trường.

Ví dụ, nếu tên nhân viên được lưu vào ô đúng 64 byte thì tên hai byte vẫn chiếm cả ô, còn tên UTF-8 dài hơn 64 byte cần một chính sách cụ thể. Cắt tùy tiện 64 byte có thể làm gãy một chuỗi UTF-8 tại giữa ký tự nhiều byte.

### 2.3. Kích thước logic và alignment trong bộ nhớ

**Alignment** là yêu cầu hoặc ưu tiên đặt dữ liệu ở địa chỉ phù hợp với cách CPU và ABI truy cập. Trình biên dịch có thể chèn **padding** giữa các trường hoặc ở cuối bản ghi để mỗi phần tử mảng được căn chỉnh đúng.

~~~text
Ví dụ minh họa một struct trong bộ nhớ:

field A: uint8    [A]                 1 byte
padding           [·][·][·]          3 byte
field B: uint32   [B][B][B][B]       4 byte
--------------------------------------------
Tổng minh họa:                       8 byte

Không phải mọi ngôn ngữ, ABI hoặc khai báo đều dùng layout trên.
~~~

Vì vậy, không dùng **sizeof một struct trong RAM** làm định dạng gửi qua mạng nếu không định nghĩa rõ layout, thứ tự byte, alignment và phiên bản. Mã hóa theo một chuẩn nhị phân cụ thể thường đáng tin cậy hơn việc sao chép thẳng vùng nhớ đối tượng sang tệp.

## 3. Dữ liệu có độ dài thay đổi

Dữ liệu có độ dài thay đổi không chiếm một số byte cố định cho mọi giá trị. Ví dụ:

- Chuỗi UTF-8 và nội dung văn bản.
- Mảng gồm số phần tử khác nhau ở mỗi bản ghi.
- Nội dung JSON, tài liệu hay payload sự kiện.
- Danh sách nhãn, đường đi, tập hàng xóm của một nút đồ thị.
- Hình ảnh, âm thanh, dữ liệu nhị phân không biết trước kích thước.

Một giá trị biến độ dài cần **quy tắc xác định chỗ kết thúc**. Nếu không, trình đọc không biết byte nào thuộc giá trị hiện tại và byte nào là bắt đầu của giá trị tiếp theo.

### 3.1. Bốn cách mã hóa phổ biến

| Cách biểu diễn | Cách biết điểm cuối | Ưu điểm | Rủi ro/đánh đổi |
|---|---|---|---|
| **Dấu phân cách** | Tìm ký tự kết thúc như newline | Dễ đọc, phù hợp văn bản từng dòng | Cần escaping nếu dấu phân cách có thể xuất hiện trong dữ liệu |
| **Giá trị canh gác (sentinel)** | Tìm một giá trị đặc biệt, ví dụ byte 0 | Có thể đơn giản cho một số giao thức | Không phù hợp nếu dữ liệu chứa sentinel hoặc phải escape |
| **Length prefix** | Đọc độ dài trước, sau đó đọc đúng số byte | Dễ bỏ qua trường và kiểm tra kích thước | Phải kiểm tra giá trị độ dài, endian và giới hạn |
| **Offset table** | Dùng vị trí bắt đầu/kết thúc của mỗi giá trị | Thuận lợi cho truy cập ngẫu nhiên theo chỉ số | Thêm metadata và cần duy trì offsets nhất quán |

Không có một phương án phù hợp cho mọi dữ liệu. Dữ liệu dạng văn bản dòng có thể dùng newline; gói nhị phân thường phù hợp length prefix; một cột chứa hàng triệu chuỗi có thể phù hợp offset table và một vùng byte liên tục.

### 3.2. Dấu phân cách và escaping

Một tệp:

~~~text
An
Bình
Chi
~~~

có thể được hiểu là ba dòng, mỗi dòng chứa một tên. Nhưng nếu một giá trị tên chứa ký tự newline, định dạng phải quy định cách trích dẫn hoặc escaping. CSV có quy tắc quoting riêng; không thể chỉ thực hiện chia chuỗi ở mọi dấu phẩy nếu dữ liệu có dấu phẩy nằm trong dấu ngoặc kép.

Định dạng dòng dễ truyền phát tuần tự nhưng truy cập trực tiếp “dòng thứ 500.000” thường phải duyệt hoặc có chỉ mục bổ sung.

### 3.3. Length prefix

Một chuỗi UTF-8 có thể được mã hóa:

~~~text
| độ dài nội dung (4 byte) | nội dung UTF-8 (N byte) |
| N = 5                   | "chào"                |
~~~

**“chào”** có bốn code point Unicode trong cách viết này nhưng chiếm năm byte UTF-8, vì ký tự **à** được mã hóa bằng nhiều byte. Vì vậy, trường độ dài trong ví dụ phải là **số byte**, không phải số ký tự.

Để giải mã, chương trình:

1. Đọc đúng bốn byte trường độ dài theo thứ tự byte đã quy định.
2. Kiểm tra độ dài không vượt giới hạn cho phép.
3. Kiểm tra đủ byte dữ liệu còn lại.
4. Đọc đúng N byte và giải mã UTF-8 theo chính sách lỗi đã thỏa thuận.

Nếu có nhiều trường nối tiếp, trình đọc có thể nhảy đến trường kế tiếp theo kích thước đã kiểm tra mà không phải tìm dấu kết thúc.

### 3.4. Offset table

Giả sử có ba tên được mã hóa UTF-8 và ghép thành một vùng dữ liệu:

~~~text
Tên:         "An"    "Bình"   "Chi"
Byte length:   2       5       3

Data:       [An][Bình][Chi]        tổng 10 byte
Offsets:    [0,  2,    7,   10]

Tên i nằm trong data[offsets[i] : offsets[i+1]].
~~~

Với **n** phần tử, bảng offsets thường có **n + 1** số nguyên, trong đó phần tử cuối đánh dấu tổng số byte của vùng dữ liệu. Đọc tên thứ hai chỉ cần hai offset rồi cắt đoạn byte tương ứng.

Offset table thường được dùng trong các biểu diễn cột có giá trị biến độ dài. Nó chuyển vấn đề “mỗi chuỗi dài bao nhiêu?” thành “mỗi chuỗi bắt đầu và kết thúc ở đâu?”.

### 3.5. Tham chiếu hoặc con trỏ đến vùng dữ liệu khác

Một bản ghi có slot cố định có thể chỉ lưu **offset + length** tới dữ liệu trong vùng khác:

~~~text
Record slots (kích thước mỗi slot cố định):

  id    payload_offset    payload_length
  101       0                 5
  102       5                12
  103      17                 3

Payload area:
  [5 byte][12 byte][3 byte]
~~~

Ưu điểm là dễ truy cập các trường bản ghi có kích thước cố định; giá trị lớn được lưu ngoài. Đổi lại, thường phải thực hiện thêm bước tra offset, quản lý vùng dữ liệu riêng và xử lý phân mảnh khi cập nhật.

**Offset trong một tệp hoặc thông điệp không phải con trỏ RAM**. Con trỏ RAM phụ thuộc tiến trình, không gian địa chỉ và vòng đời cấp phát; không nên ghi trực tiếp con trỏ vào định dạng lưu trữ hay truyền qua mạng.

## 4. Ví dụ Python: header cố định và payload biến độ dài

Một lựa chọn phổ biến là đặt các thông tin cần biết trước trong header có kích thước cố định, tiếp theo là nội dung biến độ dài.

Định dạng minh họa:

~~~text
Header (12 byte, little-endian):

  magic          4 byte    "DOP1"
  version        1 byte     phiên bản định dạng
  kind           1 byte     loại thông điệp
  flags          2 byte     hiện tại bắt buộc bằng 0
  payload_length 4 byte     số BYTE của payload

Payload:
  text           N byte    chuỗi UTF-8
~~~

Như vậy **kích thước thông điệp = 12 + N**, trong đó N thay đổi theo độ dài chuỗi.

### 4.1. Mã hóa

~~~python
import struct

HEADER = struct.Struct("<4sBBHI")
MAGIC = b"DOP1"
VERSION = 1
MAX_PAYLOAD_BYTES = 4096

assert HEADER.size == 12

def encode_message(kind: int, text: str) -> bytes:
    if not 0 <= kind <= 255:
        raise ValueError("kind phải nằm trong 0..255")
    payload = text.encode("utf-8")
    if len(payload) > MAX_PAYLOAD_BYTES:
        raise ValueError("payload quá lớn")

    header = HEADER.pack(
        MAGIC, VERSION, kind, 0, len(payload)
    )
    return header + payload

message = encode_message(2, "chào")
print(len(message))  # 17 = 12 byte header + 5 byte payload
~~~

Trong format **<4sBBHI**, dấu **<** quy định thứ tự byte little-endian và không chèn padding theo alignment bản địa. Trường **4s** chứa 4 byte; hai **B** là hai số nguyên 1 byte; **H** là 2 byte và **I** là 4 byte. Cách mã hóa này quy định rõ số byte của mỗi trường, khác với việc phụ thuộc bố trí ngẫu nhiên của đối tượng trong RAM.

### 4.2. Giải mã và kiểm tra ranh giới

~~~python
def decode_message(blob: bytes) -> tuple[int, str]:
    if len(blob) < HEADER.size:
        raise ValueError("thiếu header")

    magic, version, kind, flags, payload_length = (
        HEADER.unpack_from(blob, 0)
    )
    if magic != MAGIC:
        raise ValueError("magic không hợp lệ")
    if version != VERSION:
        raise ValueError("không hỗ trợ version này")
    if flags != 0:
        raise ValueError("flags không được hỗ trợ")
    if payload_length > MAX_PAYLOAD_BYTES:
        raise ValueError("payload vượt giới hạn")

    remaining = len(blob) - HEADER.size
    if payload_length != remaining:
        raise ValueError("độ dài khai báo không khớp dữ liệu")

    payload = blob[HEADER.size:]
    try:
        return kind, payload.decode("utf-8")
    except UnicodeDecodeError as error:
        raise ValueError("payload không phải UTF-8 hợp lệ") from error

assert decode_message(encode_message(2, "chào")) == (2, "chào")
~~~

Những kiểm tra trên có ý nghĩa:

- Không dùng độ dài chưa được kiểm chứng để cấp phát bộ đệm vô hạn.
- Không đọc vượt phần dữ liệu đã nhận.
- Không âm thầm chấp nhận phần byte dư khi hợp đồng yêu cầu chính xác một thông điệp.
- Không giải mã nội dung sai định dạng.

Ví dụ này minh họa **một thông điệp đã được nạp đầy đủ vào bộ nhớ**. Khi đọc từ socket theo luồng, một lần **read** có thể trả về ít byte hơn mong đợi; cần cơ chế đọc cho đến khi đủ header và payload, đồng thời giới hạn bộ đệm và xử lý EOF/timeout. Không được giả định một lần đọc mạng tương ứng một thông điệp hoàn chỉnh.

Trong ngôn ngữ dùng số nguyên có giới hạn, cần kiểm tra phép cộng **header_size + payload_length** tránh tràn số trước khi cấp phát hoặc tính địa chỉ. Đọc độ dài từ dữ liệu chưa tin cậy luôn cần kiểm tra theo số byte còn lại.

## 5. Ví dụ Python: lưu chuỗi biến độ dài trong vùng byte liên tục

Khi có nhiều giá trị chuỗi, có thể gom bytes và offsets thành hai vùng riêng. Đây là một biểu diễn rất gần với cách các định dạng dạng cột xử lý trường biến độ dài.

~~~python
def pack_strings(values: list[str]) -> tuple[bytes, tuple[int, ...]]:
    data = bytearray()
    offsets = [0]
    for value in values:
        encoded = value.encode("utf-8")
        data.extend(encoded)
        offsets.append(len(data))
    return bytes(data), tuple(offsets)

def get_string(
    data: bytes, offsets: tuple[int, ...], index: int
) -> str:
    if not 0 <= index < len(offsets) - 1:
        raise IndexError("index ngoài phạm vi")
    start, end = offsets[index], offsets[index + 1]
    if not 0 <= start <= end <= len(data):
        raise ValueError("offset không hợp lệ")
    return data[start:end].decode("utf-8")

payload, offsets = pack_strings(["An", "Bình", "Chi"])

print(offsets)                    # (0, 2, 7, 10)
print(get_string(payload, offsets, 1))  # Bình
~~~

Ở đây:

- **payload** chứa bytes của mọi chuỗi nối tiếp nhau.
- **offsets** cho phép truy cập trực tiếp vùng byte của giá trị thứ **i**.
- **bytes** và **tuple** không cho sửa cấu trúc theo API thông thường, giúp snapshot kết quả ổn định.
- Dữ liệu đầu vào là danh sách có thể thay đổi, nhưng kết quả được tạo độc lập khỏi các thay đổi danh sách nguồn về sau.

Đối với dữ liệu không đáng tin, nên xác thực **toàn bộ bảng offsets** trước khi sử dụng: số lượng phần tử, tính không giảm, điểm đầu bằng 0, điểm cuối không vượt chiều dài payload và chính sách vùng byte thừa. Ví dụ trên mới kiểm tra ranh giới của **phần tử được truy vấn**, không phải một trình đọc tệp hoàn chỉnh.

### 5.1. Giá trị rỗng và giá trị thiếu khác nhau

Trong offset table, hai offset liên tiếp bằng nhau nghĩa là độ dài byte bằng 0:

~~~text
Offsets: [0, 2, 2, 5]

Phần tử 0: 2 byte
Phần tử 1: 0 byte  -> chuỗi rỗng
Phần tử 2: 3 byte
~~~

Điều đó **chưa biểu diễn được null/missing**. Một cột cho phép giá trị thiếu có thể cần bitmap hợp lệ, một enum trạng thái hoặc một cấu trúc phụ khác:

~~~text
Validity: [true, false, true]
Offsets:  [0,    2,     2,    5]
~~~

Trong đó phần tử thứ hai được đánh dấu **không có giá trị**, khác với một chuỗi rỗng hợp lệ. Hợp đồng cần nói rõ cách phân biệt vì việc dùng chung một biểu diễn cho cả hai trường hợp dễ gây lỗi nghiệp vụ.

## 6. Chi phí truy cập, cập nhật và phân mảnh

Độ dài cố định và biến đổi ảnh hưởng tới chi phí qua nhiều chiều:

| Công việc | Slot cố định và liên tục | Giá trị biến độ dài |
|---|---|---|
| Tìm phần tử thứ i | Tính base + i × stride, thường O(1) | Có thể O(1) với offsets, hoặc phải quét để tìm dấu phân cách |
| Duyệt tuần tự | Thường dễ dự đoán bước nhảy | Có thể vẫn tuần tự nhưng độ dài mỗi phần tử khác nhau |
| Sửa giá trị cùng kích thước | Có thể ghi đè tại chỗ khi được phép | Có thể ghi đè nếu vùng đã cấp đủ |
| Thay bằng giá trị dài hơn | Không vừa slot thì phải xử lý theo hợp đồng | Có thể phải di chuyển dữ liệu, cấp phát mới hoặc cập nhật offsets |
| Thêm phần tử | Có thể cần mở rộng dãy/slot | Có thể cần mở rộng payload và metadata |
| Bộ nhớ | Dễ dự đoán, đôi khi lãng phí padding | Lưu sát nội dung hơn, nhưng tốn offsets/length và có thể phân mảnh |

Một dãy biến độ dài **không bắt buộc** luôn chậm hơn. Nếu nó được đóng gói thành vùng byte liên tiếp và duyệt theo offsets tăng dần, CPU vẫn có thể đọc theo thứ tự. Ngược lại, dãy con trỏ đến các bản ghi cố định nằm rời rạc có thể có tính cục bộ kém.

### 6.1. Phân mảnh và quy tắc cập nhật

Giả sử payload ban đầu:

~~~text
[An][Bình][Chi]
~~~

Nếu cập nhật **An** thành một chuỗi dài hơn, dữ liệu không còn vừa hai byte cũ. Hệ thống có các lựa chọn:

1. **Dịch chuyển** bytes phía sau và cập nhật các offsets tiếp theo.
2. **Ghi giá trị mới ở vùng khác**, thay offset của bản ghi; có thể để lại vùng trống cần thu hồi.
3. **Tạo snapshot mới** với payload và offsets mới, giữ phiên bản cũ cho người đọc.
4. Dùng **các khối có dung lượng dự trữ** để giảm số lần di chuyển, đổi lại có thể lãng phí bộ nhớ.

Không có lựa chọn miễn phí. Dịch chuyển nhiều byte có chi phí CPU/băng thông; vùng trống có thể gây phân mảnh; snapshot cần bộ nhớ mới; vùng dự trữ tăng dung lượng đỉnh.

Nếu ứng dụng cập nhật rất nhiều trường biến độ dài mỗi giây, cách bố trí phù hợp có thể khác hẳn ứng dụng chỉ nạp dữ liệu một lần rồi truy vấn hàng triệu lần.

### 6.2. Khóa định danh khác vị trí lưu trữ

Khi một giá trị biến độ dài tăng kích thước và phải chuyển chỗ, offset vật lý của nó có thể đổi. Không nên dùng offset làm **ID nghiệp vụ lâu dài** trừ khi hợp đồng xác định rõ nó ổn định.

Ví dụ, một **student_id** nên độc lập với vị trí của tên học viên trong một payload bytes. Chỉ mục **student_id → offset hiện tại** có thể được xây dựng lại hoặc cập nhật khi dữ liệu được đóng gói lại.

## 7. Array of Structures (AoS) và Structure of Arrays (SoA)

Đối với các bản ghi cố định hoặc có trường biến độ dài, cách nhóm dữ liệu ảnh hưởng tới số byte CPU phải đọc.

### 7.1. AoS: gom trường theo bản ghi

~~~text
Record 0: [id0 | x0 | y0 | name_offset0]
Record 1: [id1 | x1 | y1 | name_offset1]
Record 2: [id2 | x2 | y2 | name_offset2]
~~~

AoS phù hợp khi chương trình thường cần **nhiều trường của cùng một thực thể** trong một lượt xử lý. Nếu các bản ghi thực sự nằm liên tiếp, đọc một bản ghi có thể tận dụng các trường gần nhau.

Với tên biến độ dài, bản ghi có thể chứa offset/length cố định trỏ đến vùng tên riêng. Khi cần tên, chương trình phải đọc thêm vùng phụ đó.

### 7.2. SoA: gom dữ liệu theo cột

~~~text
ids[]          [id0 | id1 | id2]
x[]            [x0  | x1  | x2 ]
y[]            [y0  | y1  | y2 ]
name_offsets[] [0   | 2   | 7   | 10]
name_bytes[]   [An][Bình][Chi]
~~~

Nếu một phép tính chỉ cần **x[]**, CPU có thể duyệt cột x thay vì tải mọi trường **id, y, name_offset**. Khi có nhiều phần tử đồng nhất, việc truy cập tuần tự là điều kiện thuận lợi cho tính cục bộ và có thể cho vector hóa.

Ngược lại, nếu một request thường xuyên lấy đủ mọi trường của một thực thể, SoA có thể cần nhiều lần truy cập tới các vùng riêng. **AoS hay SoA nên được chọn từ mẫu truy cập, không phải từ tên kiến trúc.**

### 7.3. Ví dụ cập nhật theo lô

~~~python
# Minh họa logic SoA, không phải cam kết layout số học liên tục.
positions_x = [1.0, 2.0, 3.0]
velocities_x = [0.5, 0.0, -0.5]
delta_time = 2.0

for index in range(len(positions_x)):
    positions_x[index] += velocities_x[index] * delta_time
~~~

Vòng lặp chỉ cần vị trí và vận tốc, không cần tên, ID hiển thị hoặc metadata khác. Nhưng Python **list** chứa tham chiếu tới đối tượng số; để bảo đảm dãy số liên tục, cần chọn mảng số chuyên dụng, kiểu primitive trong ngôn ngữ phù hợp hoặc thư viện xử lý vector.

**SIMD (Single Instruction, Multiple Data)** là việc thực hiện cùng phép toán trên nhiều giá trị trong một lệnh máy. Mảng số đồng nhất và liên tục thường thuận lợi hơn chuỗi hoặc bản ghi biến độ dài. Tuy nhiên, chỉ chuyển AoS thành SoA không bảo đảm mã được vector hóa; còn phụ thuộc phép toán, kiểu dữ liệu, trình biên dịch/thư viện và phần cứng.

## 8. Liên hệ với ECS, xử lý theo lô và quyền sở hữu dữ liệu

Trong **Entity-Component-System (ECS)**:

- **Entity** thường là một ID ổn định.
- **Component** chứa dữ liệu mà các system cần.
- **System** đọc và biến đổi các component liên quan.

Ví dụ, system chuyển động chỉ cần vị trí và vận tốc. Có thể lưu các component số có kích thước cố định trong những mảng hoặc chunk liên tiếp để duyệt hiệu quả, còn tên và mô tả biến độ dài đặt trong một vùng dữ liệu/chuỗi riêng.

~~~text
Component số của entity:
  entity_id[]     [E0, E1, E2, ...]
  x[]             [ ... float ... ]
  vx[]            [ ... float ... ]

Component văn bản:
  entity_id[]     [E0, E2, ...]
  offsets[]       [0, 4, 13, ...]
  name_bytes[]    [ ... UTF-8 ... ]
~~~

Không phải entity nào cũng phải có component văn bản. Cách tổ chức tách biệt giúp hệ thống di chuyển qua dữ liệu số mà không bị buộc tải những trường văn bản ít khi dùng.

Nhưng các mảng song song phải có hợp đồng đồng bộ: **x[i]** và **vx[i]** phải thuộc đúng entity, hoặc cần bảng ánh xạ entity → vị trí. Thêm/xóa entity, nén chunk và di chuyển dữ liệu có thể làm chỉ số thay đổi; ID nghiệp vụ hoặc entity ID không nên bị đồng nhất với chỉ số có thể tái sử dụng.

### 8.1. Cập nhật có kiểm soát không trái DOP

Data-Oriented Programming không đồng nghĩa “không được sửa bất kỳ byte nào”. Một system có thể **sở hữu riêng mảng số** trong pha xử lý, cập nhật tại chỗ để giảm sao chép và công bố kết quả khi pha hoàn tất.

Với dữ liệu biến độ dài, có thể dùng **builder** để ghép payload và offsets theo lô, kiểm tra tính hợp lệ rồi chuyển thành snapshot được chia sẻ chỉ đọc. Điều quan trọng là:

1. Ranh giới nào cho phép sửa?
2. Những ai còn giữ tham chiếu tới vùng có thể sửa?
3. Khi nào các offsets và payload cùng được công bố như một phiên bản nhất quán?
4. Có độc giả hoặc system khác đọc đồng thời không?

Nếu công bố offsets mới trước khi payload tương ứng hoàn tất, người đọc có thể truy cập sai vùng dữ liệu. Khi dùng nhiều luồng hoặc thiết bị, cần cơ chế đồng bộ/bộ nhớ phù hợp thay vì chỉ tin rằng danh sách “không sửa” là đủ.

## 9. Thiết kế định dạng lâu dài: phiên bản, endian và tính tương thích

Một cấu trúc trong bộ nhớ dùng để tính toán không nhất thiết là định dạng tốt để lưu tệp hoặc trao đổi qua mạng. Khi đưa định dạng ra ngoài tiến trình, cần quy định rõ:

- **Thứ tự byte (endianness):** little-endian hay big-endian cho các số nhiều byte.
- **Độ rộng kiểu:** uint16, uint32, uint64 hay biểu diễn số có độ dài biến đổi.
- **Encoding:** UTF-8 hay encoding khác; trường độ dài tính theo **byte** hay đơn vị khác.
- **Cấu trúc trường:** thứ tự, tên, giá trị bắt buộc/tùy chọn, version và các cờ dự phòng.
- **Padding/alignment:** có padding trong định dạng hay không; đừng dựa vào padding của trình biên dịch.
- **Giới hạn:** kích thước thông điệp, số lượng phần tử, tổng số byte, độ sâu lồng nhau.
- **Cách xử lý trường lạ:** từ chối, bỏ qua dựa trên length hoặc giải mã theo phiên bản mới.
- **Tính toàn vẹn:** checksum/hash khi cần phát hiện hư hỏng; biện pháp xác thực nguồn nếu dữ liệu có thể bị giả mạo.

### 9.1. Trường cố định và khả năng mở rộng

Nếu một header có 12 byte cố định, thêm một trường 4 byte vào giữa sẽ làm thay đổi vị trí các trường phía sau. Hai chương trình dùng hai phiên bản khác nhau có thể giải mã sai nếu không có version và quy tắc tương thích.

Một số giao thức dùng:

- Header cố định chứa **version + length**.
- Phần payload có các trường **type-length-value (TLV)** để có thể bỏ qua trường chưa biết.
- Mô tả schema với ID trường và quy tắc tiến hóa tương thích.

Không nên tự suy rằng có thể thêm trường tùy ý vào một bản ghi nhị phân cố định mà trình đọc cũ vẫn hiểu đúng.

### 9.2. Dữ liệu biến độ dài và phòng vệ đầu vào

Một trình đọc định dạng nhị phân phải coi các độ dài/offset lấy từ tệp hoặc mạng là dữ liệu chưa đáng tin:

1. Xác thực có đủ byte cho header.
2. Giới hạn số lượng phần tử và tổng độ dài theo chính sách tài nguyên.
3. Kiểm tra offsets không âm, không giảm và nằm trong vùng payload.
4. Với các phép toán nhân/cộng độ dài, tránh tràn số trước khi tính địa chỉ.
5. Xác thực nội dung theo encoding, schema và quy tắc miền.
6. Không tạo bộ đệm lớn chỉ vì bên gửi khai báo một giá trị độ dài bất thường.

Những kiểm tra này bảo vệ cả **tính đúng đắn**, **khả năng chịu lỗi** và **khả năng dự đoán tài nguyên**.

## 10. Chọn biểu diễn theo dạng công việc

| Tình huống | Lựa chọn khởi đầu hợp lý | Vì sao |
|---|---|---|
| Telemetry gồm nhiều phép đo số có kiểu cố định | Mảng hoặc bản ghi có stride xác định | Truy cập đều, dễ tính địa chỉ, thuận lợi xử lý theo lô |
| Một danh mục có tên/mô tả dài ngắn khác nhau | Trường biến độ dài, offset table hoặc vùng payload riêng | Giảm lãng phí ô tên cố định lớn |
| Header giao thức cần đọc trước payload | Header cố định + length prefix | Dễ phân tích giới hạn và đọc chính xác N byte |
| Nhật ký sự kiện dạng văn bản | Dòng có dấu phân cách và escaping rõ | Dễ truyền phát, kiểm tra hoặc đọc thủ công |
| Cột chuỗi được quét/tra theo chỉ số | Bytes liên tục + offsets + validity | Tách metadata khỏi dữ liệu, truy cập theo chỉ số |
| ECS cập nhật hàng triệu tọa độ | Mảng số đồng nhất; tách trường văn bản | Tăng tính cục bộ và cơ hội SIMD |
| Cơ sở dữ liệu có rất nhiều cập nhật chuỗi | Xem xét lưu ngoài, phân trang, compaction hoặc chỉ mục | Tránh phải dịch chuyển một blob quá lớn sau mỗi sửa |

Đây là những hướng lựa chọn, không phải cam kết hiệu năng. Các hệ quản trị và định dạng cột có thể dùng nén, dictionary encoding, các trang và cơ chế lưu ngoài; kiểu **VARCHAR** trong SQL chẳng hạn không quyết định một cách duy nhất cách mọi hệ quản trị bố trí byte trên đĩa.

### 10.1. Fixed-width slot cho chuỗi: khi nào hợp lý?

Một tên mã tối đa tám ký tự ASCII có thể được lưu vào slot tám byte nếu hợp đồng nói rõ chỉ cho ASCII, cách đệm và cách phân biệt ký tự đệm với nội dung thật. Nhưng với tên tiếng Việt Unicode, “tối đa tám ký tự” không đồng nghĩa “tối đa tám byte UTF-8”.

Một trường có kích thước cố định sẽ hợp lý hơn nếu **độ dài giới hạn rất nhỏ, xác định chặt, hoặc cần cập nhật tại chỗ và truy cập theo stride**. Nếu giá trị có biến thiên lớn, cấp đủ slot cho trường hợp dài nhất có thể gây lãng phí đáng kể.

### 10.2. Nén có làm biến độ dài trở lại?

Ngay cả dữ liệu có dạng logic cố định, sau khi nén mỗi khối có thể chiếm lượng byte khác nhau. Ngược lại, một cột chuỗi biến độ dài có thể được mã hóa bằng **dictionary ID cố định** và một bảng chuỗi riêng.

Vì thế, hãy tách ba tầng:

1. **Miền dữ liệu logic**: số, tên, danh sách, giá trị thiếu.
2. **Biểu diễn bộ nhớ phục vụ tính toán**: mảng số, offsets, đối tượng, chỉ mục.
3. **Biểu diễn lưu trữ/truyền tải**: nhị phân, JSON, nén, phân trang.

Không nên lấy đặc tính một tầng làm kết luận cho mọi tầng khác.

## 11. Đo hiệu năng thay vì tối ưu theo trực giác

Trước khi đổi từ bản ghi biến độ dài sang các slot cố định hoặc ngược lại, hãy xác định tải công việc đại diện:

- Có bao nhiêu phần tử và phân phối độ dài của từng trường?
- Mức chênh lệch giữa độ dài trung bình, trung vị, p95 và giá trị tối đa?
- Truy vấn là **đọc toàn bộ tuần tự**, **tra theo ID**, **đọc từng cột**, hay **cập nhật ngẫu nhiên**?
- Mỗi giây có bao nhiêu thao tác thêm/xóa/chỉnh sửa làm thay đổi độ dài?
- Có bao nhiêu phiên bản snapshot được giữ đồng thời?
- Chi phí **metadata offsets**, padding, phân mảnh và compaction là bao nhiêu?
- Tốc độ xử lý, độ trễ p95/p99, CPU, băng thông bộ nhớ và dung lượng đỉnh ra sao?

Một phép đo hợp lý phải kiểm tra cả **đường đọc** lẫn **đường ghi**. Một định dạng đưa mọi chuỗi vào vùng liên tiếp có thể quét nhanh nhưng sửa chuỗi ở giữa thường xuyên có thể tốn chi phí dịch chuyển. Một vùng lưu ngoài tránh dịch chuyển có thể khiến truy cập ngẫu nhiên tốn thêm một bước tra offset.

Các chỉ số cần quan sát tùy nền tảng gồm throughput, latency, bytes cấp phát, GC, cache miss (nếu công cụ hỗ trợ), kích thước trên đĩa và chi phí xây lại chỉ mục. Hiệu quả thật sự nằm ở **tổng công việc của chương trình**, không chỉ ở số byte của một bản ghi đơn lẻ.

## 12. Những nhầm lẫn thường gặp

### 12.1. “Số nguyên luôn chiếm bốn byte”

Sai nếu không nêu kiểu và biểu diễn. **int** của nhiều ngôn ngữ khác nhau có thể khác độ rộng; số nguyên lớn của Python còn có biểu diễn đối tượng biến kích thước. Chỉ khi hợp đồng xác định **uint32** trong một định dạng thì dữ liệu số mới được quy định là bốn byte.

### 12.2. “Một chuỗi tám ký tự UTF-8 luôn là tám byte”

Không. UTF-8 có số byte biến đổi theo code point. Ngoài ra, “ký tự người dùng nhìn thấy” còn có thể là một cụm nhiều code point. Trường độ dài khi truyền dữ liệu phải ghi rõ đơn vị.

### 12.3. “Có offset là truy cập dữ liệu luôn O(1)”

Có thể tìm điểm bắt đầu/kết thúc bằng O(1) từ bảng offsets, nhưng việc **đọc hoặc giải mã toàn bộ một chuỗi dài m byte** vẫn cần công việc tỷ lệ với m. Chi phí dựng chỉ mục và khả năng dữ liệu nằm phân tán cũng phải được tính.

### 12.4. “Bản ghi cố định sẽ luôn nhanh hơn biến độ dài”

Không nhất thiết. Bản ghi cố định có thể mang nhiều padding hoặc trường thừa; vùng biến độ dài đóng gói tốt vẫn có tính cục bộ khi duyệt. Mẫu truy cập và cách tổ chức bộ nhớ quan trọng hơn nhãn “fixed” hay “variable”.

### 12.5. “Thêm phần tử vào cuối là không bao giờ phải sao chép”

Mảng động có thể phải cấp mảng nền mới khi hết dung lượng, và định dạng lưu trữ có offsets cũng có thể phải mở rộng metadata. Chi phí khấu hao có thể thấp, nhưng không phải mọi thao tác đều không sao chép.

### 12.6. “Đã tạo snapshot bất biến thì mọi phần tử đều bất biến”

Sao chép một bộ sưu tập thường chỉ sao chép cấu trúc chứa tham chiếu. Nếu phần tử là đối tượng có thể thay đổi, nội dung bên trong vẫn có thể bị sửa. Định dạng bytes và offsets đã đóng gói có thể giúp dễ tạo snapshot ổn định, nhưng phải quản lý cả quyền sở hữu khi công bố.

### 12.7. “Dùng SoA là chắc chắn có SIMD”

SoA chỉ tạo **điều kiện thuận lợi** cho phép truy cập cột đồng nhất. SIMD còn phụ thuộc ngôn ngữ, compiler, thư viện, layout thực tế, alignment và phép toán. Trường văn bản biến độ dài thường không thể được xử lý như một vòng lặp số học SIMD đơn giản.

## 13. Bài tập vận dụng

### Bài 1. Phân biệt các loại độ dài

Cho một cấu trúc gồm 1.000 bản ghi, mỗi bản ghi có **id uint32**, **score float32** và **name UTF-8**. Hãy cho biết trường nào cố định, trường nào biến độ dài, và vì sao không thể tính kích thước toàn bộ dữ liệu chỉ từ số bản ghi.

**Gợi ý:** **id** và **score** mỗi trường bốn byte theo định dạng đã chọn; **name** có số byte biến đổi. Tổng byte còn phụ thuộc các tên, offset/length metadata và padding theo định dạng.

### Bài 2. Tính offset của dãy cố định

Một định dạng định nghĩa mỗi bản ghi là đúng **12 byte**, vùng bắt đầu tại offset **128**. Hỏi bản ghi có chỉ số **25** (đếm từ 0) bắt đầu ở offset nào?

**Đáp án:** **128 + 25 × 12 = 428**. Công thức chỉ đúng nếu stride thật sự là 12 byte và các bản ghi liên tiếp không có phần phụ xen vào.

### Bài 3. Tính bảng offsets của chuỗi

Giả sử các chuỗi UTF-8 lần lượt là **"A"**, **"chào"**, **""**, **"BC"**. Hãy lập offsets và cho biết chuỗi rỗng được biểu diễn ra sao.

**Đáp án:** Các độ dài byte là **1, 5, 0, 2**; offsets là **[0, 1, 6, 6, 8]**. Hai offset bằng nhau **6, 6** biểu diễn chuỗi rỗng; muốn biểu diễn **null** cần metadata hoặc quy tắc riêng.

### Bài 4. Bắt lỗi bộ giải mã

Một gói có header 12 byte, trường **payload_length = 5000**, nhưng hệ thống chỉ chấp nhận tối đa 4096 byte. Một gói khác khai báo payload 100 byte nhưng phần thực tế còn 70 byte. Hai gói cần được xử lý ra sao?

**Gợi ý:** Cả hai phải bị từ chối theo hợp đồng. Không cấp phát bộ đệm lớn từ giá trị chưa kiểm chứng, và không đọc vượt số byte còn lại.

### Bài 5. Chọn AoS hay SoA

Một hệ thống mô phỏng có hai triệu thực thể; trong một vòng cập nhật chỉ cần **x** và **vx**, nhưng mỗi thực thể còn có **name** dài ngắn khác nhau. Hãy đề xuất bố trí dữ liệu, giải thích lợi ích về tính cục bộ và nêu chi phí đồng bộ khi thêm/xóa entity.

**Gợi ý:** Dùng mảng số đồng nhất cho x/vx, đặt tên biến độ dài ở vùng riêng với offsets hoặc ánh xạ theo ID. Phải đảm bảo chỉ số hoặc ID liên kết đúng thực thể sau mỗi lần di chuyển dữ liệu.

### Bài 6. Chọn chiến lược cập nhật chuỗi

Một cột chứa 200.000 mô tả được đóng gói bằng payload bytes liên tục và offsets. Mô tả ở đầu cột thường xuyên bị đổi thành chuỗi dài hơn. Hãy nêu hai cách thiết kế khác nhau và đánh đổi.

**Gợi ý:** Có thể tái tạo/compaction theo lô hoặc lưu các giá trị mới ở vùng khác rồi cập nhật tham chiếu. Một cách ưu tiên đọc liên tục; cách kia có thể tối ưu cập nhật nhưng phải quản lý vùng trống và độ phân tán.

### Bài 7. Thiết kế header có thể phát triển

Một API ban đầu chứa **magic, version, payload_length**; sau này cần thêm cờ nén và checksum. Hãy giải thích vì sao không thể tự ý chèn trường vào giữa header cũ mà không thay đổi phiên bản. Đề xuất một cách tương thích hơn.

**Gợi ý:** Dùng trường version và quy tắc chiều dài header/payload rõ, hoặc một vùng extension với các trường type-length-value; trình đọc cũ chỉ được bỏ qua phần lạ khi giao thức cho phép.

### Bài 8. Đo chi phí trước khi tối ưu

Một nhóm chuyển từ chuỗi có slot cố định 256 byte sang offset table và payload bytes. Kích thước dữ liệu giảm nhiều nhưng độ trễ tra cứu theo ID tăng. Hãy nêu ít nhất ba phép đo và một giả thuyết có thể kiểm chứng.

**Gợi ý:** Đo kích thước thực tế, thời gian tra cứu, cache miss, chi phí giải mã và thời gian xây chỉ mục. Có thể việc tra thêm offsets/vùng payload hoặc dữ liệu bị phân tán làm đường đọc ngẫu nhiên chậm hơn; cần đo để xác nhận.

## Tổng kết

**Dữ liệu có độ dài cố định** giúp tính stride và vị trí truy cập dễ hơn khi các phần tử được xếp liên tiếp; **dữ liệu có độ dài thay đổi** biểu diễn giá trị dài ngắn linh hoạt nhưng cần metadata hoặc quy tắc xác định ranh giới. Length prefix, offset table, dấu phân cách và vùng dữ liệu ngoài phục vụ những nhu cầu khác nhau.

Trong **DATA_ORIENTED_PROGRAMMING**, đừng chọn cấu trúc chỉ vì một kiểu được gọi là “fixed” hoặc “variable”. Hãy xác định **hợp đồng dữ liệu**, đơn vị độ dài, giới hạn, quyền sở hữu và mẫu truy cập trước. Sau đó tổ chức trường số, trường văn bản và chỉ mục theo nhu cầu đọc/ghi; cân nhắc tính cục bộ, ECS, xử lý theo lô và SIMD bằng phép đo trên tải thực tế. Mục tiêu là thiết kế vừa **dễ suy luận, an toàn tại ranh giới dữ liệu, vừa có hiệu năng phù hợp**.
