# Round-trip và trường hợp chuyển đổi có mất thông tin

## Mục tiêu

Round-trip testing kiểm tra dữ liệu sau khi đi qua một chuỗi chuyển đổi rồi quay lại dạng ban đầu có còn giữ được những thông tin cần thiết hay không. Một ví dụ quen thuộc là serialize rồi deserialize, ghi dữ liệu vào cơ sở dữ liệu rồi đọc lại, chuyển đổi định dạng ngày giờ hoặc xuất rồi nhập lại một tệp. Nếu hai chiều được thiết kế để bảo toàn dữ liệu, kết quả sau round-trip phải tương đương với đầu vào theo hợp đồng.

Không phải mọi phép chuyển đổi đều có thể bảo toàn toàn bộ thông tin. Chuyển decimal sang số nguyên, chuẩn hóa Unicode, chuyển múi giờ, xuất sang CSV, nén ảnh có mất dữ liệu hoặc migration loại bỏ trường cũ đều có thể làm mất một phần biểu diễn hay ngữ nghĩa. Khi đó, kiểm tra bằng phép so sánh bằng tuyệt đối thường không đúng. Người thiết kế test phải xác định thông tin nào được phép mất, thông tin nào bắt buộc giữ, và kết quả sau chuyển đổi phải tương đương theo tiêu chí nào.

Trong phạm vi `VALIDATION_TESTING_TEST_DESIGN`, bài học này giải thích round-trip relation, tính tương đương ngữ nghĩa, chuẩn hóa và phép chiếu dữ liệu sau chuyển đổi mất thông tin. Nội dung hướng dẫn xây dựng oracle, kiểm tra hai chiều, thiết kế dữ liệu cho trường hợp biên, phát hiện mất mát ngoài dự kiến và truy vết yêu cầu đến test case.

## 1. Round-trip testing là gì?

Round-trip là một chuỗi thao tác chuyển dữ liệu từ biểu diễn A sang biểu diễn B, sau đó chuyển ngược từ B về A hoặc về một dạng tương đương với A.

Ví dụ tổng quát:

```text
original A --encode/convert--> representation B
           <--decode/convert--
restored A'
```

Test so sánh `A'` với `A` theo hợp đồng đã xác định. Nếu chuyển đổi được yêu cầu bảo toàn đầy đủ, kết quả phải bằng nhau theo định nghĩa dữ liệu. Nếu chuyển đổi có mất mát được cho phép, kết quả cần bằng giá trị đã được chuẩn hóa hoặc chiếu theo quy tắc.

### 1.1. Ví dụ quen thuộc

- Object → JSON → object.
- Object → database row → object.
- Date-time có offset → UTC instant → date-time hiển thị theo timezone ban đầu.
- Văn bản Unicode → chuẩn hóa NFC → biểu diễn Unicode chuẩn hóa.
- Tệp nội bộ → CSV → import lại thành dữ liệu có kiểu.
- Ảnh gốc → JPEG nén → ảnh giải mã.
- Schema phiên bản cũ → schema mới → dữ liệu đọc lại.

Các ví dụ này có đặc tính khác nhau. JSON có thể bảo toàn cấu trúc nhưng không tự bảo đảm mọi kiểu ngôn ngữ được giữ nguyên. CSV có thể không biểu diễn rõ khác biệt giữa null và chuỗi rỗng. Chuyển thời gian có thể bảo toàn instant nhưng không giữ nguyên tên timezone hoặc cách nhập ban đầu. Nén ảnh JPEG không thể khôi phục chính xác mọi pixel ban đầu.

### 1.2. Mục tiêu của round-trip test

Round-trip test có thể tìm ra:

- Trường bị bỏ khi serialize hoặc lưu trữ.
- Kiểu dữ liệu bị đổi ngoài ý muốn.
- Mất số 0 đầu trong mã định danh.
- Mất độ chính xác của decimal hoặc timestamp.
- Mất khác biệt giữa missing, null và empty.
- Sai timezone hoặc sai quy tắc làm tròn.
- Dữ liệu Unicode bị thay đổi hoặc hỏng encoding.
- Trường không được hỗ trợ bị âm thầm loại bỏ.
- Migration làm mất dữ liệu vượt quá phạm vi cho phép.
- Bộ chuyển đổi không xử lý được dữ liệu do chính nó tạo ra.

Round-trip test đặc biệt hữu ích khi hệ thống có nhiều định dạng, nhiều dịch vụ, nhiều phiên bản schema hoặc nhiều ranh giới lưu trữ.

## 2. Quan hệ round-trip và điều kiện để so sánh

Gọi:

- `E` là phép encode hoặc chuyển đổi từ dạng A sang dạng B.
- `D` là phép decode hoặc chuyển đổi ngược từ dạng B về dạng A.
- `x` là dữ liệu đầu vào.
- `x' = D(E(x))` là dữ liệu sau round-trip.

Nếu cặp chuyển đổi phải bảo toàn dữ liệu, quan hệ mong đợi là:

```text
D(E(x)) = x
```

Đây là round-trip identity. Nó chỉ đúng khi miền đầu vào và định dạng đích đủ khả năng biểu diễn mọi thông tin cần giữ, đồng thời hai phép chuyển đổi tuân theo cùng một hợp đồng.

### 2.1. Bình đẳng cấu trúc và tương đương ngữ nghĩa

Không phải lúc nào cũng nên so sánh object bằng nhau từng byte hoặc từng thuộc tính biểu diễn.

**Bình đẳng biểu diễn** có thể yêu cầu:

- Chuỗi giống từng ký tự.
- Thứ tự thuộc tính hoặc phần tử giống nhau nếu định dạng quy định.
- Timestamp có cùng cách viết.
- Decimal có cùng scale.
- Byte đầu ra giống hoàn toàn.

**Tương đương ngữ nghĩa** chỉ yêu cầu thông tin có ý nghĩa được giữ. Ví dụ:

- Hai timestamp có offset khác nhau nhưng cùng instant.
- Hai chuỗi Unicode có biểu diễn code point khác nhau nhưng cùng dạng chuẩn hóa theo quy tắc.
- Hai object có thứ tự key khác nhau nhưng cùng các cặp key-value.
- Hai số decimal có scale khác nhau nhưng cùng giá trị số, nếu scale không thuộc hợp đồng.

