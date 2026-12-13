# Dữ liệu không hợp lệ, giới hạn kích thước và kiểm tra tại ranh giới

Một API nhận gói dữ liệu tiến độ học tập từ ứng dụng di động. Gói có thể chứa vài chục sự kiện hợp lệ, nhưng cũng có thể bị cắt giữa chừng, chứa chuỗi UTF-8 sai, khai báo hàng tỷ bản ghi trong header hoặc mang một ID không tồn tại. Nếu chương trình **tin ngay dữ liệu đã giải mã** và cấp phát mảng theo con số do người gửi khai báo, một gói nhỏ có thể gây tốn bộ nhớ bất thường hoặc khiến hệ nhận rơi vào trạng thái sai.

Trong **tuần tự hóa** (*serialization*), mục tiêu không chỉ là biến object thành bytes và biến bytes trở lại object. Quan trọng hơn, dữ liệu đi qua một **ranh giới tin cậy** (*trust boundary*): bytes từ mạng, tệp, queue, cache, plugin hoặc một phiên bản ứng dụng khác phải được xem là **chưa đáng tin**, kể cả khi chúng có vẻ được tạo bởi cùng tổ chức.

Một pipeline vững chắc thường đi theo thứ tự:

```text
Bytes chưa đáng tin
        |
        v
Giới hạn kích thước, thời gian, số item
        |
        v
Kiểm tra framing và cấu trúc nhị phân
        |
        v
Giải mã ký tự / kiểu dữ liệu nghiêm ngặt
        |
        v
Kiểm tra schema và bất biến cục bộ
        |
        v
Kiểm tra ngữ nghĩa, ID, quyền, version
        |
        v
Dữ liệu đã chuẩn hóa, bất biến
        |
        v
Xử lý nghiệp vụ / batch / commit
```

Bài thuộc chương **Tuần tự hóa**, module **DATA_ORIENTED_PROGRAMMING**. Theo tư duy **Data Oriented Programming (DOP)**, ta biểu diễn hợp đồng dữ liệu rõ ràng, phân biệt dữ liệu thô và dữ liệu đã được xác thực, giới hạn quyền sở hữu mutation, rồi mới cân nhắc bố trí bộ nhớ, locality, SoA/ECS, xử lý theo lô hoặc SIMD. Tối ưu hiệu năng chỉ có ý nghĩa nếu đầu vào sai **không thể phá các bất biến của hệ thống**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích tại sao mọi dữ liệu đi qua ranh giới I/O đều phải được kiểm tra, không chỉ dữ liệu từ người dùng cuối.
2. Phân biệt **kiểm tra byte/frame**, **schema**, **bất biến của một record** và **ràng buộc nghiệp vụ xuyên record**.
3. Đặt giới hạn trước cấp phát: số byte frame, số record, độ dài chuỗi, độ sâu lồng nhau, số lượng field và tài nguyên tiêu thụ.
4. Nhận diện các lỗi do signedness, integer overflow, offset/length không nhất quán, frame bị cắt và trailing bytes.
5. Hiểu tại sao cần giải mã UTF-8 nghiêm ngặt thay vì âm thầm thay byte sai bằng ký tự thay thế.
6. Thiết kế chính sách cho trường thiếu, trường dư, duplicate keys, enum chưa biết, version cũ/mới và giá trị số đặc biệt.
7. Viết **Java 17** với định dạng frame nhị phân, kiểm tra header trước khi cấp phát và decode thành record bất biến.
8. Biết cách ngăn các biến thể denial-of-service qua compression ratio, độ sâu, tổng số item và thời gian xử lý.
9. Tách validation khỏi commit để tránh áp dụng nửa batch rồi mới phát hiện lỗi không thể chấp nhận.
10. Xây kiểm thử malformed inputs, fuzz/property-based testing, metrics và benchmark trên đường lỗi.

## 2. Những ranh giới tin cậy thường gặp

Một hệ có thể nhận dữ liệu từ nhiều nguồn:

| Nguồn dữ liệu | Vì sao vẫn cần kiểm tra? |
| --- | --- |
| HTTP request | Client có thể cũ, lỗi hoặc độc hại |
| Message queue | Producer khác phiên bản, retry/duplicate, schema drift |
| Database | Dữ liệu cũ, migration chưa hoàn tất, ràng buộc thiếu |
| Cache hoặc snapshot | Entry hỏng, schema không còn tương thích |
| File/import CSV/JSON | Bị cắt, sai encoding, quá lớn hoặc chứa dữ liệu giả |
| Giao tiếp service nội bộ | Bug, race, sai hợp đồng, dữ liệu bị thay trên đường truyền |
| Native/JNI/FFM boundary | Sai length, alignment, endian, lifetime |
| Plugin hoặc module bên thứ ba | Chưa có cùng mức tin cậy với core application |

**Nội bộ không đồng nghĩa hợp lệ.** Một producer có cùng codebase vẫn có thể tạo gói sai vì cấu hình khác, trạng thái chưa commit, lỗi version hoặc một field mới chưa được consumer hỗ trợ.

### 2.1. Dữ liệu đã parse chưa chắc hợp lệ

Parser JSON có thể trả một map thành công:

```json
{
  "eventId": 101,
  "completedUnits": -500,
  "courseId": 0
}
```

JSON trên có cú pháp hợp lệ, nhưng có thể vi phạm hợp đồng: `eventId` và `courseId` phải dương, `completedUnits` không được âm.

**Parsing thành công chỉ cho biết cú pháp/encoding được chấp nhận, không chứng minh dữ liệu có ý nghĩa nghiệp vụ hợp lệ.**

### 2.2. Dữ liệu hợp lệ cũng chưa chắc được phép sử dụng

```json
{
  "eventId": 101,
  "courseId": 202,
  "completedUnits": 3
}
```

Mọi trường có thể đúng kiểu và đúng miền, nhưng người gửi **không có quyền cập nhật course 202**. Authorization và kiểm tra quyền trên nguồn có thẩm quyền vẫn phải diễn ra trước commit.

Validation và authorization liên quan nhưng không thể thay thế nhau.

## 3. Bốn lớp kiểm tra cần tách bạch

### 3.1. Lớp 1: tài nguyên và framing

Trước khi tin vào nội dung:

- Tổng bytes đọc được có vượt giới hạn không?
- Header có đủ byte không?
- Magic number và version đúng không?
- `payloadLength` có hợp lệ không?
- Có đầy đủ payload theo độ dài khai báo không?
- Có bytes dư không được phép không?
- Một item có vượt giới hạn của chính nó không?

Đây là nơi chặn **input quá lớn và cấu trúc sai** càng sớm càng tốt.

### 3.2. Lớp 2: cú pháp, kiểu và encoding

Ví dụ:

- Số nguyên có nằm trong miền kiểu đích không?
- Giá trị boolean/enum hợp lệ không?
- Chuỗi có phải UTF-8 hợp lệ không?
- Trường bắt buộc có thực sự tồn tại không?
- JSON/XML/CBOR/binary field có đúng dạng không?
- Một record có bị thiếu byte hoặc chồng lấn offset không?

### 3.3. Lớp 3: bất biến cục bộ

Một sự kiện có thể yêu cầu:

```text
eventId > 0
courseId > 0
0 <= completedUnits <= assignedUnits
label UTF-8 hợp lệ
labelBytes <= 64
timestamp nằm trong phạm vi đã hỗ trợ
```

Các bất biến không cần truy vấn state bên ngoài nên được kiểm tra **ngay khi dựng value object**.

### 3.4. Lớp 4: ràng buộc xuyên record và nghiệp vụ

Ví dụ:

- ID sự kiện trong một batch không trùng.
- Tổng số đơn vị hoàn thành không vượt giới hạn của khóa học.
- `eventId` chưa được commit hoặc cùng ID có payload tương đương.
- User có quyền với `courseId`.
- Version nguồn không cũ hơn state được phép thay thế.
- Các event cùng entity có sequence đúng.

Một số kiểm tra đòi **trạng thái hiện tại của database** và phải được thực thi ở ranh giới commit, không chỉ trong bộ giải mã.

## 4. Giới hạn kích thước phải áp dụng trước cấp phát

Xét một frame đơn giản:

```text
Header:
  payloadLength = 2_000_000_000

Payload thực:
  chỉ 20 bytes
```

Nếu code làm ngay:

```java
int n = input.getInt();
byte[] payload = new byte[n];
```

thì một header chỉ 4 bytes có thể yêu cầu cấp phát lượng RAM khổng lồ. Bộ nhớ có thể hết trước khi chương trình kịp phát hiện payload thực bị cắt.

Cách đúng:

```text
Đọc header nhỏ, có kích thước cố định
        |
        v
Kiểm tra n >= 0
        |
        v
Kiểm tra n <= MAX_PAYLOAD_BYTES
        |
        v
Kiểm tra frame/protocol/version
        |
        v
Chỉ sau đó mới cấp phát tối đa n bytes
```

### 4.1. Đặt nhiều giới hạn độc lập

| Giới hạn | Ví dụ minh họa | Rủi ro nếu thiếu |
| --- | ---: | --- |
| `maxFrameBytes` | 8 KiB/frame | Payload yêu cầu RAM quá lớn |
| `maxItemsPerFrame` | 128 item | Triệu record nhỏ vẫn tốn CPU/object |
| `maxStringBytes` | 64 byte | Một chuỗi rất dài gây pressure |
| `maxDepth` | 32 mức | Cấu trúc lồng nhau quá sâu |
| `maxFieldsPerObject` | 100 field | Parse một object có vô số field |
| `maxTotalElements` | 10.000 phần tử | Nhiều collection nhỏ cộng lại cực lớn |
| `maxInflatedBytes` | 1 MiB | Compressed payload nở thành khổng lồ |
| `maxQueuedBytes` | Theo ngân sách | Nhiều frame hợp lệ vẫn làm đầy RAM |
| `maxParseTime` | Theo SLA | Input phức tạp chiếm CPU quá lâu |

**Các số chỉ là ví dụ.** Chúng phải được đặt theo kích thước bản ghi thật, SLA, API, ngân sách memory và khả năng downstream.

### 4.2. Giới hạn số record không thay giới hạn byte

Một batch 100 record với mỗi record 10 byte rất khác batch 100 record với mỗi record 10 MiB. Vì vậy:

```text
accepted =
    frameBytes <= maxFrameBytes
    AND itemCount <= maxItems
    AND every itemBytes <= maxItemBytes
    AND aggregateDecodedSize <= maxDecodedBytes
```

Một giới hạn duy nhất thường không đủ chống resource exhaustion.

### 4.3. Đơn vị và nơi áp dụng giới hạn

Cần phân biệt:

- Bytes trên wire, kể cả header.
- Bytes sau giải nén.
- Số ký tự Unicode và số byte UTF-8.
- Bytes heap giữ lâu dài.
- Bytes trong queue/in-flight.
- Số record logic sau parse.

Ví dụ `maxStringBytes=64` không có nghĩa tối đa 64 ký tự. Một số ký tự Unicode dùng nhiều byte trong UTF-8.