Chọn sai tiêu chí so sánh có thể tạo false failure hoặc che mất lỗi. Nếu mã định danh `"00123"` bị chuyển thành `"123"`, đây là mất thông tin dù hai chuỗi có thể được diễn giải thành cùng một số. Nếu thứ tự key JSON thay đổi nhưng hợp đồng không coi thứ tự là ý nghĩa, không nên thất bại chỉ vì byte khác nhau.

### 2.2. Định nghĩa equality trước khi viết test

Với mỗi kiểu dữ liệu, xác định rõ:

- Trường nào phải giống chính xác?
- Trường nào chỉ cần tương đương về ngữ nghĩa?
- Trường nào được chuẩn hóa?
- Trường nào có thể mất theo hợp đồng?
- Trường nào không được xuất hiện ở định dạng đích?
- So sánh theo giá trị, kiểu, thứ tự, đơn vị hay độ chính xác nào?

Không dùng một hàm `equals` chung cho mọi loại dữ liệu nếu mỗi trường có ngữ nghĩa khác nhau. Có thể cần một comparator theo miền hoặc một hàm canonicalization trước khi so sánh.

### 2.3. Round-trip hai chiều không tự động đối xứng

Với A và B, có thể kiểm tra:

```text
D(E(x)) ≈ x       // bắt đầu từ A, đi A -> B -> A
E(D(y)) ≈ y       // bắt đầu từ B, đi B -> A -> B
```

Hai quan hệ không giống nhau. Quan hệ thứ nhất kiểm tra dữ liệu A có thể đi qua B và quay lại. Quan hệ thứ hai kiểm tra biểu diễn B có thể được đọc rồi ghi lại.

Nếu B cho phép biểu diễn không chuẩn hoặc có nhiều cách viết cho cùng ý nghĩa, `E(D(y))` có thể trả về dạng canonical của `y`, chứ không nhất thiết giống byte đầu vào. Vì vậy, test chiều thứ hai thường cần so sánh với `canonicalize(y)`.

## 3. Khi nào round-trip được phép mất thông tin?

Một phép chuyển đổi có thể được thiết kế để loại bỏ hoặc làm thay đổi một phần thông tin. Điều quan trọng là mất mát phải được dự đoán, giới hạn và mô tả trong hợp đồng.

Ví dụ:

- Làm tròn số tiền về đơn vị tiền tệ được hỗ trợ.
- Chuẩn hóa chữ hoa/thường của mã không phân biệt hoa thường.
- Chuyển timestamp sang UTC và bỏ cách viết offset ban đầu.
- Xuất dữ liệu sang định dạng không hỗ trợ comment hoặc metadata.
- Nén ảnh có mất dữ liệu.
- Migration loại bỏ trường đã ngừng hỗ trợ.
- Chuyển một cấu trúc giàu kiểu sang định dạng chỉ có chuỗi.

### 3.1. Phép chiếu dữ liệu (projection)

Nếu một phép chuyển đổi được phép làm mất thông tin, mô hình hóa kết quả mong đợi bằng một phép chiếu `P`:

```text
D(E(x)) = P(x)
```

`P(x)` là phiên bản của dữ liệu đầu vào sau khi áp dụng đúng các quy tắc mất mát đã được chấp thuận. Ví dụ, `P` có thể làm tròn một trường đến hai chữ số thập phân, bỏ một trường không được định dạng đích hỗ trợ và chuẩn hóa chuỗi theo NFC.

Test phải xác minh kết quả bằng `P(x)`, không dùng một phép so sánh lỏng lẻo kiểu “gần giống”. Phép chiếu cần nêu rõ trường nào bị thay đổi và cách thay đổi.

### 3.2. Mất mát có chủ đích và mất mát ngoài dự kiến

| Loại | Mô tả | Cách kiểm tra |
|---|---|---|
| Có chủ đích | Hợp đồng quy định rõ thông tin bị loại hoặc biến đổi | So sánh với phép chiếu đã định nghĩa |
| Có điều kiện | Chỉ mất khi dữ liệu vượt khả năng biểu diễn hoặc tùy cấu hình | Kiểm tra điều kiện kích hoạt và phản hồi |
| Ngoài dự kiến | Trường hoặc độ chính xác bị mất do lỗi | Test phải thất bại và chỉ ra trường bị sai |
| Không xác định | Tài liệu không nói rõ có được mất hay không | Đánh dấu cần làm rõ, không tự chọn expected |

Không được gọi một mất mát là “đã dự kiến” chỉ vì định dạng đích khó hỗ trợ. Quyết định đó cần đến từ hợp đồng hoặc người có thẩm quyền.

### 3.3. Phép chiếu cần ổn định

Nếu `P` đại diện cho quy tắc chuẩn hóa hoặc mất thông tin, thường cần kiểm tra tính idempotent:

```text
P(P(x)) = P(x)
```

Sau khi dữ liệu đã ở dạng chuẩn, áp dụng quy tắc lần nữa không được tiếp tục làm thay đổi nó. Nếu mỗi lần round-trip lại mất thêm chữ số, ký tự hoặc trường dữ liệu, đây có thể là lỗi tích lũy.

### 3.4. Không dùng tolerance tùy tiện

Với phép chuyển đổi có sai số, chẳng hạn nén ảnh hoặc tính toán dấu phẩy động, có thể cần ngưỡng sai khác. Ngưỡng phải được xác định từ yêu cầu: sai số tối đa, metric, miền dữ liệu và điều kiện đánh giá.

Không đặt tolerance lớn chỉ để test pass. Một sai lệch nhỏ ở trường tiền tệ hoặc quyền truy cập có thể rất nghiêm trọng dù độ lớn số học nhỏ.

## 4. Thiết kế oracle cho round-trip

Oracle xác định dữ liệu nào phải giữ và dữ liệu nào được phép biến đổi. Với round-trip, oracle nên được xây từ hợp đồng của cả hai chiều và quy tắc biểu diễn.

### 4.1. Bảng bảo toàn thông tin theo trường

Trước khi viết test, lập bảng cho từng trường:

| Trường | Dạng A | Dạng B | Quy tắc round-trip | Assertion |
|---|---|---|---|---|
| `orderId` | Chuỗi | Chuỗi | Giữ nguyên từng ký tự | Exact equality |
| `quantity` | Integer | Number | Giữ giá trị và kiểu nguyên | Exact value + type |
| `amount` | Decimal | String/decimal | Giữ scale hoặc làm tròn theo hợp đồng | Decimal comparison |
| `createdAt` | Zoned date-time | UTC timestamp | Giữ instant; có thể mất offset ban đầu | Instant equality |
| `displayName` | Unicode | UTF-8 text | Giữ nội dung hoặc canonicalize theo rule | Normalized equality |
| `comment` | Text with line breaks | CSV cell | Giữ newline theo escaping rule | Exact text after parse |
| `legacyNote` | Optional field | Không có field tương ứng | Được loại theo migration đã duyệt | Expected projection |

Bảng là ví dụ. Hợp đồng thực tế cần xác định đúng kiểu và quy tắc cho từng trường.

### 4.2. Tách expected transformation khỏi implementation

Không tạo expected result bằng cách gọi lại chính cặp hàm `encode` và `decode` đang được kiểm tra. Nếu encoder và decoder cùng mắc một lỗi, test có thể vẫn pass.

Các nguồn oracle phù hợp gồm:

- Quy tắc nghiệp vụ đã phê duyệt.
- Schema và tiêu chuẩn định dạng.
- Bảng ánh xạ trường độc lập.
- Ví dụ chuẩn đã được review.
- Công thức tham chiếu độc lập.
- Một implementation tham chiếu khác đã được xác minh, nếu có.

Với dữ liệu mất mát, định nghĩa `P(x)` độc lập với code SUT. Với chuyển đổi có tolerance, xác định metric và giới hạn từ yêu cầu trước khi chạy.

### 4.3. Kiểm tra cả trường bị mất và trường thừa

Round-trip test không chỉ tìm trường bị thiếu. Nó cũng cần phát hiện:

- Trường mới được tự tạo với giá trị mặc định sai.
- Trường nhạy cảm xuất hiện trong export ngoài phạm vi.
- Trường cũ được khôi phục từ nguồn không còn thẩm quyền.
- Metadata bị nhân đôi.
- Giá trị mặc định bị áp dụng dù đầu vào đã có giá trị.

Với schema hoặc API, kiểm tra danh sách field được phép, field bắt buộc và field phải loại bỏ.

## 5. Ví dụ 1: Object và JSON

JSON hỗ trợ object, array, string, number, boolean và null. Nó không có kiểu date, decimal chuyên biệt, integer-width hoặc binary. Việc chuyển từ object của một ngôn ngữ sang JSON có thể cần quy ước bổ sung.

### 5.1. Round-trip không mất thông tin

Giả sử object:

```json
{
  "orderId": "000123",
  "quantity": 2,
  "isPaid": false,
  "tags": ["priority", "gift"],
  "note": null
}
```

Sau `serialize` rồi `parse`, cần kiểm tra:

- `orderId` vẫn là chuỗi `"000123"`, không bị chuyển thành số `123`.
- `quantity` vẫn là số nguyên có giá trị 2.
- `isPaid` vẫn là boolean false, không bị nhầm với null hoặc chuỗi `"false"`.
- Thứ tự `tags` được giữ nếu array có thứ tự.
- `note` vẫn là null nếu hợp đồng phân biệt null với field bị thiếu.

Nếu thứ tự key của object không có ý nghĩa, không cần yêu cầu JSON byte đầu ra giống hệt sau khi serialize lại. So sánh cấu trúc và kiểu dữ liệu.

### 5.2. Trường hợp mất thông tin

Giả sử một runtime có kiểu `BigInt` nhưng JSON chỉ biểu diễn number theo giới hạn của định dạng và parser. Nếu chuyển `BigInt` lớn thành number thông thường, có thể mất độ chính xác. Hợp đồng cần chọn cách biểu diễn an toàn, thường là chuỗi có format xác định hoặc một cấu trúc có tag kiểu.

Tương tự, object có `undefined` có thể bị bỏ field khi serialize. Nếu field đó khác với null hoặc missing trong nghiệp vụ, test cần xác định chính xác hành vi mong đợi.

### 5.3. Property minh họa

```text
for every supported object x:
    encoded = serialize(x)
    restored = parse(encoded)
    assert semantically_equal(restored, x)
```

`semantically_equal` phải so sánh theo hợp đồng: giữ kiểu, giá trị, nullability và thứ tự collection khi có ý nghĩa. Không nên dùng comparator bỏ qua mọi khác biệt.

## 6. Ví dụ 2: CSV và các kiểu dữ liệu

CSV là định dạng văn bản dạng bảng. Nó không có kiểu dữ liệu chuẩn cho số, ngày, null hoặc chuỗi. Việc import thường phải dựa vào schema, header hoặc cấu hình.

### 6.1. Các nguy cơ khi xuất rồi nhập CSV

- Mã `"00123"` bị suy luận thành số 123.
- Chuỗi rỗng và null bị gộp thành một biểu diễn.
- Dấu phẩy trong nội dung không được quote đúng.
- Dấu nháy kép không được escape.
- Newline trong cell làm lệch số dòng.
- Encoding không giữ dấu tiếng Việt.
- Ngày `03/04/2026` bị hiểu nhầm giữa ngày/tháng và tháng/ngày.
- Decimal bị đọc theo locale khác.
- Header trùng hoặc thiếu làm ánh xạ sai trường.

### 6.2. Xác định schema import/export

Trước khi test, xác định:

- Thứ tự và tên cột.
- Kiểu dữ liệu của mỗi cột.
- Quy tắc quote và escape.
- Encoding và BOM nếu có.
- Cách biểu diễn null, empty và missing.
- Format ngày, timezone và decimal.
- Quy tắc xử lý cột không biết hoặc cột thiếu.

### 6.3. Round-trip CSV có kiểm soát

Giả sử export/import có schema khai báo `orderId` là text, `quantity` là integer và `amount` là decimal. Test cần dùng schema đó thay vì để importer tự đoán kiểu.

Property có thể là:

```text
restored = importCsv(exportCsv(rows), schema)
assert rows_equal_by_schema(restored, rows)
```

Nếu CSV không lưu được metadata hoặc kiểu gốc, cần định nghĩa phép chiếu. Ví dụ, cột không hỗ trợ có thể bị bỏ; trường hợp đó phải được thể hiện trong expected projection và báo cáo export.