## 5. Signedness, overflow và tính toán offset

Giả sử record có stride 24 bytes:

```text
offset = headerBytes + index * 24
```

Nếu dùng `int`, phép nhân có thể overflow khi `index` quá lớn. Một giá trị dương cực lớn có thể trở thành số âm hoặc một số nhỏ bất thường.

**Kiểm tra điều kiện trước khi tính hoặc dùng các phép toán phát hiện overflow.**

```java
static int checkedOffset(
        int index,
        int count,
        int headerBytes,
        int strideBytes
) {
    if (index < 0 || index >= count
            || headerBytes < 0 || strideBytes <= 0) {
        throw new IllegalArgumentException("Index/layout sai");
    }

    return Math.addExact(
            headerBytes,
            Math.multiplyExact(index, strideBytes)
    );
}
```

Sau đó còn phải kiểm tra:

```text
offset <= buffer.limit
fieldBytes <= buffer.limit - offset
```

Biểu thức `fieldBytes <= limit - offset` thường an toàn hơn việc cộng `offset + fieldBytes` trước mà không kiểm tra overflow.

### 5.1. Số unsigned trong Java

Định dạng wire có thể mô tả:

```text
length: uint16
```

Nếu đọc:

```java
short value = input.getShort();
```

thì một số unsigned lớn có thể xuất hiện dưới dạng `short` âm. Phải diễn giải đúng:

```java
int length = Short.toUnsignedInt(input.getShort());
```

Tương tự, `byte` của Java là signed; có thể dùng `Byte.toUnsignedInt(...)`.

Nhưng **chuyển unsigned đúng không làm độ dài trở nên đáng tin**. Vẫn phải kiểm tra `length <= maxStringBytes` và số byte còn lại.

### 5.2. Tổng nhiều kích thước

Một frame gồm N record có độ dài thay đổi:

\[
L = H + \sum_{i=1}^N (F + s_i)
\]

Với:

- \(H\): header bytes.
- \(F\): kích thước trường cố định mỗi record.
- \(s_i\): độ dài string/payload của record thứ i.

Nếu cộng bằng kiểu quá hẹp, overflow có thể làm `L` thành giá trị nhỏ rồi qua mặt kiểm tra. Dùng `Math.addExact`/`Math.multiplyExact`, hoặc kiểm tra **ngân sách còn lại** trước mỗi lần cộng:

```text
if nextBytes > maxBytes - usedBytes:
    reject
else:
    usedBytes += nextBytes
```

Điều kiện `usedBytes` phải nằm trong `[0,maxBytes]` và `nextBytes` không âm.

## 6. Không phân bổ theo header khi chưa biết header hợp lệ

Một thứ tự xử lý frame nên là:

1. Đọc **đúng kích thước header cố định**.
2. Kiểm tra magic number để xác định đúng protocol.
3. Kiểm tra version được hỗ trợ.
4. Kiểm tra flags/reserved bits.
5. Kiểm tra count, length, giới hạn byte/item.
6. Kiểm tra quan hệ giữa count và chiều dài tối thiểu.
7. Cấp phát payload **sau khi đã xác thực kích thước**.
8. Đọc đủ byte, không chấp nhận dữ liệu bị cắt.
9. Parse từng record với bounds check riêng.
10. Bảo đảm consumer không nhận dữ liệu đã parse một nửa nếu cần all-or-nothing.

### 6.1. Header cũng có thể bị cắt

```text
Protocol yêu cầu 14 bytes header
Network trả 6 bytes rồi đóng kết nối
```

Không được coi phần còn thiếu là 0 hoặc mặc định version=1. Đó là **truncated frame** và phải trả lỗi có kiểm soát.

### 6.2. Một stream có thể chứa nhiều frame

Khi đọc TCP hoặc một file nối các frame:

```text
frame A | frame B | frame C
```

Byte cuối của frame A phải được xác định chính xác. Nếu `readFrame` đã đọc đến hết frame A, bytes còn lại có thể thuộc frame B, **không nhất thiết là trailing garbage**.

Ngược lại, nếu API quy định một request chỉ có **đúng một frame**, parser cần kiểm tra không còn bytes dư ngoài frame.

**Quy tắc trailing bytes phụ thuộc framing contract.**

## 7. Chuỗi văn bản: UTF-8 hợp lệ chưa đủ

Chuỗi byte được decode theo UTF-8 có thể gặp:

- Byte sequence sai chuẩn.
- Encoding bị cắt giữa một ký tự.
- Surrogate không hợp lệ trong chuỗi Unicode của Java.
- Ký tự điều khiển như NUL hoặc newline.
- Chuỗi trống hoặc chỉ chứa whitespace.
- Chuỗi dài hơn giới hạn byte cho phép.
- Cách viết Unicode khác nhau nhưng nhìn giống nhau.
- Ký tự confusable nếu dùng làm identifier hiển thị.

### 7.1. Vì sao không chấp nhận replacement âm thầm?

Một API giải mã có thể thay chuỗi byte sai bằng **U+FFFD**. Với văn bản hiển thị tự do, chính sách thay thế có thể được chọn có chủ đích. Nhưng với identifier, tên khóa, token hoặc metadata nghiệp vụ phải bảo toàn, replacement âm thầm có thể khiến:

- Hai input khác nhau bị gộp thành cùng giá trị.
- Hash/ID logic không khớp.
- Signature hoặc checksum trên nội dung logic bị lệch.
- Dữ liệu sai đi sâu vào storage trước khi bị phát hiện.

Khi hợp đồng yêu cầu UTF-8 chính xác, dùng decoder có:

```java
StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);
```

`REPORT` báo lỗi thay vì tự ý sửa input.

### 7.2. Byte length khác số ký tự

Ví dụ chuỗi `"Học"` gồm ba Unicode code point, nhưng số byte UTF-8 lớn hơn ba. Khi wire format giới hạn **64 bytes**, hãy đo bytes **sau encoding UTF-8**, không chỉ `String.length()`.

`String.length()` đếm **UTF-16 code units**, không phải Unicode code points và cũng không phải UTF-8 bytes.

### 7.3. Normalization là một chính sách riêng

Unicode có những biểu diễn khác nhau cho văn bản trông giống nhau, chẳng hạn ký tự có dấu ở dạng composed hoặc decomposed.

Ứng dụng phải quyết định:

- Chấp nhận và giữ nguyên bytes/text?
- Chuẩn hóa theo một dạng như NFC ở ranh giới?
- Dùng canonicalization trước khi so ID, dedup hoặc ký payload?
- Có cấm những ký tự đặc biệt trong identifier không?

**Không tự động normalize mọi dữ liệu**: với dữ liệu có chữ ký số, opaque token hoặc văn bản cần giữ chính xác bytes gốc, normalization có thể làm thay đổi ý nghĩa giao thức.

### 7.4. Ký tự điều khiển và dữ liệu nhị phân

Nếu một field là **văn bản**, có thể cấm NUL/C0 control characters. Nếu field là **binary payload**, không thể áp quy tắc văn bản lên nó; byte 0 là hợp lệ.

Mọi field phải có loại dữ liệu và chính sách riêng.

## 8. Bản ghi có kiểu không đồng nghĩa với bản ghi hợp lệ

Java record:

```java
record ProgressEvent(
        long eventId,
        long courseId,
        int completedUnits
) {}
```

chỉ thể hiện kiểu. Các giá trị:

```java
new ProgressEvent(-1L, 0L, -7)
```

vẫn tạo được record nếu constructor không kiểm tra. Muốn ngăn trạng thái bất hợp lệ tồn tại, thêm **compact constructor**:

```java
record ProgressEvent(
        long eventId,
        long courseId,
        int completedUnits
) {
    ProgressEvent {
        if (eventId <= 0 || courseId <= 0
                || completedUnits < 0) {
            throw new IllegalArgumentException(
                    "Dữ liệu tiến độ không hợp lệ"
            );
        }
    }
}
```

Khi decoder tạo `ProgressEvent`, constructor enforce bất biến cục bộ. Nhưng ràng buộc như “courseId thuộc learner này” cần truy vấn/authorization ở nơi có thẩm quyền.

### 8.1. Parse trước, commit sau

**Thiết kế rủi ro:**

```text
đọc item 1 -> ghi DB
đọc item 2 -> ghi DB
đọc item 3 -> dữ liệu sai -> reject frame
```

Nếu API hứa **all-or-nothing**, cách làm này sai vì item 1 và 2 đã được commit.

**Thiết kế rõ ràng hơn:**

```text
Đọc và validate toàn frame có giới hạn
        |
        v
List<ValidatedEvent> bất biến
        |
        v
Kiểm tra xuyên record/quyền
        |
        v
Transaction commit theo hợp đồng
```

Với stream rất lớn không thể giữ toàn bộ trong RAM, cần chiến lược **staging, chunk có checkpoint, transaction hoặc chính sách partial success** được công bố, không tự khẳng định toàn stream nguyên tử.

## 9. Duplicate field và duplicate ID

Hai loại trùng khác nhau:

**Trùng trường trong một object:**

```json
{
  "role": "student",
  "role": "admin"
}
```

Một số JSON parser cho phép trùng key và giữ giá trị đầu/cuối; parser khác có thể từ chối. Nếu tầng xác thực đọc `"student"` còn tầng thực thi đọc `"admin"`, có nguy cơ **parser differential**.

Đối với các trường có ý nghĩa quyền, tiền, định danh hoặc phiên bản, nên chọn chính sách **từ chối duplicate keys** nếu format/library cho phép, và nhất quán giữa các tầng.

**Trùng entity/event ID trong một batch:**

```text
E101: completed +1
E101: completed +1
```

Đây không phải lỗi cú pháp. Cần quy tắc nghiệp vụ:

- Duplicate trong cùng batch bị từ chối?
- Gộp về một event nếu nội dung tương đương?
- Trả `ALREADY_APPLIED` theo receipt?
- Nếu cùng ID khác payload, trả conflict?

Không nên âm thầm xử lý trùng lặp như hai event độc lập nếu hệ yêu cầu idempotency.

## 10. Versioning và trường không biết

Một protocol có thể phát triển:

```text
v1: id, amount
v2: id, amount, label
v3: id, amount, label, sourceTimestamp
```

Consumer v1 nhận frame v3. Hành vi phải được định nghĩa:

- Từ chối version không hỗ trợ.
- Chấp nhận trường mới có thể bỏ qua nếu format cho phép.
- Dùng migration từ phiên bản cũ.
- Giữ nguyên unknown fields khi chuyển tiếp, nếu cần.
- Áp default cho field cũ bị thiếu theo quy tắc rõ.

**Không tự suy** mọi unknown field đều an toàn để bỏ. Một field mới có thể thay đổi ý nghĩa bảo mật hoặc cách tính của field cũ.

### 10.1. Required/optional/default

Ba tình huống khác nhau:

```text
Trường không có mặt
Trường có mặt với null
Trường có mặt với giá trị 0 / ""
```