### 6.4. Test dữ liệu có ký tự đặc biệt

Tạo các cell có dấu phẩy, dấu nháy kép, newline, dấu tiếng Việt, chuỗi rỗng và số 0 đầu. Xác minh sau export/import, nội dung vẫn nằm trong đúng cột và đúng hàng.

Đừng chỉ đếm số dòng. Một file có số dòng đúng nhưng cột bị dịch vẫn là dữ liệu sai.

## 7. Ví dụ 3: Decimal, làm tròn và đơn vị tiền tệ

Chuyển decimal giữa hai định dạng có thể mất scale hoặc độ chính xác. Ví dụ `12.3400` và `12.34` có cùng giá trị số nhưng scale khác nhau. Trong một số hệ thống, scale là chi tiết biểu diễn; trong hệ thống khác, nó có thể phản ánh độ chính xác của giá hoặc số lượng.

### 7.1. Xác định ngữ nghĩa của scale

Hãy làm rõ:

- So sánh theo giá trị số hay cả scale?
- Số chữ số thập phân tối đa là bao nhiêu?
- Làm tròn half-up, half-even, truncation hay quy tắc khác?
- Làm tròn ở từng dòng hay sau khi cộng tổng?
- Currency nào có precision nào?
- Chuyển đổi có được phép loại chữ số 0 ở cuối không?

### 7.2. Phép chiếu cho phép làm tròn

Nếu hợp đồng quy định làm tròn đến hai chữ số thập phân theo half-even, định nghĩa `P(amount)` là phép làm tròn tương ứng. Property là:

```text
restoredAmount = decode(encode(amount))
assert restoredAmount == P(amount)
```

Không dùng `abs(actual - expected) < 0.01` nếu hợp đồng yêu cầu làm tròn chính xác đến cent. Một sai lệch 0.009 có thể vẫn là sai nghiệp vụ.

### 7.3. Dữ liệu cần sinh

- Giá trị có đúng hai chữ số thập phân.
- Giá trị có nhiều số 0 ở cuối.
- Giá trị ngay giữa hai mức làm tròn.
- Giá trị âm nếu được hỗ trợ.
- Giá trị gần giới hạn lớn nhất.
- Tổng nhiều dòng gây ra khác biệt giữa làm tròn từng dòng và làm tròn tổng.
- Currency có precision khác nhau.

### 7.4. Kiểm tra mất mát tích lũy

Thực hiện round-trip một lần và nhiều lần. Nếu mỗi lần chuyển đổi lại làm tròn thêm, kết quả có thể trôi dần.

Với phép chiếu `P` idempotent, kỳ vọng:

```text
P(P(amount)) = P(amount)
```

Và sau lần round-trip đầu tiên, các lần tiếp theo không làm thay đổi giá trị đã chuẩn hóa.

## 8. Ví dụ 4: Ngày giờ, instant và timezone

Ngày giờ thường có nhiều khái niệm khác nhau: instant trên trục thời gian, local date-time, offset, timezone và cách hiển thị. Round-trip cần xác định đại lượng nào phải giữ.

### 8.1. Bảo toàn instant

Ví dụ:

```text
2026-06-01T09:00:00+07:00
2026-06-01T02:00:00Z
```

Hai biểu diễn trên cùng chỉ một instant. Nếu chuyển về UTC rồi khôi phục theo offset ban đầu, test nên so sánh instant. Nếu hợp đồng yêu cầu giữ cả offset hoặc timezone gốc, cần kiểm tra thêm metadata đó.

### 8.2. Local time không có timezone

`2026-06-01 09:00` không tự xác định một instant nếu thiếu timezone hoặc offset. Không được tự gắn UTC hoặc timezone mặc định mà không có quy tắc.

Với dữ liệu local time, test cần xác minh:

- Timezone nào được áp dụng.
- Có giữ local wall-clock time hay chuyển thành instant.
- Cách xử lý thời điểm mơ hồ hoặc không tồn tại khi đổi giờ mùa hè.
- Có lưu timezone gốc nếu cần hiển thị lại theo vùng ban đầu không.

### 8.3. Trường hợp biên

- Ngay trước, đúng tại và ngay sau thời điểm hết hạn.
- Đầu ngày và cuối ngày theo timezone nghiệp vụ.
- Chuyển tháng, chuyển năm và năm nhuận.
- Offset dương và âm.
- Local time mơ hồ hoặc không tồn tại ở timezone có DST.
- Timestamp ở độ chính xác giây, millisecond hoặc microsecond.

### 8.4. Oracle theo ngữ nghĩa

Nếu mục tiêu là giữ instant, so sánh epoch hoặc instant đã chuẩn hóa. Nếu mục tiêu là giữ thời gian hiển thị tại địa phương, so sánh local date-time và timezone theo hợp đồng. Không chỉ so sánh chuỗi timestamp nếu định dạng có thể thay đổi nhưng instant vẫn đúng.

## 9. Ví dụ 5: Unicode và chuẩn hóa văn bản

Một ký tự hiển thị có thể có nhiều cách biểu diễn Unicode. Ví dụ, chữ có dấu có thể được biểu diễn bằng code point dựng sẵn hoặc ký tự cơ sở kết hợp dấu.

### 9.1. Exact round-trip và normalized round-trip

Nếu hệ thống phải giữ nguyên chuỗi code point, round-trip cần bảo toàn biểu diễn ban đầu. Nếu hệ thống chủ động chuẩn hóa NFC, kết quả có thể khác code point nhưng tương đương theo quy tắc chuẩn hóa.

Property cho chuẩn hóa:

```text
normalized = normalizeNfc(input)
restored = decode(encode(normalized))
assert restored == normalized
assert normalizeNfc(restored) == restored
```

Nếu yêu cầu là bảo toàn nội dung hiển thị nhưng cho phép chuẩn hóa, so sánh theo quy tắc đã định nghĩa. Không tự động bỏ dấu, đổi chữ hoa/thường hoặc loại ký tự vì những thay đổi đó có thể làm đổi định danh hoặc ý nghĩa.

### 9.2. Trường hợp cần kiểm tra

- NFC và NFD.
- Dấu kết hợp.
- Emoji và sequence nhiều code point.
- Ký tự ngoài BMP.
- Ký tự điều khiển hoặc ký tự không hợp lệ trong định dạng.
- Chuỗi có byte encoding lỗi.
- Giới hạn độ dài theo byte, code point hoặc grapheme cluster.