Một field missing không nhất thiết tương đương `0`. Đối với giới hạn học viên, default 0 có thể nghĩa là **không còn chỗ**, còn missing có thể nghĩa là **chưa có dữ liệu**.

Cần định nghĩa chính sách từng field, không để giá trị mặc định của Java hoặc serializer quyết định nghiệp vụ thay cho contract.

### 10.2. Reserved flags

Nếu header có một byte `flags`, những bit chưa được định nghĩa nên có chính sách:

- Phải bằng 0 ở v1.
- Hoặc forward-compatible nếu có cơ chế capability negotiation và đã xác định nghĩa.

Chấp nhận tùy ý nonzero flags rồi bỏ qua có thể khiến client tưởng một tính năng (nén, ký, quyền) được hỗ trợ nhưng server lại diễn giải khác.

## 11. Java 17: thiết kế một frame nhị phân có giới hạn

Ta xây protocol `DOP1` đơn giản để học cách validate:

```text
Header (14 bytes, BIG_ENDIAN):
  magic         int32    4 bytes     0x444F5031 = "DOP1"
  version       uint8    1 byte      phải bằng 1
  flags         uint8    1 byte      phải bằng 0
  itemCount     int32    4 bytes     1..128
  payloadBytes  int32    4 bytes     0..(8192-14)

Mỗi Event:
  eventId       int64    8 bytes     > 0
  amount        int32    4 bytes     0..1_000_000
  labelBytes    uint16   2 bytes     1..64
  label         UTF-8    labelBytes  strict decode

Max toàn frame: 8192 bytes
Max item/frame: 128
ID trong một frame phải duy nhất
Không cho bytes dư trong một frame
```

Các số là lựa chọn **cho ví dụ**, không phải chuẩn DOP chung. Gói format không có checksum hay chữ ký; integrity/authentication phải được xử lý bởi giao thức bảo mật hoặc cơ chế riêng nếu cần. Validate bytes không thay thế xác thực nguồn.

### 11.1. Vì sao đặt một giới hạn tối thiểu?

Mỗi record có:

```text
8 bytes eventId
4 bytes amount
2 bytes labelLength
ít nhất 1 byte label
----------------------
ít nhất 15 bytes
```

Do đó, nếu header nói có 100 record nhưng `payloadBytes=10`, có thể **từ chối ngay**, trước khi cấp phát/parse từng record.

Ngược lại, `100 * 15` chỉ là **cận dưới**, không bảo đảm payload có đủ để chứa những label thực. Parser vẫn phải kiểm tra từng record.

### 11.2. Một frame duy nhất và một stream nhiều frame

- Hàm `decode(byte[])` nhận **đúng một frame**: độ dài bytes phải khớp header.
- Hàm `readFrame(InputStream)` đọc **một frame** từ stream sau khi kiểm tra header; bytes sau đó có thể là frame tiếp theo.
- Hàm streaming không tự đọc toàn bộ socket hoặc bảo đảm giới hạn tổng số frame trong đời kết nối.

Tách hợp đồng này tránh nhầm *trailing garbage* với dữ liệu hợp lệ của frame tiếp theo.

## 12. Chương trình Java 17 hoàn chỉnh: validate trước khi cấp phát

Lưu thành **`SerializationBoundaryDemo.java`**, biên dịch và chạy trên Java 17 trở lên. Chương trình **không cần thư viện ngoài JDK**.

Nó minh họa:

1. `Event` bất biến, validate bất biến cục bộ.
2. Encoder UTF-8 chế độ `REPORT` để không thay thế ký tự sai.
3. Encoder kiểm tra tổng byte và ID trùng **trước khi cấp phát frame**.
4. Decoder kiểm tra header, frame length, count, limit, UTF-8, ID và amount.
5. `readFrame(InputStream)` kiểm tra header trước khi cấp phát payload.
6. Test round-trip, malformed length, invalid UTF-8, duplicate ID, frame bị cắt và giới hạn frame.
7. Không commit bất kỳ tác động nghiệp vụ nào khi parse thất bại.

```java
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;

public final class SerializationBoundaryDemo {
    private SerializationBoundaryDemo() {}

    private static final int MAGIC = 0x444F5031; // DOP1
    private static final byte VERSION = 1;

    private static final int HEADER_BYTES =
            Integer.BYTES + Byte.BYTES + Byte.BYTES
                    + Integer.BYTES + Integer.BYTES; // 14

    private static final int FIXED_RECORD_BYTES =
            Long.BYTES + Integer.BYTES + Short.BYTES; // 14

    private static final int MIN_RECORD_BYTES =
            FIXED_RECORD_BYTES + 1;

    private static final int MAX_FRAME_BYTES = 8192;
    private static final int MAX_ITEMS = 128;
    private static final int MAX_LABEL_BYTES = 64;
    private static final int MAX_AMOUNT = 1_000_000;

    private static final ByteOrder ORDER =
            ByteOrder.BIG_ENDIAN;

    public record Event(
            long eventId,
            String label,
            int amount
    ) {
        public Event {
            if (eventId <= 0
                    || amount < 0
                    || amount > MAX_AMOUNT) {
                throw new IllegalArgumentException(
                        "ID hoặc amount không hợp lệ"
                );
            }

            if (label == null || label.isBlank()) {
                throw new IllegalArgumentException(
                        "Label không được rỗng"
                );
            }

            if (label.codePoints()
                    .anyMatch(Character::isISOControl)) {
                throw new IllegalArgumentException(
                        "Label chứa ký tự điều khiển"
                );
            }

            int byteCount = encodeUtf8(label).length;
            if (byteCount < 1
                    || byteCount > MAX_LABEL_BYTES) {
                throw new IllegalArgumentException(
                        "Label vượt giới hạn UTF-8"
                );
            }
        }
    }

    private record Header(int count, int payloadBytes) {}

    // Không thay thế Unicode/UTF-16 bị lỗi.
    private static byte[] encodeUtf8(String value) {
        try {
            ByteBuffer buffer = StandardCharsets.UTF_8
                    .newEncoder()
                    .onMalformedInput(
                            CodingErrorAction.REPORT
                    )
                    .onUnmappableCharacter(
                            CodingErrorAction.REPORT
                    )
                    .encode(CharBuffer.wrap(value));

            byte[] bytes = new byte[buffer.remaining()];
            buffer.get(bytes);
            return bytes;
        } catch (CharacterCodingException ex) {
            throw new IllegalArgumentException(
                    "Chuỗi Unicode không hợp lệ", ex
            );
        }
    }

    // Byte sequence sai UTF-8 phải bị từ chối.
    private static String decodeUtf8(byte[] bytes) {
        try {
            return StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(
                            CodingErrorAction.REPORT
                    )
                    .onUnmappableCharacter(
                            CodingErrorAction.REPORT
                    )
                    .decode(ByteBuffer.wrap(bytes))
                    .toString();
        } catch (CharacterCodingException ex) {
            throw new IllegalArgumentException(
                    "Dữ liệu UTF-8 không hợp lệ", ex
            );
        }
    }

    // Chỉ đọc 14 bytes header và kiểm tra mọi giới hạn
    // trước khi chấp nhận payload length.
    private static Header parseHeader(
            ByteBuffer input
    ) {
        input.order(ORDER);

        if (input.remaining() < HEADER_BYTES) {
            throw new IllegalArgumentException(
                    "Header bị cắt"
            );
        }

        int magic = input.getInt();
        int version = Byte.toUnsignedInt(input.get());
        int flags = Byte.toUnsignedInt(input.get());
        int count = input.getInt();
        int payloadBytes = input.getInt();

        if (magic != MAGIC || version != VERSION
                || flags != 0) {
            throw new IllegalArgumentException(
                    "Magic/version/flags không hỗ trợ"
            );
        }

        if (count < 1 || count > MAX_ITEMS) {
            throw new IllegalArgumentException(
                    "Số record vượt giới hạn"
            );
        }

        int minPayload = Math.multiplyExact(
                count, MIN_RECORD_BYTES
        );

        if (payloadBytes < minPayload
                || payloadBytes >
                        MAX_FRAME_BYTES - HEADER_BYTES) {
            throw new IllegalArgumentException(
                    "Payload length không hợp lệ"
            );
        }

        return new Header(count, payloadBytes);
    }

    public static byte[] encode(List<Event> events) {
        Objects.requireNonNull(events, "events");

        List<Event> snapshot = List.copyOf(events);
        if (snapshot.isEmpty()
                || snapshot.size() > MAX_ITEMS) {
            throw new IllegalArgumentException(
                    "Số record không hợp lệ"
            );
        }

        List<byte[]> labels =
                new ArrayList<>(snapshot.size());

        Set<Long> ids = new HashSet<>();
        int payloadBytes = 0;

        // Validate toàn input và tính bytes trước cấp phát.
        for (Event event : snapshot) {
            if (!ids.add(event.eventId())) {
                throw new IllegalArgumentException(
                        "Trùng event ID trong frame"
                );
            }

            byte[] label = encodeUtf8(event.label());
            if (label.length < 1
                    || label.length > MAX_LABEL_BYTES) {
                throw new IllegalArgumentException(
                        "Label length không hợp lệ"
                );
            }

            int recordBytes = Math.addExact(
                    FIXED_RECORD_BYTES, label.length
            );

            payloadBytes = Math.addExact(
                    payloadBytes, recordBytes
            );

            if (payloadBytes >
                    MAX_FRAME_BYTES - HEADER_BYTES) {
                throw new IllegalArgumentException(
                        "Frame vượt giới hạn"
                );
            }

            labels.add(label);
        }

        int totalBytes = Math.addExact(
                HEADER_BYTES, payloadBytes
        );

        ByteBuffer out = ByteBuffer
                .allocate(totalBytes)
                .order(ORDER);

        out.putInt(MAGIC);
        out.put(VERSION);
        out.put((byte) 0); // Reserved flags.
        out.putInt(snapshot.size());
        out.putInt(payloadBytes);

        for (int i = 0; i < snapshot.size(); i++) {
            Event event = snapshot.get(i);
            byte[] label = labels.get(i);

            out.putLong(event.eventId());
            out.putInt(event.amount());
            out.putShort((short) label.length);
            out.put(label);
        }

        return out.array();
    }

    public static List<Event> decode(byte[] frame) {
        Objects.requireNonNull(frame, "frame");

        if (frame.length < HEADER_BYTES
                || frame.length > MAX_FRAME_BYTES) {
            throw new IllegalArgumentException(
                    "Frame size không hợp lệ"
            );
        }

        ByteBuffer in = ByteBuffer.wrap(frame)
                .order(ORDER);

        Header header = parseHeader(in);

        if (in.remaining() != header.payloadBytes()) {
            throw new IllegalArgumentException(
                    "Số bytes thực không khớp header"
            );
        }

        List<Event> events =
                new ArrayList<>(header.count());

        Set<Long> ids = new HashSet<>();

        for (int i = 0; i < header.count(); i++) {
            if (in.remaining() < FIXED_RECORD_BYTES) {
                throw new IllegalArgumentException(
                        "Record bị cắt"
                );
            }

            long id = in.getLong();
            int amount = in.getInt();
            int labelLength =
                    Short.toUnsignedInt(in.getShort());

            if (labelLength < 1
                    || labelLength > MAX_LABEL_BYTES
                    || labelLength > in.remaining()) {
                throw new IllegalArgumentException(
                        "Label length không hợp lệ"
                );
            }

            byte[] encodedLabel =
                    new byte[labelLength];

            in.get(encodedLabel);
            String label = decodeUtf8(encodedLabel);

            Event event = new Event(id, label, amount);

            if (!ids.add(event.eventId())) {
                throw new IllegalArgumentException(
                        "Trùng event ID trong frame"
                );
            }

            events.add(event);
        }

        if (in.hasRemaining()) {
            throw new IllegalArgumentException(
                    "Frame có bytes dư"
            );
        }

        return List.copyOf(events);
    }

    // Đọc đúng MỘT frame từ stream. Có thể còn
    // frame tiếp theo; không tự ý đọc đến EOF.
    public static List<Event> readFrame(
            InputStream source
    ) throws IOException {
        Objects.requireNonNull(source, "source");

        byte[] headerBytes =
                source.readNBytes(HEADER_BYTES);

        if (headerBytes.length != HEADER_BYTES) {
            throw new IOException(
                    "Stream kết thúc giữa header"
            );
        }

        Header header = parseHeader(
                ByteBuffer.wrap(headerBytes)
                        .order(ORDER)
        );

        // Header đã qua MAX_FRAME_BYTES/MAX_ITEMS.
        byte[] payload =
                source.readNBytes(header.payloadBytes());

        if (payload.length != header.payloadBytes()) {
            throw new IOException(
                    "Stream kết thúc giữa payload"
            );
        }

        byte[] frame = new byte[
                HEADER_BYTES + header.payloadBytes()
        ];

        System.arraycopy(
                headerBytes, 0,
                frame, 0,
                HEADER_BYTES
        );

        System.arraycopy(
                payload, 0,
                frame, HEADER_BYTES,
                payload.length
        );

        return decode(frame);
    }

    private static void expectRejected(
            Runnable action
    ) {
        boolean rejected = false;

        try {
            action.run();
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }

        if (!rejected) {
            throw new AssertionError(
                    "Malformed input cần bị từ chối"
            );
        }
    }

    public static void main(String[] args)
            throws IOException {
        List<Event> original = List.of(
                new Event(101, "Hoàn thành", 3),
                new Event(202, "Bắt đầu", 5)
        );

        byte[] frame = encode(original);

        if (!decode(frame).equals(original)) {
            throw new AssertionError(
                    "Round-trip bị thay đổi dữ liệu"
            );
        }

        List<Event> streaming = readFrame(
                new ByteArrayInputStream(frame)
        );

        if (!streaming.equals(original)) {
            throw new AssertionError(
                    "Stream decode bị sai"
            );
        }

        // Payload length trong header ở offset 10.
        byte[] absurdLength = frame.clone();
        ByteBuffer.wrap(absurdLength)
                .order(ORDER)
                .putInt(10, MAX_FRAME_BYTES);

        expectRejected(() -> decode(absurdLength));

        // Byte sequence C3 28 không hợp lệ UTF-8.
        byte[] invalidUtf8 = frame.clone();
        int firstLabelAt =
                HEADER_BYTES + FIXED_RECORD_BYTES;

        invalidUtf8[firstLabelAt] = (byte) 0xC3;
        invalidUtf8[firstLabelAt + 1] = (byte) 0x28;

        expectRejected(() -> decode(invalidUtf8));

        // Đổi event ID của record thứ hai thành 101.
        byte[] duplicateId = frame.clone();

        int firstLabelBytes =
                encodeUtf8(original.get(0).label()).length;

        int secondRecordAt =
                HEADER_BYTES
                + FIXED_RECORD_BYTES
                + firstLabelBytes;

        ByteBuffer.wrap(duplicateId)
                .order(ORDER)
                .putLong(secondRecordAt, 101L);

        expectRejected(() -> decode(duplicateId));

        // Frame bị cắt, quá lớn hoặc chứa ID trùng.
        byte[] truncated = Arrays.copyOf(
                frame, frame.length - 1
        );

        expectRejected(() -> decode(truncated));

        expectRejected(() -> decode(
                new byte[MAX_FRAME_BYTES + 1]
        ));

        expectRejected(() -> encode(
                List.of(original.get(0), original.get(0))
        ));

        System.out.println(
                "Round-trip: " + original.size() + " events"
        );

        System.out.println(
                "Frame bytes: " + frame.length
        );

        System.out.println(
                "Malformed inputs: rejected"
        );
    }
}
```

### 12.1. Cách chạy và kết quả

```bash
javac SerializationBoundaryDemo.java
java SerializationBoundaryDemo
```

Đầu ra có dạng:

```text
Round-trip: 2 events
Frame bytes: <độ dài thực của frame>
Malformed inputs: rejected
```

Độ dài frame phụ thuộc bytes UTF-8 của hai label. Chương trình tự kiểm tra round-trip, giới hạn, ID trùng và frame bị hỏng trước khi in dòng cuối.

### 12.2. Vì sao `readFrame` an toàn hơn đọc cả stream rồi parse?

Mã không làm:

```java
byte[] all = input.readAllBytes();
```

đối với một kết nối chưa biết độ dài. Thay vào đó:

1. Chỉ đọc **14 bytes** header.
2. Kiểm tra version/count/payload length.
3. Chỉ cấp phát payload đã được giới hạn tối đa.
4. Đọc đúng payload của frame đang xét.
5. Chuyển frame sang decoder có toàn bộ validation.

**Giới hạn của ví dụ:** `InputStream.readNBytes` có thể **chặn chờ bytes**; nó không tự cung cấp timeout hay hủy kết nối. Ở tầng network phải cấu hình deadline/read timeout, connection quotas và cách xử lý client gửi quá chậm.

### 12.3. Vì sao `decode` lại kiểm tra frame length?

Một caller có thể gọi thẳng `decode(byte[])` mà không đi qua `readFrame`. Parser phải bảo vệ **chính ranh giới public của mình**, không giả định mọi người gọi đều đã kiểm tra trước.

`decode` từ chối frame nhỏ hơn header hoặc lớn hơn giới hạn trước khi tạo list. Sau đó nó đối chiếu `payloadBytes` với số byte thực có trong mảng.

### 12.4. Vì sao dùng `Math.addExact` khi encode?

Nếu nhiều item tạo tổng byte vượt miền `int`, arithmetic thông thường có thể wrap. `Math.addExact` làm thất bại rõ ràng thay vì cấp phát kích thước sai.

Trong ví dụ, `MAX_ITEMS` và `MAX_LABEL_BYTES` đã đủ nhỏ để khó gặp overflow; việc dùng `addExact` còn giúp làm rõ **ý định thiết kế** và giảm rủi ro khi giới hạn được tăng sau này.

### 12.5. Vì sao kiểm tra `labelLength` trước khi cấp phát?

Wire format dùng `uint16`, có thể khai báo 65.535 bytes. Nhưng hợp đồng chấp nhận **tối đa 64 bytes**:

```java
if (labelLength < 1
        || labelLength > MAX_LABEL_BYTES
        || labelLength > in.remaining()) {
    throw new IllegalArgumentException(...);
}
```

Chỉ sau kiểm tra này code mới tạo `new byte[labelLength]`.

**Tất cả độ dài không đáng tin phải bị giới hạn trước khi dùng chúng làm kích thước cấp phát hoặc bước nhảy con trỏ.**

### 12.6. Vì sao parse hết rồi mới trả `List<Event>`?

Các `Event` được tạo cục bộ trong hàm; nếu record sau cùng sai, hàm ném exception và **không trả list một phần**. Không có thao tác nghiệp vụ trong decoder.

Điều này giúp caller không vô tình commit nửa frame nếu contract yêu cầu all-or-nothing. Dù vậy, **transaction nghiệp vụ** ở downstream vẫn phải bảo vệ các ràng buộc phụ thuộc trạng thái hiện hành.

### 12.7. Giới hạn của chương trình

Đây là một codec dạy học, không phải giao thức sản xuất hoàn chỉnh:

- Chưa có xác thực nguồn hoặc chữ ký.
- Chưa có checksum; checksum đơn giản cũng không thay thế MAC/chữ ký mật mã.
- Không có compression hoặc encryption.
- Không kiểm tra quyền của `eventId`.
- Không có transaction/idempotency bền vững.
- Không định nghĩa schema migration cho version khác.
- Không có global rate limit hoặc quota cho số frame mỗi kết nối.
- Không có timeout trong `InputStream` layer.
- Không có chính sách Unicode normalization.
- Encoder giả định caller không mutate input list theo cách có data race trong lúc mã hóa.

**Bài học cốt lõi là trình tự validate và giới hạn tài nguyên**, không phải tái hiện mọi lớp bảo vệ của một hệ thống production.

## 13. Tại sao `readAllBytes()` có thể nguy hiểm?

Một code tiện lợi:

```java
byte[] data = input.readAllBytes();
```

có thể hợp lý nếu **nguồn đã bị giới hạn đáng tin** như một tệp cấu hình nhỏ được kiểm tra kích thước. Nhưng với socket, file upload hoặc stream bên thứ ba chưa có giới hạn, nó có thể giữ **toàn bộ nội dung** trong RAM trước khi parser bắt đầu kiểm tra.

Tương tự:

```java
Files.readAllBytes(path);
```

cần cẩn trọng khi `path` có thể trỏ đến tệp rất lớn do người dùng kiểm soát.

### 13.1. Kỹ thuật đọc giới hạn

Một phương án tổng quát:

```text
remainingBudget = MAX_BYTES

loop:
    chỉ đọc tối đa min(chunkSize, remainingBudget + 1)
    nếu số bytes vượt budget:
        reject và ngừng đọc
```

Thực tế phải cẩn thận để không tiêu thụ nhầm bytes của frame tiếp theo nếu stream có nhiều frame. Khi có framing đáng tin sau validate header, đọc **đúng declared length** thường rõ ràng hơn.

### 13.2. Metadata về kích thước chưa phải bằng chứng

HTTP `Content-Length`, kích thước tệp khi `stat`, hay trường `payloadBytes` trong header có thể giúp kiểm tra sớm, nhưng phải kiểm tra **số bytes thực đọc** và hành vi khi EOF/truncation.

Đối với HTTP chunked transfer, dữ liệu có thể không có `Content-Length` cố định; ứng dụng vẫn phải dùng một **giới hạn tổng bytes được đọc** ở tầng phù hợp.

### 13.3. Slow client và deadline

Dù mỗi frame tối đa 8 KiB, một client có thể gửi 1 byte mỗi phút để giữ connection lâu. Byte limit không giải quyết **resource exhaustion do thời gian chờ**.

Cần có:

- Read deadline/idle timeout.
- Số kết nối đồng thời tối đa.
- Rate limit hoặc quota theo nguồn.
- Kích thước hàng đợi giới hạn.
- Cancellation và cleanup khi ngắt kết nối.