### 9.3. Tránh chuẩn hóa ngoài hợp đồng

Nếu mã định danh phân biệt hoa/thường hoặc có số 0 đầu, không áp dụng case folding hay parse số. Nếu tìm kiếm không phân biệt dấu, đó có thể là quy tắc cho chỉ mục tìm kiếm, không nhất thiết là quy tắc lưu trữ gốc.

## 10. Ví dụ 6: Chuyển đổi có mất mát như nén ảnh

Với nén ảnh JPEG, giải mã ảnh sau nén thường không tạo ra đúng từng pixel của ảnh gốc. Round-trip identity tuyệt đối không phù hợp.

### 10.1. Định nghĩa chất lượng mong đợi

Hợp đồng cần xác định tiêu chí như:

- Kích thước ảnh và tỷ lệ khung hình.
- Không đổi orientation hoặc quy tắc xử lý orientation.
- Dải màu hoặc color profile được hỗ trợ.
- Ngưỡng chất lượng theo metric phù hợp.
- Giới hạn kích thước file.
- Metadata nào được giữ hoặc bỏ.

Metric có thể là PSNR, SSIM hoặc tiêu chí khác được dự án chọn. Metric và ngưỡng phải phù hợp với mục tiêu hiển thị; không có một ngưỡng phổ quát cho mọi loại ảnh.

### 10.2. Tách thuộc tính bảo toàn chính xác và thuộc tính gần đúng

| Thuộc tính | Kỳ vọng có thể áp dụng |
|---|---|
| Chiều rộng và chiều cao | Bảo toàn chính xác nếu không resize |
| Orientation | Giữ hoặc chuẩn hóa theo hợp đồng |
| Pixel | Có thể khác do nén mất dữ liệu |
| Chất lượng hình ảnh | Nằm trong ngưỡng metric đã định |
| Metadata EXIF | Giữ hoặc loại theo chính sách |
| File size | Không nhất thiết bằng bản gốc |

### 10.3. Test nhiều lần nén

Nén rồi giải mã nhiều lần có thể làm chất lượng suy giảm thêm. Nếu sản phẩm chỉ hứa chất lượng sau một lần encode, test cần ghi rõ số chu kỳ. Nếu quy trình có thể lưu và xuất lại nhiều lần, kiểm tra suy giảm tích lũy và xác định giới hạn được chấp nhận.

Không so sánh ảnh chỉ bằng kích thước file hoặc chỉ bằng một metric nếu các thuộc tính quan trọng khác như orientation và metadata chưa được kiểm tra.

## 11. Ví dụ 7: Schema migration và tương thích phiên bản

Migration chuyển dữ liệu từ schema cũ sang schema mới. Một số trường có thể được đổi tên, gộp, tách hoặc loại bỏ. Round-trip ngược về schema cũ có thể không khôi phục được dữ liệu đã loại bỏ.

### 11.1. Mô hình migration

```text
schema v1 --migrate--> schema v2
schema v2 --read/export--> representation v1-compatible
```

Nếu schema v2 chứa trường mới, phép chiếu về v1 có thể bỏ trường đó. Nếu trường v1 được gộp vào cấu trúc v2, cần xác định thông tin nào vẫn có thể khôi phục.

### 11.2. Kiểm tra mapping theo trường

| Schema cũ | Schema mới | Quy tắc |
|---|---|---|
| `fullName` | `firstName`, `lastName` | Tách theo quy tắc được xác nhận; trường hợp tên phức tạp cần xử lý rõ |
| `amountCents` | `amount` decimal | Chuyển đơn vị chính xác, không mất cent |
| `statusCode` | `status` enum | Ánh xạ từng mã; mã không biết có quy tắc riêng |
| `legacyNote` | Không còn | Chỉ loại nếu migration policy cho phép |
| Không có | `createdBy` | Giá trị mặc định hoặc nguồn bổ sung được quy định |

Không giả định mọi tên đầy đủ đều có thể tách chính xác thành hai phần. Nếu phép chuyển đổi không đảo ngược được, phải xác định thông tin gốc được giữ ở đâu hoặc được phép mất.

### 11.3. Test migration lặp và idempotency

Migration thường cần an toàn khi chạy lại hoặc phải từ chối chạy lần hai. Test xác minh đúng hành vi được quy định:

- Chạy migration một lần tạo schema và dữ liệu đúng.
- Chạy lại không nhân đôi hoặc làm biến đổi thêm dữ liệu nếu migration được thiết kế idempotent.
- Rollback hoặc export tương thích tuân theo chính sách.
- Bản ghi lỗi được báo cáo và không bị âm thầm bỏ qua.
- Tổng số bản ghi và quan hệ tham chiếu được giữ theo mapping.

### 11.4. Không gọi migration mất dữ liệu là round-trip thành công tuyệt đối

Nếu trường đã bị loại, không thể khẳng định `v1 → v2 → v1` bằng `v1` ban đầu. Hãy so sánh với projection đã phê duyệt và kiểm tra riêng các trường được yêu cầu giữ.

## 12. Các quan hệ metamorphic liên quan đến round-trip

Metamorphic testing dùng quan hệ giữa nhiều lần chạy để kiểm tra hệ thống khi không dễ biết output chính xác cho mọi input. Round-trip là một dạng quan hệ metamorphic phổ biến.

### 12.1. Identity relation

Với phép chuyển đổi bảo toàn:

```text
D(E(x)) = x
```

Ví dụ: serialize/parse object trong miền kiểu được hỗ trợ, hoặc encode/decode byte không mất dữ liệu.

### 12.2. Projection relation

Với phép chuyển đổi có mất mát được xác định:

```text
D(E(x)) = P(x)
```

Ví dụ: làm tròn decimal, loại trường không được định dạng đích hỗ trợ hoặc chuẩn hóa Unicode theo quy tắc.

### 12.3. Canonicalization relation

Với biểu diễn B có nhiều dạng hợp lệ:

```text
E(D(y)) = C(y)
```

`C(y)` là biểu diễn canonical. Một lần parse rồi serialize có thể chuẩn hóa khoảng trắng, thứ tự key hoặc format mà không đổi ngữ nghĩa.

### 12.4. Idempotence relation

Với phép chuẩn hóa `N`:

```text
N(N(x)) = N(x)
```

Ví dụ: chuẩn hóa Unicode, chuẩn hóa format hoặc migration được thiết kế idempotent. Nếu lần thứ hai tiếp tục thay đổi dữ liệu, có thể tồn tại mất mát tích lũy hoặc logic không ổn định.

### 12.5. Commutativity khi hợp đồng cho phép

Đôi khi thứ tự hai phép biến đổi độc lập không làm thay đổi kết quả:

```text
T1(T2(x)) = T2(T1(x))
```

Ví dụ, chuẩn hóa khoảng trắng và chuẩn hóa một số trường độc lập có thể giao hoán nếu định nghĩa không tương tác. Nhưng không giả định tính giao hoán: làm tròn trước hay sau khi cộng nhiều dòng có thể tạo kết quả khác nhau. Chỉ kiểm tra quan hệ này khi quy tắc xác nhận thứ tự không quan trọng.

### 12.6. Composition relation

Nếu `A → B → C` và có một phép chuyển trực tiếp `A → C`, có thể so sánh hai đường đi theo ngữ nghĩa:

```text
convertAC(x) ≈ convertBC(convertAB(x))
```

Quan hệ này hữu ích khi thay thế pipeline chuyển đổi hoặc thêm một định dạng trung gian. Nếu hai đường đi có quy tắc làm tròn hoặc chuẩn hóa khác nhau, cần định nghĩa expected relation thay vì giả định bằng nhau tuyệt đối.

## 13. Round-trip với nhiều bước và mất mát tích lũy

Một chuỗi chuyển đổi có thể gồm nhiều bước: object → JSON → message queue → database → export CSV → import lại. Mỗi bước có thể giữ hoặc biến đổi dữ liệu.

### 13.1. Kiểm tra từng ranh giới

Nếu chỉ kiểm tra đầu vào ban đầu và kết quả cuối, khi có sai lệch sẽ khó xác định bước nào làm mất dữ liệu. Nên có test ở từng ranh giới quan trọng:

1. Sau serialize.
2. Sau truyền qua message.
3. Sau lưu database.
4. Sau đọc lại.
5. Sau export.
6. Sau import.

Không cần tạo một test tích hợp cho mọi bước nếu test component hoặc contract test có thể xác minh riêng. Tuy nhiên, cần có một số test end-to-end để chứng minh toàn chuỗi hoạt động.

### 13.2. Tạo loss budget nếu có sai số

Với các phép chuyển đổi gần đúng, xác định sai số được phép ở từng bước và tổng sai số cuối. Nếu từng bước có sai số `e_i`, không mặc định sai số tổng bằng sai số lớn nhất; nó phụ thuộc phép biến đổi và cách sai số cộng dồn.

Ví dụ, nếu mỗi bước làm tròn đến hai chữ số, việc lặp lại nhiều lần có thể tạo sai lệch khác với chỉ làm tròn một lần ở cuối. Cần mô phỏng chính chuỗi xử lý theo hợp đồng.

### 13.3. So sánh checkpoint

Ghi các trường trọng yếu tại từng checkpoint và xác định biến đổi dự kiến. Điều này giúp tìm đúng ranh giới nơi dữ liệu thay đổi ngoài ý muốn.

### 13.4. Kiểm tra dữ liệu sau nhiều vòng

Chạy một, hai và nhiều vòng round-trip phù hợp với cách hệ thống được sử dụng. Nếu phép chiếu hoặc canonicalization được kỳ vọng ổn định, kết quả sau vòng đầu phải ổn định ở các vòng sau.

## 14. Thiết kế generator cho round-trip

Generator cần tạo cả dữ liệu phổ biến, dữ liệu biên và dữ liệu có cấu trúc đặc biệt. Với phép chuyển đổi có mất mát, cần gắn nhãn trường hợp để biết expected projection nào áp dụng.

### 14.1. Tạo dữ liệu theo lớp

Với object:

- Object nhỏ với các trường bắt buộc.
- Object đầy đủ mọi trường tùy chọn.
- Field null, missing và empty.
- Chuỗi Unicode và chuỗi gần giới hạn.
- Số nguyên lớn và decimal có scale.
- Array rỗng, một phần tử, nhiều phần tử và phần tử trùng nếu cho phép.
- Trường không biết hoặc metadata mở rộng.

### 14.2. Tạo dữ liệu gần biên biểu diễn

Ví dụ:

- Số lớn nhất có thể biểu diễn chính xác trong định dạng đích.
- Timestamp tại độ chính xác tối đa được hỗ trợ.
- Chuỗi ở giới hạn byte sau encoding.
- Decimal có nhiều chữ số hơn định dạng đích.
- CSV cell chứa quote, comma và newline.
- Ảnh có kích thước, orientation hoặc metadata ở giới hạn.

### 14.3. Tạo invalid data riêng

Các trường hợp như byte hỏng, schema không hợp lệ, trường bắt buộc thiếu hoặc giá trị vượt miền cần generator riêng. Expected behavior có thể là từ chối, báo lỗi hoặc áp dụng fallback theo hợp đồng.

Không đưa dữ liệu hỏng vào valid round-trip generator rồi coi việc decoder từ chối là lỗi. Hai loại test có mục tiêu khác nhau.

### 14.4. Shrinking giữ điều kiện gây lỗi

Nếu lỗi xuất hiện khi có Unicode kết hợp, shrinker không nên xóa dấu kết hợp rồi làm biến mất lỗi. Nếu lỗi liên quan tới đúng biên decimal, shrinker phải giữ quan hệ với ngưỡng. Nếu lỗi do hai trường phụ thuộc, shrinker phải giữ cặp giá trị cần thiết.

Lưu cả input gốc và input đã shrink cùng seed, phiên bản generator và phép chuyển đổi.

## 15. Các trường hợp dễ bị bỏ sót

### 15.1. Missing, null và empty

Ba trạng thái này có thể khác nhau:

- Field không xuất hiện.
- Field xuất hiện với giá trị null.
- Field xuất hiện với chuỗi hoặc collection rỗng.

Định dạng trung gian có thể gộp chúng lại. Test phải xác định khác biệt nào cần giữ và phép chiếu nào được phép áp dụng.

### 15.2. Default value

Nếu field bị thiếu, parser có thể gán default. Khi serialize lại, field có thể xuất hiện với giá trị mặc định. Đây có thể là hành vi đúng nếu hợp đồng quy định, nhưng không còn là byte-for-byte round-trip.

Test cần phân biệt giá trị do người dùng cung cấp với giá trị mặc định do hệ thống thêm nếu sự khác biệt đó có ý nghĩa.

### 15.3. Unknown fields

Một phiên bản mới có thể gửi field mà phiên bản cũ không biết. Decoder có thể bỏ qua, giữ lại hoặc từ chối. Nếu cần forward compatibility, bỏ field không biết có thể làm mất thông tin khi round-trip qua phiên bản cũ.

Test version compatibility cần xác định chính sách unknown field và kiểm tra dữ liệu có thể quay lại phiên bản mới hay không.

### 15.4. Thứ tự và duplicate

Một số định dạng giữ thứ tự phần tử; một số cấu trúc không bảo đảm thứ tự key. Duplicate key hoặc duplicate header có thể gây hành vi không rõ ràng. Test cần xác định parser từ chối, chọn phần tử đầu/cuối hay áp dụng quy tắc nào.

### 15.5. Encoding và newline

UTF-8, BOM, CRLF và LF có thể ảnh hưởng byte nhưng không nhất thiết ảnh hưởng nội dung. Nếu hợp đồng yêu cầu chuẩn hóa newline, so sánh sau chuẩn hóa; nếu cần bảo toàn byte gốc, kiểm tra chính xác byte.

### 15.6. Precision và overflow

Định dạng đích có thể giới hạn integer, decimal hoặc timestamp. Test giá trị sát giới hạn và xác minh hệ thống từ chối hoặc chuyển đổi theo quy tắc. Không chấp nhận overflow âm thầm hoặc wrap-around.

### 15.7. Metadata và provenance

Thông tin nguồn, tác giả, thời điểm tạo, checksum hoặc lineage có thể không nằm trong payload chính. Nếu cần truy vết, phải xác định metadata được giữ ở đâu và cách liên kết với dữ liệu sau chuyển đổi.

## 16. Test case minh họa: xuất rồi nhập dữ liệu khách hàng

Giả sử hệ thống có object khách hàng với các trường:

- `customerId`: chuỗi định danh.
- `displayName`: Unicode text.
- `creditLimit`: decimal có hai chữ số thập phân.
- `createdAt`: timestamp có offset.
- `middleName`: optional, có thể missing, null hoặc có chuỗi.
- `internalRiskScore`: trường nội bộ không được export.

Export CSV có schema được công bố, trong đó `customerId`, `displayName`, `creditLimit` và `createdAt` được xuất. `middleName` được biểu diễn theo quy tắc riêng. `internalRiskScore` bị loại có chủ đích.

### 16.1. Test case chính

**TC-RT-CUSTOMER-01 — CSV round-trip giữ các trường được hỗ trợ**

- **Mục tiêu:** Xác minh export rồi import CSV giữ nguyên các trường được bảo toàn và chỉ mất trường được phép loại.
- **Nguồn:** Export schema, import schema và chính sách bảo vệ trường nội bộ.
- **Tiền điều kiện:** Có customer fixture với mã định danh có số 0 đầu, tên Unicode, credit limit hợp lệ, timestamp có offset và middleName có giá trị.
- **Dữ liệu:** `customerId = "000045"`; `displayName` có dấu tiếng Việt; `creditLimit = 1234.50`; `createdAt` có offset được hỗ trợ; `middleName` là chuỗi có dấu phẩy.
- **Hành động:** Export customer thành CSV, sau đó import lại bằng đúng schema.
- **Kết quả kỳ vọng:** Các trường được hỗ trợ giữ nguyên theo quy tắc kiểu và ngữ nghĩa; `internalRiskScore` không xuất hiện; nội dung `middleName` được parse đúng dù chứa dấu phẩy.
- **Assertion:** `customerId` vẫn là chuỗi `"000045"`; tên Unicode tương đương chính xác theo quy tắc encoding; credit limit giữ giá trị và scale theo hợp đồng; `createdAt` giữ instant; `middleName` giữ nội dung; trường nội bộ không có trong export.
- **Bằng chứng:** CSV đã export, schema import, object sau import và so sánh từng trường.
- **Giới hạn:** Nếu định dạng không thể phân biệt null với empty, cần xác nhận phép chiếu được phép trước khi đánh dấu test pass.

### 16.2. Các biến thể cần bổ sung

| Test | Dữ liệu | Điểm cần xác minh |
|---|---|---|
| RT-02 | `middleName` missing | Quy tắc bỏ cột hoặc default |
| RT-03 | `middleName = null` | Null có phân biệt với missing không |
| RT-04 | `middleName = ""` | Chuỗi rỗng có được giữ không |
| RT-05 | `customerId = "000000"` | Không suy luận thành số |
| RT-06 | Tên có quote, comma và newline | CSV escaping và parse đúng cell |
| RT-07 | `creditLimit` tại precision limit | Không mất chữ số ngoài quy tắc |
| RT-08 | Timestamp sát thời điểm biên | Instant và offset theo hợp đồng |
| RT-09 | CSV bị thiếu header bắt buộc | Từ chối với lỗi có thể xác định |
| RT-10 | CSV có cột không biết | Bỏ qua, giữ lại hoặc từ chối theo policy |

## 17. Đo lường và báo cáo kết quả round-trip

Không nên chỉ báo cáo “round-trip pass” cho cả object nếu một số trường đã được bỏ qua hoặc không so sánh.

### 17.1. Báo cáo theo trường

Với mỗi trường, ghi:

- Bắt buộc giữ, được phép chuẩn hóa hay được phép loại.
- Comparator được sử dụng.
- Kết quả actual và expected.
- Mức độ sai lệch nếu có.
- Bằng chứng và nguồn quy tắc.

### 17.2. Báo cáo theo lớp dữ liệu

Ghi rõ lớp nào đã được thử: phổ biến, biên, Unicode, missing/null/empty, precision, unknown field, schema version hoặc invalid input.

### 17.3. Phân biệt kết quả

- **Exact pass:** biểu diễn được giữ chính xác theo hợp đồng.
- **Semantic pass:** biểu diễn thay đổi nhưng ý nghĩa được giữ theo comparator.
- **Projected pass:** mất mát đúng theo projection đã phê duyệt.
- **Fail:** có thông tin quan trọng bị mất hoặc thay đổi ngoài hợp đồng.
- **Blocked / needs clarification:** chưa có oracle hoặc môi trường phù hợp.