**Giới hạn không gian và giới hạn thời gian là hai lớp bảo vệ độc lập.**

## 14. Compression bomb và kích thước sau giải nén

Một compressed payload 100 KiB có thể nở thành nhiều chục hoặc hàng trăm MiB, tùy nội dung và thuật toán. Chỉ kiểm tra:

```text
compressedBytes <= 1 MiB
```

không giới hạn kích thước **decompressed**.

Một chính sách cần:

```text
compressedBytes <= MAX_COMPRESSED
inflatedBytes <= MAX_INFLATED
records <= MAX_ITEMS
nestedDepth <= MAX_DEPTH
parseTime <= MAX_DURATION
```

### 14.1. Giới hạn trong lúc giải nén

Không làm:

```text
read compressed
decompress hoàn toàn vào byte[]
sau đó mới kiểm tra length
```

Vì khi kiểm tra, allocation lớn đã xảy ra.

Nên dùng cách giải nén **theo chunk**, đếm số byte đầu ra và dừng ngay khi vượt `MAX_INFLATED_BYTES`. Nếu format có declared uncompressed length, kiểm tra nó từ đầu nhưng **không tin tuyệt đối**; vẫn đo bytes thật khi giải nén.

### 14.2. Tỷ lệ nén không đủ

Có thể đặt ratio guard như `inflated/compressed <= R`, nhưng:

- Payload rất nhỏ có thể có ratio cao một cách hợp lệ.
- Payload rất lớn vẫn có thể vượt RAM dù ratio thấp.
- Một số format có nested compression hoặc tham chiếu nội dung.

**Absolute max inflated bytes là giới hạn cứng quan trọng hơn**; ratio chỉ là một tín hiệu bổ sung.

### 14.3. Archive và nested containers

Zip/tar/file import có thể chứa:

- Hàng nghìn file nhỏ, tổng kích thước lớn.
- Nhiều tầng archive lồng nhau.
- Tên path với `../` hoặc đường dẫn tuyệt đối.
- Symlink hoặc mục nhập đặc biệt.
- Tên file trùng/khác biệt do case normalization.

Khi giải nén vào filesystem, ngoài giới hạn bytes và count còn phải kiểm tra **đường dẫn đích nằm trong thư mục cho phép**. Parser bytes hợp lệ không có nghĩa thao tác ghi file đã an toàn.

## 15. Cấu trúc lồng nhau và giới hạn độ sâu

JSON, XML, YAML hoặc object graphs có thể lồng nhau:

```json
{"a": {"a": {"a": {"a": {"value": 1}}}}}
```

Nếu không giới hạn, parser đệ quy có thể dùng nhiều stack, CPU hoặc tạo số lượng object lớn.

Nên có ít nhất:

- `maxDepth`: độ sâu object/list.
- `maxTotalNodes`: tổng số node.
- `maxArrayLength`: độ dài từng array.
- `maxMapEntries`: số cặp key/value.
- `maxStringBytes`: giới hạn chuỗi.
- `maxTotalDecodedBytes`: ngân sách tích lũy nếu cần.

### 15.1. Độ sâu và tổng số node khác nhau

Một cây sâu 1.000 tầng nhưng mỗi tầng chỉ có một node nguy hiểm cho stack. Một cây sâu 5 tầng nhưng mỗi node có 1.000 children có thể tạo hàng tỷ node về mặt lý thuyết.

Phải có **cả depth cap và total-work cap**.

### 15.2. Parser có cấu hình riêng

Nhiều thư viện JSON/XML/YAML cung cấp option giới hạn nesting, max string, max number length hoặc max tokens. Các option và mặc định có thể thay đổi theo **phiên bản thư viện**.

Không thể bảo đảm một tài liệu an toàn chỉ bằng việc nêu “dùng parser phổ biến”. Cần cấu hình giới hạn cụ thể và test chúng trong môi trường đang triển khai.

### 15.3. XML/YAML có đặc thù riêng

XML có entity expansion, external entity và DTD/XXE trong những parser/config cho phép. YAML có alias/reference khiến một đầu vào gọn được mở rộng thành cấu trúc lớn hoặc đồ thị phức tạp, tùy thư viện.

Nên tắt những tính năng không cần, giới hạn expansion và không cho tải tài nguyên bên ngoài nếu contract không yêu cầu.

## 16. JSON: hợp lệ cú pháp nhưng vẫn nguy hiểm về ngữ nghĩa

Một số trường hợp cần quyết định rõ.

### 16.1. Số quá lớn

```json
{"eventId": 999999999999999999999999999999}
```

Số nguyên này vượt miền `long`. Một parser có thể dùng arbitrary precision, parser khác báo lỗi hoặc chuyển sang floating-point làm mất chữ số.

Nếu `eventId` phải là `long`, hãy **từ chối giá trị ngoài miền**, không âm thầm làm tròn.

### 16.2. Decimal vs binary floating-point

```json
{"price": 0.1}
```

Nếu đây là số tiền có quy tắc decimal, parse thẳng thành `double` có thể tạo sai số biểu diễn nhị phân. Có thể cần `BigDecimal` từ chuỗi decimal và rounding rule riêng.

Nếu đây là dữ liệu mô phỏng/đo đạc cho SIMD, `double` có thể phù hợp nhưng phải có chính sách NaN/Infinity, giá trị cực hạn và tolerance.

### 16.3. Trường dư và mass assignment

```json
{
  "displayName": "Người học",
  "isAdmin": true
}
```

Nếu API chỉ cho phép sửa `displayName`, việc serializer tự động map toàn bộ payload vào entity database có thể làm thay đổi field không được phép.

Nên dùng **request DTO/contract** chỉ chứa trường được chấp nhận và kiểm tra quyền theo từng hành động, không bind trực tiếp untrusted input vào object mutable toàn phần.

### 16.4. Trùng key

```json
{"amount": 1, "amount": 1000000}
```

Nếu một lớp đọc giá trị đầu còn lớp khác đọc giá trị cuối, kiểm tra và thực thi có thể bất đồng. Nên chọn parser policy rõ: từ chối duplicate keys khi hợp đồng không cho phép.

### 16.5. `null`, missing và empty

```json
{}
{"label": null}
{"label": ""}
```

Ba input trên có thể mang ý nghĩa khác nhau. API phải chọn **required**, **nullable**, **default** và **tri-state** theo field, không chỉ dựa vào constructor mặc định.

## 17. Không trộn cấu trúc parse với domain state

Một `Map<String,Object>` từ JSON parser có thể chứa:

```text
"courseId" -> Double / BigInteger / String / Integer
"amount"   -> null / String / Number
```

Nếu phần còn lại của hệ liên tục đọc map, ép kiểu động và tự kiểm tra, nguy cơ bỏ sót validation tăng.

Một pipeline DOP nên chuẩn hóa thành kiểu tường minh:

```text
Raw JSON tokens / byte frame
           |
           v
Parsing + schema validation
           |
           v
Immutable ValidatedEvent
           |
           v
Pure transformation
           |
           v
Command được phép commit
```

Lợi ích:

- Bất biến cục bộ tập trung ở constructor/factory.
- Processor không phải đoán `null`/kiểu dữ liệu trong hot path.
- Test có thể tách riêng malformed input khỏi business behavior.
- SoA/batch có thể dùng một representation gọn sau validation.
- Ownership của mutation tập trung ở nơi commit.

### 17.1. Đừng cho phép “validated” chỉ là tên biến

Một record bất biến có thể bị tạo từ giá trị không hợp lệ nếu constructor không enforce. Cần factory hoặc constructor có logic kiểm tra thực sự.

Ngoài ra, một object được validate hôm qua vẫn có thể không còn **được phép cập nhật** hôm nay nếu quyền hoặc trạng thái nghiệp vụ đã thay đổi. Vì vậy cần phân biệt **valid by shape** và **authorized/consistent at commit time**.

## 18. Batch: một item hỏng không nên làm mơ hồ hợp đồng

Cho batch:

```text
E101 hợp lệ
E102 hợp lệ
E103 có amount âm
E104 hợp lệ
```

Các thiết kế có thể chọn:

**All-or-nothing:** nếu bất kỳ item sai, từ chối toàn batch trước khi tạo tác động.

**Partial acceptance:** trả kết quả theo từng ID, commit những item hợp lệ theo contract và đánh dấu rõ item bị từ chối.

**Staging:** ghi tạm bytes/parsed events vào vùng riêng rồi validate hoặc đối soát trước khi publish.

Không có lựa chọn đúng cho mọi nghiệp vụ. Nhưng response phải thể hiện:

- Item nào đã commit?
- Item nào chưa commit?
- Item nào có thể retry?
- Item nào cần sửa payload?
- Mất phản hồi sau commit thì dedup thế nào?

### 18.1. Retry không sửa được payload sai

Một event `amount=-5` vi phạm schema sẽ không trở nên hợp lệ sau 10 lần retry y nguyên. Cần phân biệt:

- **Permanent validation failure**: sửa dữ liệu hoặc dead-letter.
- **Transient infrastructure failure**: có thể retry theo backoff.
- **Unknown commit status**: cần idempotency/đối soát.

Nếu gửi lại event đã commit vì timeout, dùng cùng event ID; backend cần receipt/dedup nguyên tử với tác động nghiệp vụ.

### 18.2. Bounded batch size

Ngay cả khi từng frame tối đa 8 KiB, một API nhận một triệu frame trong cùng request/job vẫn có thể chiếm tài nguyên lớn.

Cần giới hạn tổng:

```text
maxFramesPerRequest
maxTotalItems
maxTotalBytes
maxInflatedBytes
maxQueuedBytes
maxInFlightBytes
maxExecutionTime
```

Cấu trúc batch chỉ hợp lệ khi tổng tài nguyên và semantics được kiểm soát.

## 19. Streaming parser và nguyên tắc “không cấp phát vô hạn”

Một streaming parser tốt có thể đọc từng token/record thay vì giữ toàn bộ input. Nhưng streaming **không tự bảo đảm bounded memory**:

- Có thể builder vẫn tích lũy vô hạn item vào list.
- Một string token đơn lẻ có thể dài vô hạn.
- Parser có thể mở rộng entity/alias.
- Consumer chậm khiến queue phình.
- Aggregator giữ state cho vô số ID.
- Một schema có thể chứa map với hàng triệu key.

### 19.1. Tổng tài nguyên của pipeline

Một mô hình sơ bộ:

\[
M_{\mathrm{live}}
=
M_{\mathrm{input}}
+M_{\mathrm{parser}}
+M_{\mathrm{pending}}
+M_{\mathrm{inflight}}
+M_{\mathrm{output}}
\]

Với \(I\) lô đang xử lý, số bytes sống có thể tăng theo số lô và các bản sao trung gian. Đưa buffer ra ngoài heap cũng **không xóa chi phí** copy/encode/decode hay native memory.

### 19.2. Backpressure

Nếu parse được 20.000 events/s nhưng downstream chỉ commit 10.000 events/s, hàng đợi tăng nếu không giới hạn.

Biện pháp:

- Bounded queue theo items và bytes.
- Tạm dừng đọc stream/producer khi queue đầy.
- Rate limit hoặc reject theo hợp đồng.
- Staging bền nếu cần lưu lại và hệ cho phép.
- Kiểm soát in-flight batches và timeout.

**Không được lặng lẽ bỏ dữ liệu nghiệp vụ quan trọng khi queue đầy** nếu contract đòi không mất event.

## 20. Serialization với SoA và ECS: validate trước khi ghi vào cột

Trong một hệ xử lý theo lô, dữ liệu có thể được lưu theo **Structure of Arrays (SoA)**:

```text
eventIds[]   long
courseIds[]  long
amounts[]    int
statuses[]   byte
```

Một hot loop có thể quét `amounts[]` liên tiếp, có lợi cho locality và có khả năng phù hợp SIMD trong một số kernel. Nhưng parser phải bảo toàn:

```text
eventIds[i], courseIds[i], amounts[i], statuses[i]
```

cùng nói về **một event**.

### 20.1. Lỗi mutation nửa chừng

Thiết kế rủi ro:

```text
parse event 1 -> append eventIds[0]
parse event 1 -> append amounts[0]

parse event 2 -> append eventIds[1]
parse event 2 -> amount sai -> throw
```

Lúc này các cột có thể có độ dài không khớp. Nếu store được chia sẻ và đã publish `size=2`, consumer có thể đọc dữ liệu lệch.

Một lựa chọn an toàn hơn:

1. Validate một record đầy đủ trước khi append.
2. Có owner duy nhất cho các cột đang mutate.
3. Chỉ công bố `size` sau khi ghi xong **mọi cột** của một row.
4. Nếu batch phải atomic, dùng workspace riêng và publish sau khi toàn batch hợp lệ.
5. Khi sort/compact, áp một hoán vị chung và cập nhật `idToIndex`.

**SIMD không thay thế việc kiểm tra input**. Có thể vectorize một số bước kiểm tra số học, nhưng vẫn phải có xử lý lỗi và bất biến rõ ràng.

### 20.2. ECS và entity IDs

Trong **Entity–Component–System (ECS)**, một gói mạng có thể yêu cầu cập nhật Position/Velocity. Phải kiểm tra:

- Entity ID tồn tại và người gửi có quyền sửa?
- Component cần thiết có mặt?
- Numeric fields hữu hạn và thuộc miền?
- `layoutVersion`/generation có còn hợp lệ?
- Có bỏ qua hay reject unknown component?
- Thứ tự command theo entity có được bảo toàn không?

Một dense slot của chunk ECS **không phải định danh bền vững từ mạng**. Nếu gửi slot `5` từ client rồi server tự dùng slot `5` trong store của mình, có thể cập nhật nhầm entity.

## 21. Đọc bytes không có quyền sở hữu rõ dễ phá tính đúng đắn

Một parser nhận `ByteBuffer`:

```java
ByteBuffer view = sharedBuffer.slice();
```

Có thể tránh một bản copy payload, nhưng view vẫn chia sẻ backing memory. Nếu producer tiếp tục ghi buffer trong lúc parser validate, dữ liệu có thể bị sửa giữa hai bước:

```text
validate amount = 3
producer sửa backing bytes
commit amount = 3000
```

Đây là vấn đề **time-of-check/time-of-use** và quyền sở hữu dữ liệu.

Các giải pháp:

- Chuyển giao độc quyền buffer cho parser đến khi hoàn tất.
- Không cho producer mutate sau publication.
- Copy một snapshot độc lập tại trust boundary.
- Dùng giao thức đồng bộ/epoch phù hợp.
- Parse ra immutable validated values trước khi downstream dùng.

**Không dùng read-only view như bằng chứng backing bytes bất biến.** Handle read-only chỉ ngăn thao tác ghi qua chính handle đó.

### 21.1. Sao chép có thể là yêu cầu bảo mật hoặc consistency

Nếu nguồn là mutable byte array do bên khác quản lý, một bản copy nhỏ có thể đảm bảo cùng những bytes được dùng cho:

- Kiểm tra chữ ký.
- Parse dữ liệu.
- Tính hash/dedup.
- Commit.

Không copy có thể làm nhanh hơn, nhưng nếu dữ liệu thay đổi giữa các pha, kết quả không đáng tin.

### 21.2. Không lẫn parser output với source of truth

Sau khi decode thành `Event` bất biến, dữ liệu chỉ là **đề xuất** cập nhật; source of truth nghiệp vụ vẫn cần validate quyền, version, state transition và giao dịch.

Decoder không nên tự ghi database nếu muốn giữ ranh giới giữa parse và commit rõ ràng.

## 22. Xác thực nguồn, integrity và validation khác nhau

Một gói **đúng schema** chưa chứng minh được nó đến từ một nguồn được phép gửi.

Ba mục tiêu:

**Structural validation:** bytes có đúng định dạng, giới hạn, kiểu và invariant?

**Integrity/authentication:** dữ liệu có bị thay đổi và có từ một nguồn xác thực theo giao thức đã chọn không?

**Authorization:** nguồn ấy có được phép yêu cầu hành động này với ID cụ thể không?

Ví dụ:

```text
Gói hợp lệ:
  eventId=101, learnerId=7, amount=100

Nguồn gửi:
  người học 8
```

Structural validation không ngăn người học 8 sửa tiến độ người học 7. Phải có kiểm tra quyền dựa trên identity đã xác thực và dữ liệu có thẩm quyền.

### 22.1. CRC không phải chữ ký

CRC/checksum có thể phát hiện nhiều lỗi truyền tải ngẫu nhiên, nhưng **không ngăn kẻ tấn công chủ động thay payload rồi tính lại CRC**.

Đối với integrity/authentication chống giả mạo cần cơ chế mật mã và quản lý khóa phù hợp; TLS có thể bảo vệ đường truyền nhưng vẫn phải xác thực/ủy quyền ở tầng ứng dụng.

### 22.2. Phạm vi bytes được ký và canonicalization

Nếu ký JSON ở một định dạng, nhưng consumer parse thành object rồi serialize lại theo thứ tự field khác, bytes có thể thay dù giá trị logic giống nhau.

Cần định nghĩa rõ:

- Ký **raw wire bytes** hay một canonical representation?
- Duplicate keys có bị cấm trước verification không?
- Unicode normalization có áp dụng không?
- Các giá trị số decimal được chuẩn hóa thế nào?
- Body có bị transform/nén ở tầng nào?

Một hệ ký payload nhưng các tầng parse không đồng nhất có thể tạo lỗ hổng dù từng tầng nhìn riêng đều “hợp lệ”.

## 23. Lỗi phải có cấu trúc nhưng không tiết lộ dữ liệu nhạy cảm

Một API có thể phân loại:

| Loại lỗi | Ví dụ | Hành động |
| --- | --- | --- |
| `FRAME_TOO_LARGE` | Bytes vượt hard limit | Reject sớm, metric |
| `TRUNCATED_FRAME` | Thiếu header/payload | Reject, không commit |
| `UNSUPPORTED_VERSION` | Version không hỗ trợ | Negotiation/migration |
| `MALFORMED_UTF8` | Byte sequence không hợp lệ | Reject |
| `INVALID_FIELD` | Amount âm | Reject hoặc item-level status |
| `DUPLICATE_ID` | ID trùng trong batch | Conflict theo policy |
| `UNAUTHORIZED` | Không có quyền | Reject có bảo vệ thông tin |
| `BUSINESS_CONFLICT` | State/version không phù hợp | Reconcile |
| `OVERLOADED` | Queue/full quota | Backpressure, retry có giới hạn |

Trong ví dụ Java dùng `IllegalArgumentException` đơn giản. Một hệ lớn có thể trả error type theo contract, nhưng **không cần phản hồi kèm toàn bộ payload** khiến log, metrics hoặc error response chứa thông tin nhạy cảm.

### 23.1. Lỗi cũng phải có giới hạn

Nếu một request có một triệu lỗi, trả một triệu thông báo lỗi có thể tiếp tục gây DoS.

Có thể chọn:

```text
maxErrorDetails = 20
remainingErrorsCount = ... nếu tính được an toàn
```

Với dữ liệu nhạy cảm, đừng log raw token/password/PII. Ưu tiên mã lỗi, offset/field được cho phép và correlation ID.

### 23.2. Không leak khác biệt quyền qua lỗi

Một lỗi có thể vô tình cho biết một `courseId` có tồn tại hay không. Tùy threat model, cần điều chỉnh response để không lộ thông tin về entity mà requester không có quyền xem.

## 24. Chống lỗi đa phiên bản và schema evolution

Một ứng dụng có:

```text
Producer v3
Consumer v2
Stored snapshot v1
```

Nếu mỗi bên diễn giải default hoặc unknown enum khác nhau, một message có thể được parse nhưng trở thành sai nghiệp vụ.

Cần:

- Tài liệu schema theo version.
- Compatibility rules rõ cho required/optional.
- Backward/forward compatibility tests.
- Migration có giới hạn tài nguyên và bảo toàn ID.
- Version field hoặc capability negotiation.
- Chính sách unknown enum: reject, preserve hoặc map theo quy tắc.
- Test payload từ nhiều phiên bản cùng lúc.

### 24.1. Unknown enum nguy hiểm khi default tùy tiện

Ví dụ server nhận:

```text
accessMode = "OWNER_ONLY_NEW"
```

Consumer cũ không hiểu giá trị. Nếu nó default thành `"PUBLIC"`, hệ có thể mở quyền không mong muốn.

Với trường có ý nghĩa bảo mật, thường cần **fail-closed** theo hợp đồng thay vì chọn một giá trị permissive.

### 24.2. Migrate trước khi validate hay sau?

Có thể chọn pipeline:

```text
parse v1 strict
    -> validate v1 structural constraints
    -> migrate v1 -> canonical v3
    -> validate canonical business constraints
```

Không nên chạy migration trên bytes không có giới hạn hoặc cấu trúc không chắc chắn. Đồng thời, dữ liệu v1 hợp lệ có thể không thỏa mọi invariant mới; cần chính sách migration riêng thay vì âm thầm chỉnh giá trị.

## 25. Kiểm thử malformed inputs có hệ thống

Đừng chỉ test round-trip của dữ liệu hợp lệ:

```text
decode(encode(event)) == event
```

Round-trip là cần thiết, nhưng encoder có thể chỉ sinh **một tập rất nhỏ** các bytes hợp lệ. Decoder vẫn phải đối mặt với input sai mà encoder không bao giờ tạo.

### 25.1. Bộ test tối thiểu cho frame