Không gộp projected pass vào exact pass. Báo cáo cần giúp người đọc biết chính xác loại bằng chứng đã có.

### 17.4. Coverage và traceability

Liên kết từng test với:

- Requirement hoặc acceptance criteria.
- Schema/contract version.
- Field mapping hoặc projection rule.
- Data class và boundary.
- Property hoặc metamorphic relation.
- Kết quả thực thi và bằng chứng.

Nếu schema thay đổi, có thể truy vấn được test nào bị ảnh hưởng và trường nào cần review lại.

## 18. Lỗi thường gặp khi kiểm thử round-trip

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Luôn so sánh byte hoặc object tuyệt đối | False failure khi thứ tự hoặc format không có ý nghĩa | Định nghĩa semantic equality hoặc canonicalization |
| Dùng comparator quá lỏng | Che mất trường hoặc kiểu bị thay đổi | So sánh từng trường theo hợp đồng |
| Cho rằng mọi chuyển đổi phải lossless | Expected result sai với định dạng có mất mát | Định nghĩa projection rõ ràng |
| Chấp nhận mọi sai lệch nhỏ | Mất thông tin ngoài dự kiến | Đặt metric và tolerance có căn cứ |
| Expected dùng cùng encoder/decoder | Lỗi chung ở hai chiều có thể bị bỏ lọt | Dùng oracle độc lập |
| Chỉ test một chiều | Bỏ sót lỗi khi đọc hoặc ghi lại | Kiểm tra cả hai hướng khi hợp đồng yêu cầu |
| Không kiểm tra nhiều vòng | Không thấy mất mát tích lũy | Kiểm tra idempotence và round-trip lặp |
| Không phân biệt missing/null/empty | Mất ngữ nghĩa của field | Tạo dữ liệu riêng cho từng trạng thái |
| Không test số 0 đầu và kiểu | Mã định danh bị đổi thành số | Khai báo schema và assertion kiểu |
| Bỏ qua timezone | Cùng chuỗi nhưng sai instant hoặc ngược lại | So sánh theo instant/local time đúng mục tiêu |
| Không test Unicode | Hỏng dấu, normalization hoặc độ dài | Tạo NFC/NFD, ký tự kết hợp và encoding cases |
| Không ghi rõ trường được phép mất | Mất dữ liệu bị coi là hành vi đúng | Duy trì mapping và projection đã review |
| Không lưu input lỗi | Khó tái lập | Lưu seed, file, payload và phiên bản schema |

## 19. Quy trình thiết kế round-trip test

1. **Xác định hai biểu diễn:** ghi rõ dạng nguồn, dạng đích và từng bước chuyển đổi.
2. **Xác định miền đầu vào:** schema, kiểu, giới hạn, trạng thái và dữ liệu thực tế.
3. **Lập bảng bảo toàn:** phân loại từng trường thành exact, semantic, normalized hoặc intentionally lossy.
4. **Định nghĩa comparator hoặc projection:** xác định cách tính expected độc lập với implementation.
5. **Xác định chiều kiểm tra:** A→B→A, B→A→B hoặc cả hai.
6. **Tạo generator:** dữ liệu thường gặp, biên, trường hợp hiếm và invalid riêng.
7. **Viết property:** identity, projection, canonicalization, idempotence hoặc quan hệ composition.
8. **Kiểm tra lỗi và tác động:** dữ liệu sai phải được từ chối hoặc xử lý theo hợp đồng, không gây side effect ngoài ý muốn.
9. **Thực thi nhiều vòng khi cần:** kiểm tra mất mát tích lũy và tính ổn định.
10. **Lưu bằng chứng:** input, output từng bước, schema, seed, actual/expected và phiên bản.
11. **Đánh giá khoảng trống:** trường chưa có oracle, định dạng chưa hỗ trợ hoặc lớp dữ liệu chưa được sinh.
12. **Cập nhật regression:** giữ các ví dụ từng phát hiện lỗi và mapping rule tương ứng.

## 20. Checklist trước khi chốt round-trip test

- [ ] Đã xác định rõ biểu diễn nguồn, đích và chuỗi chuyển đổi.
- [ ] Đã xác định miền dữ liệu và phiên bản schema.
- [ ] Đã phân biệt bình đẳng biểu diễn với tương đương ngữ nghĩa.
- [ ] Mỗi trường được phân loại: exact, semantic, normalized hoặc intentionally lossy.
- [ ] Mọi phép mất thông tin đều có projection hoặc quy tắc được phê duyệt.
- [ ] Comparator và oracle độc lập với implementation đang kiểm tra.
- [ ] Đã kiểm tra trường bị mất, trường thừa và default ngoài ý muốn.
- [ ] Đã xem xét missing, null, empty và unknown fields.
- [ ] Đã xem xét kiểu, số 0 đầu, decimal precision và overflow.
- [ ] Đã xem xét timezone, offset, locale và độ chính xác timestamp.
- [ ] Đã xem xét Unicode, encoding, newline, quote và delimiter.
- [ ] Đã kiểm tra cả hai chiều khi hợp đồng yêu cầu.
- [ ] Đã kiểm tra idempotence hoặc nhiều vòng nếu có nguy cơ mất mát tích lũy.
- [ ] Đã kiểm tra invalid input và tác động khi chuyển đổi thất bại.
- [ ] Đã lưu input, output từng bước, seed và phiên bản để tái lập.
- [ ] Kết quả exact, semantic, projected, fail và blocked được báo cáo riêng.
- [ ] Test được truy vết đến requirement, schema, field mapping hoặc risk.

Round-trip test không đơn thuần hỏi dữ liệu có quay về giống hệt ban đầu hay không. Nó phải xác minh đúng loại thông tin được bảo toàn, đúng quy tắc chuẩn hóa và đúng phần mất mát được cho phép. Khi định nghĩa equality, projection và oracle rõ ràng, round-trip trở thành một quan hệ metamorphic có thể kiểm tra và truy vết, giúp phát hiện những sai lệch âm thầm qua serialize, lưu trữ, export/import, chuyển đổi thời gian, văn bản, số liệu và phiên bản schema.