| Thử nghiệm | Kỳ vọng |
| --- | --- |
| Frame rỗng | Reject |
| Header thiếu 1 byte | Reject |
| Sai magic | Reject |
| Unsupported version | Reject |
| Reserved flag khác 0 | Reject |
| Item count âm/0/quá max | Reject |
| Payload length âm/quá max | Reject |
| `count * minRecordBytes > payload` | Reject |
| Header length nhỏ hơn số byte thực | Reject nếu một-frame contract |
| Header length lớn hơn bytes thực | Reject |
| Record bị cắt trước ID hoặc length | Reject |
| Label length bằng 0 | Reject |
| Label length vượt 64 bytes | Reject |
| Label length vượt remaining | Reject |
| UTF-8 malformed/overlong/truncated | Reject |
| Event ID bằng 0 hoặc âm | Reject |
| Amount âm/quá max | Reject |
| ID trùng | Reject |
| Trường chứa control char cấm | Reject |
| Frame hợp lệ nhiều record | Thành công |
| Hai frame liền nhau trong stream | Đọc đúng từng frame |

### 25.2. Boundary-value testing

Với giới hạn `MAX_LABEL_BYTES=64`, test:

```text
0, 1, 63, 64, 65 byte
```

Với `MAX_ITEMS=128`, test:

```text
0, 1, 127, 128, 129 item
```

Đừng chỉ test một số ngẫu nhiên ở giữa. Lỗi off-by-one thường xuất hiện sát biên.

### 25.3. Property-based testing

Sinh nhiều record hợp lệ, rồi kiểm tra:

```text
decode(encode(records)) == records
```

Với input malformed:

```text
decode(bytes) -> ValidatedEvents
            OR controlled rejection
```

không được:

- Cấp phát vượt giới hạn đã định.
- Chấp nhận frame có ID trùng nếu contract cấm.
- Return list một phần khi hàm hứa atomic parse.
- Treo vô hạn khi dữ liệu hữu hạn đã được cung cấp đủ.
- Ghi business state khi decode thất bại.

Một property test cần kiểm soát nguồn sinh, seed và test case rút gọn để lỗi có thể tái hiện.

## 26. Fuzzing và differential testing

**Fuzzing** tạo/mutate nhiều byte sequences để tìm crash, logic error, các đường parser chưa được kiểm thử hoặc resource exhaustion.

Với format `DOP1`, một fuzzer có thể:

1. Bắt đầu từ vài frame hợp lệ.
2. Lật một hoặc nhiều bit trong header.
3. Thay count/length bằng 0, max, min, giá trị cực lớn.
4. Cắt gói tại mọi byte offset.
5. Nhân đôi record, đổi ID.
6. Chèn UTF-8 sai hoặc ký tự điều khiển.
7. Thay tổng payload size nhưng giữ header cũ.
8. Ghép nhiều frame hoặc thêm bytes dư.

### 26.1. Tiêu chí thành công

Khi dữ liệu không hợp lệ:

- Parser trả lỗi được kiểm soát.
- Không có side effect nghiệp vụ.
- Không có allocation theo length chưa kiểm tra.
- Không đọc ngoài bounds.
- Không vào vòng lặp bất tận.
- Không lộ payload nhạy cảm qua exception/log.

Khi dữ liệu hợp lệ:

- Decoder bảo toàn giá trị.
- Các bất biến được giữ.
- Dữ liệu đầu ra có ownership rõ.

### 26.2. Differential parsing

Nếu nhiều service/library đọc cùng một format, so cách chúng diễn giải:

- Duplicate JSON keys.
- Number lớn.
- Unicode normalization.
- Unknown enum/field.
- Null/missing.
- NaN hoặc giá trị số đặc biệt nếu format cho phép.

**Hai parser cùng nhận nhưng diễn giải khác** có thể nguy hiểm hơn việc một parser từ chối hẳn.

## 27. Kiểm soát tài nguyên và độ trễ khi dữ liệu sai

Một parser có thể xử lý nhanh những gói hợp lệ, nhưng rất chậm trên gói được tạo để kích hoạt đường xấu:

- Nested structure sâu.
- Regex validation có độ phức tạp xấu.
- Hash collisions đối với map/index.
- Chuỗi quá dài.
- Compression expansion.
- Những giá trị số khổng lồ.
- Liên tục tạo exception và stack trace.
- Gửi nhiều gói nhỏ khiến overhead/call chiếm CPU.

### 27.1. Không dùng regex phức tạp ở hot boundary khi không cần

Nếu field chỉ chấp nhận ID dạng `[A-Z0-9_-]{1,32}`, một phép kiểm tra ký tự tuyến tính có thể dễ kiểm soát hơn một regex với backtracking khó dự đoán.

Regex không mặc định sai, nhưng cần hiểu worst-case time và giới hạn input length trước khi gọi.

### 27.2. Time budget và cancellation

Một service có SLA 100 ms không thể dành 500 ms parse untrusted input rồi mới gọi nghiệp vụ.

Có thể đặt:

```text
read timeout
parse deadline
max payload bytes
max nesting
max records
max CPU budget nếu runtime hỗ trợ cơ chế phù hợp
```

Trong Java, một deadline ứng dụng không tự ngắt tức thời mọi hàm CPU đang chạy; cần thiết kế phép xử lý có điểm kiểm tra/cancellation hoặc cô lập workload.

### 27.3. Quotas theo người gửi

Một client có thể gửi **nhiều frame hợp lệ** để làm quá tải hệ. Validation một frame không thay thế:

- Per-client/per-tenant rate limit.
- Total in-flight quotas.
- Authentication/authorization.
- Bounded queue và backpressure.
- Circuit breaker hoặc overload control ở downstream.

**Hợp lệ về cú pháp không đồng nghĩa rẻ về tài nguyên hoặc được phép gửi vô hạn.**

## 28. Benchmark: đo cả đường lỗi và đường thành công

Một codec có thể rất nhanh khi decode gói hợp lệ, nhưng tạo nhiều allocation và exception khi gặp lỗi.

Để đánh giá, cần ít nhất:

| Workload | Điều cần đo |
| --- | --- |
| Frame nhỏ hợp lệ | Throughput, fixed parse overhead |
| Frame gần max size | Bytes/s, allocations, latency |
| Nhiều record nhỏ | Object count/GC |
| Chuỗi Unicode nhiều byte | UTF-8 validation cost |
| Header sai sớm | Chi phí reject trước allocation |
| Invalid UTF-8 cuối frame | Worst-case parse work |
| Count/length cực lớn | Bảo đảm reject có kiểm soát |
| Compressed bomb (nếu dùng nén) | Bounded inflated memory/time |
| Queue bị nghẽn | Backpressure và tail latency |
| Nhiều worker | CPU contention, per-tenant fairness |

### 28.1. Metrics

- Bytes/s và records/s **đã validate thành công**.
- P50/P95/P99 thời gian parse.
- Tỷ lệ malformed và loại lỗi.
- Heap allocation/GC và native memory nếu dùng direct buffers.
- Peak memory và in-flight bytes.
- Số frame reject sớm trước cấp phát.
- Queue depth/queued bytes.
- Timeout hoặc aborted request.
- Error-response bytes/logging overhead.
- Số record commit hợp lệ, không phải chỉ requests/s.

Một pipeline không được xem là tốt nếu throughput cao nhưng dùng quá nhiều RAM khi nhận header sai hoặc gây mất cập nhật nghiệp vụ.

### 28.2. JMH và end-to-end

**JMH** hữu ích để benchmark parse/encode Java với warmup JIT, nhiều fork và output được tiêu thụ. Nhưng nó không tự đại diện cho network input, timeout, database, compression và queue.

Cần bổ sung **load test end-to-end** với dòng dữ liệu, kích thước payload và tỷ lệ lỗi đại diện môi trường thực.

Không dùng một lần `System.nanoTime()` rồi kết luận parser A luôn nhanh hơn parser B trên mọi CPU/JDK.

## 29. Các sai lầm thường gặp

**1 — Tin header length trước cấp phát.** Một gói vài byte có thể yêu cầu RAM khổng lồ.

**2 — Chỉ giới hạn số item.** Một item lớn vẫn có thể vượt budget.

**3 — Chỉ giới hạn compressed size.** Payload sau giải nén có thể nở rất lớn.

**4 — Dùng `readAllBytes()` trên stream chưa giới hạn.** Memory có thể hết trước validation.

**5 — Không kiểm tra overflow của `count * stride`.** Offset/length có thể wrap.

**6 — Nhầm signed `short` với `uint16`.** Giá trị length được diễn giải sai.

**7 — Tin `String.length()` là số byte UTF-8.** Unicode có kích thước byte thay đổi.

**8 — Giải mã UTF-8 sai bằng replacement mặc định khi field cần bảo toàn.** Dữ liệu khác nhau có thể bị gộp.

**9 — Cho rằng JSON hợp lệ là business data hợp lệ.** Schema và quyền vẫn phải kiểm tra.

**10 — Chấp nhận duplicate JSON keys mà các tầng parse khác nhau.** Có thể gây bất đồng trong kiểm tra quyền.

**11 — Map trực tiếp request vào entity database nhiều field.** Có nguy cơ cập nhật field không cho phép.

**12 — Cho phép unknown enum bảo mật default thành trạng thái mở.** Cần chính sách fail-closed phù hợp.

**13 — Dùng `null`, missing và empty như cùng một giá trị.** Có thể làm mất thông tin hợp đồng.

**14 — Chỉ validate từng record nhưng không validate toàn batch.** ID trùng/tổng hạn mức vẫn có thể sai.

**15 — Commit từng item rồi cuối cùng mới phát hiện lỗi khi API hứa atomic.** Tạo partial mutation ngoài hợp đồng.

**16 — Chỉ kiểm tra ở client.** Trạng thái và quyền có thể thay đổi trước server commit.

**17 — Tưởng buffer read-only là bất biến.** Writer khác vẫn có thể sửa backing bytes.

**18 — Tưởng off-heap hoặc SIMD tự giải quyết input validation.** Memory layout và correctness là hai trục khác nhau.

**19 — Không giới hạn tổng số frames/queue.** Nhiều gói hợp lệ vẫn có thể làm cạn tài nguyên.

**20 — Chỉ test round-trip hợp lệ.** Decoder vẫn có thể yếu trước malformed bytes.

**21 — Không đặt giới hạn độ sâu hoặc tổng node.** Format lồng nhau có thể gây stack/memory exhaustion.

**22 — Trả mọi error detail và raw payload.** Gây lộ dữ liệu hoặc quá tải error pipeline.

**23 — Tin CRC thay cho authentication.** Kẻ tấn công có thể tính lại checksum thường.

**24 — Tự chuẩn hóa dữ liệu đã ký mà không có canonicalization contract.** Có thể phá kiểm tra signature.

**25 — Dùng exception như control flow thường xuyên trên payload không đáng tin mà không đo.** Tạo nhiều stack traces và GC.

**26 — Bỏ kiểm tra ownership khi parser đọc shared buffer.** TOCTOU có thể khiến validated bytes khác committed bytes.

**27 — Quên migration và unknown fields.** Producer/consumer khác phiên bản diễn giải khác.

**28 — Đặt một cấu hình giới hạn cho mọi service mà không xét workload.** Có thể quá rộng ở endpoint nhạy cảm và quá chặt ở import hợp lệ.

## 30. Bài tập thực hành

### 30.1. Bài 1 — Phân lớp validation

Một frame có:

```text
Header: count=2, payloadBytes=120
Record 1: id=101, amount=3, label="Hoàn thành"
Record 2: id=-5, amount=-1, label="Bắt đầu"
Requester: learner=7
Target course thuộc learner=8
```

Hãy chỉ ra:

1. Kiểm tra nào thuộc framing?
2. Kiểm tra nào thuộc bất biến record?
3. Kiểm tra nào thuộc authorization?
4. Nếu frame được decode rồi mới kiểm tra quyền, có được commit record 1 trước không?
5. Những phép kiểm tra nào phải lặp lại ở transaction boundary?

### 30.2. Bài 2 — Tính toán giới hạn

Format có:

```text
header = 14 bytes
fixed per record = 14 bytes
label = 1..64 bytes
max frame = 8192 bytes
max items = 128
```

Hãy tính:

1. Cận dưới payload của 128 record.
2. Cận trên payload nếu tất cả label đều 64 byte.
3. Có phải mọi batch 128 record đều vừa 8192 bytes không?
4. Nếu header khai `count=128, payloadBytes=100`, reject ở bước nào?
5. Cần check overflow ở những phép cộng/nhân nào?

**Gợi ý:** payload tối thiểu `128 * 15 = 1920` bytes, tối đa lý thuyết `128 * 78 = 9984` bytes nên byte cap vẫn có ý nghĩa.

### 30.3. Bài 3 — Chạy Java 17

Từ `SerializationBoundaryDemo`:

1. Biên dịch/chạy và kiểm tra round-trip.
2. Đổi version thành 2, xác minh reject.
3. Đổi reserved flag thành 1, xác minh reject.
4. Đổi count thành -1 hoặc 129, xác minh reject.
5. Đổi amount của record đầu thành -1, xác minh reject.
6. Thêm bytes dư nhưng giữ header cũ, xác minh reject.
7. Nối hai frame trong `ByteArrayInputStream`, gọi `readFrame` hai lần.
8. Kiểm tra byte order nếu đọc `long` theo LITTLE_ENDIAN nhầm.

### 30.4. Bài 4 — UTF-8 nghiêm ngặt

Tạo chuỗi chứa:

- `"Học"` hợp lệ.
- Một ký tự Unicode có nhiều byte UTF-8.
- Ký tự điều khiển NUL.
- Chuỗi rỗng.
- Một unpaired surrogate trong Java String.
- Byte sequence UTF-8 bị cắt.

Hãy quyết định mỗi input cần được encode/decode hay reject theo contract. So sánh `StandardCharsets.UTF_8` encoder/decoder mặc định với cấu hình `REPORT`.

### 30.5. Bài 5 — JSON duplicate keys

Cho:

```json
{
  "role": "student",
  "role": "admin",
  "amount": 10
}
```

Trả lời:

1. Nếu parser A giữ giá trị đầu và parser B giữ giá trị cuối, rủi ro gì?
2. Nên đặt chính sách duplicate keys ở tầng nào?
3. Nếu `role` thuộc quyền của server, request có được phép chứa field ấy không?
4. Test compatibility thế nào khi hai service dùng thư viện JSON khác nhau?

### 30.6. Bài 6 — Compression bomb

Một tệp nén 512 KiB nhưng khi giải nén có thể nở tới 2 GiB.

1. Vì sao check compressed size chưa đủ?
2. Nên đặt `maxInflatedBytes` và giới hạn output thế nào?
3. Lúc nào phải dừng giải nén?
4. Nếu archive chứa nhiều entry nhỏ, cần thêm giới hạn nào?
5. Nếu extract ra filesystem, cần kiểm tra path traversal ra sao?

### 30.7. Bài 7 — Bounded streaming

Thiết kế endpoint nhận nhiều frame qua một connection:

```text
maxFrameBytes = 8 KiB
maxFramesPerConnection = 1000
maxQueuedBytes = 1 MiB
maxReadIdle = theo SLA
```

Hãy mô tả:

1. Tại sao không nên `readAllBytes`?
2. Cách đọc header trước payload.
3. Cách bảo toàn bytes của frame tiếp theo.
4. Cách tạm dừng producer khi queue đầy.
5. Cách xử lý client gửi chậm một byte mỗi phút.
6. Cách cleanup khi connection bị hủy giữa frame.

### 30.8. Bài 8 — SoA và atomic parse

Một decoder append trực tiếp vào:

```text
ids[]
amounts[]
labels[]
```

Bản ghi thứ 101 có label UTF-8 lỗi sau khi đã append ID và amount.

1. Store có thể rơi vào trạng thái gì?
2. Khi nào có thể publish size?
3. Làm sao bảo đảm cả batch atomic?
4. Nếu cho partial success, response cần thông tin gì?
5. Khi compact/sort, những cột nào phải dùng cùng permutation?

### 30.9. Bài 9 — Quyền sở hữu buffer

Một parser dùng `ByteBuffer.slice()` từ buffer do thread mạng quản lý. Thread mạng dùng lại buffer trong khi parser đang check `amount`.

1. Mô tả lỗi TOCTOU.
2. `asReadOnlyBuffer()` có ngăn lỗi không?
3. Chọn cách giữ ownership hoặc copy snapshot.
4. Nếu payload lớn, cách giới hạn memory khi phải copy là gì?
5. Nếu parser lỗi, ai có trách nhiệm release/recycle buffer?

### 30.10. Bài 10 — Schema evolution

Producer v3 gửi:

```text
id, amount, label, accessMode
```

Consumer v2 chỉ hiểu:

```text
id, amount, label
```

Hãy quyết định:

1. Có được bỏ `accessMode` không nếu nó có ý nghĩa bảo mật?
2. Nếu version mới không tương thích, trả lỗi nào?
3. Với field optional không ảnh hưởng semantics, có thể forward-compatible không?
4. Missing, null và default nên được định nghĩa thế nào?
5. Viết test cho producer cũ/consumer mới và ngược lại.

### 30.11. Bài 11 — Fuzzing tối thiểu

Viết một test harness tạo 10.000 biến thể byte của một frame hợp lệ:

- Cắt frame tại offset ngẫu nhiên.
- Lật bit trong count/length.
- Đổi bytes của label thành invalid UTF-8.
- Gây ID trùng.
- Thêm trailing bytes.
- Thay magic/version.

Test phải ghi seed và input gây lỗi, đảm bảo decoder hoặc trả **giá trị có bất biến đúng**, hoặc reject có kiểm soát. Không có trường hợp nào được commit một phần.

### 30.12. Bài 12 — Thiết kế metrics

Một hệ đang nhận 5.000 frames/s; 2% bị lỗi schema, 0,1% bị quá kích thước và occasional timeout.

Hãy đề xuất:

- Counter theo loại lỗi.
- Histogram độ dài frame và latency parse.
- Metrics heap/native allocation, queue/in-flight bytes.
- Alert khi tỷ lệ reject tăng bất thường.
- Cách log mà không tiết lộ raw payload hoặc PII.
- Khi nào nên trả rate limit, khi nào nên trả validation error?

## 31. Câu hỏi tự kiểm tra

1. Vì sao mọi ranh giới nhận bytes phải xem input là chưa đáng tin?
2. Parsing thành công khác schema validation ở đâu?
3. Record có kiểu Java đúng đã chắc hợp lệ nghiệp vụ chưa?
4. Kiểm tra nào cần có trước `new byte[payloadLength]`?
5. Vì sao giới hạn count không thay thế giới hạn bytes?
6. Payload bytes trên wire khác decoded bytes thế nào?
7. Tại sao phải phân biệt byte count, code points và `String.length()`?
8. Vì sao cần giải mã UTF-8 với `CodingErrorAction.REPORT` trong protocol nghiêm ngặt?
9. Unicode normalization có luôn phù hợp với signed payload không?
10. Vì sao `Short.toUnsignedInt` vẫn phải kết hợp byte cap?
11. `Math.addExact` và `Math.multiplyExact` bảo vệ vấn đề gì?
12. Header bị cắt phải được xử lý thế nào?
13. Frame nối tiếp trên stream khác trailing bytes của một-frame API ra sao?
14. Vì sao `readAllBytes()` có thể không an toàn cho input chưa giới hạn?
15. Byte cap có ngăn client gửi quá chậm không?
16. Compression bomb vượt qua kiểm tra compressed size thế nào?
17. Vì sao cần giới hạn cả depth lẫn total nodes?
18. Duplicate JSON keys có thể gây parser differential ra sao?
19. Missing, null và empty có luôn đồng nghĩa không?
20. Khi nào unknown enum cần bị reject?
21. Vì sao structural validation không thay authorization?
22. Validation ở client có thay validation tại server commit không?
23. Batch có một item sai phải xử lý thế nào nếu API hứa all-or-nothing?
24. Một decoder nên có side effect nghiệp vụ không?
25. Tại sao view read-only không bảo đảm backing bytes bất biến?
26. Khi nào copy nhỏ là cần thiết để bảo đảm tính nhất quán?
27. SoA có giúp tránh kiểm tra input không?
28. ECS cached slot có nên được truyền như stable ID qua mạng không?
29. CRC có bảo vệ chống giả mạo như MAC/chữ ký không?
30. Những loại malformed frames nào phải có trong test?
31. Vì sao round-trip test không đủ cho decoder?
32. Fuzzing cần kiểm chứng invariant và giới hạn tài nguyên nào?
33. Khi queue đầy, streaming parser cần backpressure thế nào?
34. Tại sao cần đo cả reject latency và success throughput?
35. Một protocol có thể an toàn về parser nhưng không an toàn về rate limit không?

## 32. Tổng kết

**Dữ liệu không hợp lệ, giới hạn kích thước và kiểm tra tại ranh giới** là trung tâm của một pipeline tuần tự hóa đáng tin cậy. Mọi byte từ mạng, tệp, queue, cache hoặc native boundary đều cần được giới hạn và giải thích theo một contract rõ ràng trước khi trở thành dữ liệu nghiệp vụ.

Trình tự quan trọng: **giới hạn tài nguyên → validate framing/header → cấp phát có kiểm soát → strict decode → schema/invariant → kiểm tra xuyên record và quyền → commit theo hợp đồng**. Không được tin length/count do người gửi khai báo, bỏ qua integer overflow, thay thế UTF-8 sai âm thầm, hoặc dùng `readAllBytes` không giới hạn. Compression, nested structures, queue và slow clients cần những ngân sách riêng cho byte, item, độ sâu, thời gian và in-flight memory.

Trong **Data Oriented Programming**, hãy đưa dữ liệu đã xác thực vào những cấu trúc có hợp đồng minh bạch, bất biến khi cần, với quyền sở hữu mutation và ID-to-index rõ ràng. Sau validation, **SoA, ECS, batch và SIMD** có thể giúp locality và throughput; chúng **không thay thế correctness ở ranh giới tin cậy**. Hãy test malformed input, fuzz, kiểm tra phiên bản và đo cả đường lỗi. **Một bộ tuần tự hóa tốt không chỉ nhanh trên input hợp lệ mà còn thất bại an toàn, có giới hạn và dễ đối soát khi input sai.**
