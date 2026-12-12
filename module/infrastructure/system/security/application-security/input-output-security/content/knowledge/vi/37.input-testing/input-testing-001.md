# Test allowlist và boundary value

Input validation là một lớp kiểm soát quan trọng khi dữ liệu đi vào ứng dụng. Một validator tốt cần xác định chính xác giá trị nào được chấp nhận, giá trị nào bị từ chối và cách xử lý những trường hợp nằm sát giới hạn. Hai kỹ thuật nền tảng là allowlist testing và boundary value analysis: allowlist kiểm tra tập giá trị hoặc cấu trúc được phép; boundary testing tập trung vào các điểm ngay tại, ngay dưới và ngay trên giới hạn.

Kiểm thử không nên chỉ xác nhận một vài input hợp lệ và một vài chuỗi bị cấm. Nhiều lỗi bảo mật xuất hiện ở những trường hợp sát ranh giới: số vượt miền biểu diễn, chuỗi dài hơn giới hạn một byte, mảng có thêm một phần tử, timestamp lệch timezone, Unicode có nhiều biểu diễn hoặc dữ liệu được decode ở tầng sau. Một bộ test có hệ thống giúp phát hiện lỗi validation, bypass do canonicalization không nhất quán và sai lệch giữa các tầng xử lý.

Bài học này thuộc phạm vi kiểm thử input trong thiết kế kiểm soát dữ liệu không tin cậy. Trọng tâm là xây dựng allowlist rõ ràng, chia lớp tương đương, xác định boundary đúng theo hợp đồng, kiểm thử cả dữ liệu đã canonicalize và dữ liệu sau parser, rồi bảo đảm input bị từ chối không tạo side effect.

## Kết quả cần đạt

Sau bài học, người phát triển có thể:

- Thiết kế allowlist cho kiểu, format, enum và cấu trúc dữ liệu.
- Phân biệt allowlist với denylist và hiểu giới hạn của từng cách.
- Chia miền đầu vào thành các lớp tương đương để chọn test có hệ thống.
- Áp dụng boundary value analysis cho min/max, độ dài, số lượng và kích thước.
- Kiểm tra byte length, Unicode code point và grapheme cluster đúng yêu cầu.
- Kiểm thử numeric overflow, precision, timestamp và giá trị đặc biệt.
- Xác định thứ tự decode, canonicalization và validation nhất quán.
- Kiểm thử nested object, collection, file upload và URL/path input.
- Kết hợp unit test, integration test, property-based test và fuzzing.
- Xác nhận input không hợp lệ bị từ chối an toàn, không gây side effect hoặc rò rỉ thông tin.

## 1. Allowlist là gì?

Allowlist mô tả tập giá trị, cấu trúc hoặc hành vi mà ứng dụng chủ động chấp nhận. Mọi thứ nằm ngoài tập đã định nghĩa đều bị từ chối hoặc xử lý theo chính sách rõ ràng.

Ví dụ một API nhận trạng thái đơn hàng:

~~~ts
const allowedStatuses = new Set([
  "pending",
  "paid",
  "cancelled"
]);

function parseStatus(value: unknown): "pending" | "paid" | "cancelled" {
  if (
    typeof value !== "string" ||
    !allowedStatuses.has(value)
  ) {
    throw new ValidationError("Invalid status");
  }

  return value as "pending" | "paid" | "cancelled";
}
~~~

Validator chỉ chấp nhận ba giá trị đã công bố. Chuỗi khác, kiểu khác hoặc giá trị không đúng case đều bị từ chối.

### 1.1 Allowlist theo loại dữ liệu

Allowlist có thể được áp dụng cho:

- Enum và trạng thái nghiệp vụ.
- Tên field được phép trong API.
- Sort key và filter operator.
- MIME type được hỗ trợ.
- File extension sau khi xác minh nội dung.
- URL scheme và host được phép.
- Path segment trong logical path.
- HTTP method và header được chấp nhận.
- Ký tự hoặc format của identifier.
- Cấu trúc nested object và số lượng phần tử.

Allowlist phải xuất phát từ hợp đồng nghiệp vụ và threat model. Không chọn tập giá trị chỉ vì dễ viết regex.

### 1.2 Allowlist không có nghĩa chỉ chấp nhận ASCII

Một số field như username kỹ thuật, currency code hoặc internal identifier có thể dùng ASCII theo hợp đồng. Nhưng tên người, địa chỉ, nội dung mô tả và nhiều dữ liệu quốc tế cần Unicode.

Không áp dụng một regex ASCII chung cho mọi trường. Xác định rõ field nào là identifier máy, field nào là văn bản người dùng, rồi xây policy phù hợp.

### 1.3 Allowlist cấu trúc tốt hơn lọc ký tự

Với object JSON, chỉ chấp nhận key đã định nghĩa và kiểu dữ liệu tương ứng. Ví dụ API cập nhật profile có thể cho phép displayName và avatarId, nhưng không cho phép client gửi role, tenantId hoặc isAdmin.

~~~ts
type ProfileUpdate = {
  displayName?: string;
  avatarId?: string | null;
};

function parseProfileUpdate(input: unknown): ProfileUpdate {
  if (
    input === null ||
    typeof input !== "object" ||
    Array.isArray(input)
  ) {
    throw new ValidationError("Expected an object");
  }

  const record = input as Record<string, unknown>;
  const allowedKeys = new Set(["displayName", "avatarId"]);

  for (const key of Object.keys(record)) {
    if (!allowedKeys.has(key)) {
      throw new ValidationError("Unknown field");
    }
  }

  const result: ProfileUpdate = {};

  if ("displayName" in record) {
    if (typeof record.displayName !== "string") {
      throw new ValidationError("Invalid displayName");
    }
    result.displayName = record.displayName;
  }

  if ("avatarId" in record) {
    if (
      record.avatarId !== null &&
      typeof record.avatarId !== "string"
    ) {
      throw new ValidationError("Invalid avatarId");
    }
    result.avatarId = record.avatarId;
  }

  return result;
}
~~~

Ví dụ minh họa strict allowlist cho một DTO. Trong production, schema validation library được duy trì có thể giảm code thủ công, nhưng cần cấu hình rõ unknown field, coercion, nullability và nested validation.

## 2. Allowlist và denylist

Denylist định nghĩa những giá trị hoặc mẫu bị cấm. Ví dụ chặn một số ký tự, từ khóa hoặc extension. Denylist hữu ích cho các quy tắc bổ sung, nhưng thường khó bao phủ toàn bộ cú pháp và cách biểu diễn.

| Cách | Câu hỏi | Điểm mạnh | Giới hạn |
|---|---|---|---|
| Allowlist | Điều gì được phép? | Hợp đồng rõ, dễ review | Cần định nghĩa đầy đủ use case hợp lệ |
| Denylist | Điều gì bị cấm? | Có thể chặn mẫu nguy hiểm đã biết | Dễ bỏ sót biến thể, encoding hoặc cú pháp mới |
| Kết hợp | Giá trị có đúng contract và không vi phạm policy bổ sung? | Hỗ trợ nhiều lớp kiểm soát | Cần tránh quy tắc mâu thuẫn |

Không dựa vào denylist như cách duy nhất để ngăn SQL injection, XSS hoặc path traversal. Dùng parameterized query, output encoding theo context, sanitizer, path containment và API an toàn tương ứng.

### 2.1 Test allowlist phải thử cả ngoài tập

Với enum ba giá trị, không chỉ test ba giá trị hợp lệ. Hãy kiểm tra:

- Chuỗi rỗng.
- Chuỗi có khoảng trắng đầu/cuối.
- Khác chữ hoa/thường.
- Giá trị gần giống nhưng không hợp lệ.
- Kiểu number, boolean, null hoặc array.
- Object thay cho string.
- Chuỗi dài bất thường.
- Unicode lookalike nếu field chỉ cho phép token ASCII.
- Key lạ trong object.

Không tự trim hoặc lowercase nếu hợp đồng không cho phép. Chuẩn hóa có thể làm hai giá trị khác nhau trở thành cùng một token; cần quyết định rõ.

## 3. Phân lớp tương đương

Equivalence partitioning chia miền đầu vào thành các lớp mà validator dự kiến xử lý cùng cách. Thay vì thử mọi giá trị, chọn một hoặc nhiều đại diện từ mỗi lớp.

Ví dụ field quantity nhận integer từ 1 đến 100:

| Lớp | Ví dụ | Kết quả mong đợi |
|---|---:|---|
| Dưới min | 0, -1 | Từ chối |
| Hợp lệ | 1, 25, 100 | Chấp nhận |
| Trên max | 101, 1000 | Từ chối |
| Sai kiểu | "10", 10.5, true | Từ chối nếu contract yêu cầu integer JSON |
| Giá trị đặc biệt | null, NaN, Infinity | Từ chối |
| Biểu diễn bất thường | số rất lớn, exponent | Theo contract và giới hạn parser |

Nếu API cho phép chuỗi số và coercion, lớp sai kiểu cần được định nghĩa lại: có thể chấp nhận "10" sau parse nghiêm ngặt nhưng phải từ chối "10abc", chuỗi rỗng và biểu diễn mơ hồ.

### 3.1 Chọn đại diện cho mỗi lớp

Một test case tốt nên đại diện cho một hành vi cụ thể. Nếu lớp invalid gồm sai kiểu, sai format và vượt range, hãy tách chúng vì có thể đi qua các nhánh code khác nhau.

Không cần test hàng trăm giá trị ngẫu nhiên nếu các lớp chưa được xác định. Bắt đầu từ contract, sau đó bổ sung test theo bug lịch sử và fuzzing.

### 3.2 Phân lớp theo ngữ cảnh

Cùng một chuỗi có thể hợp lệ trong một field nhưng không hợp lệ trong field khác.

- Dấu slash hợp lệ trong URL path nhưng không hợp lệ trong file name đơn.
- Unicode hợp lệ trong displayName nhưng không hợp lệ trong enum token.
- Dấu phần trăm hợp lệ trong nội dung văn bản nhưng cần parse đúng trong URL.
- Dấu nháy hợp lệ trong JSON string nhưng không được nối trực tiếp vào SQL.
- Một URL HTTPS hợp lệ về cú pháp vẫn có thể không thuộc host allowlist.

Do đó, test phải gắn với schema và sink thực tế, không dùng một hàm validate chung cho mọi string.

## 4. Boundary value analysis

Boundary value analysis tập trung vào giá trị tại và xung quanh giới hạn. Lỗi thường xuất hiện ở phép so sánh nhỏ hơn/thay vì nhỏ hơn hoặc bằng, sai đơn vị, overflow hoặc cắt chuỗi.

Với miền đóng min đến max, các giá trị cơ bản:

- min - 1: ngay dưới giới hạn.
- min: đúng giới hạn dưới.
- min + 1: ngay trên giới hạn dưới.
- Một giá trị hợp lệ ở giữa.
- max - 1: ngay dưới giới hạn trên.
- max: đúng giới hạn trên.
- max + 1: ngay trên giới hạn trên.

Ví dụ quantity từ 1 đến 100:

| Giá trị | Mong đợi |
|---:|---|
| 0 | Reject |
| 1 | Accept |
| 2 | Accept |
| 50 | Accept |
| 99 | Accept |
| 100 | Accept |
| 101 | Reject |

Đây là tập test tối thiểu cho giới hạn inclusive. Nếu min/max là exclusive, kết quả tại đúng ranh giới phải đổi theo contract.

### 4.1 Xác định inclusive hay exclusive

Không suy luận từ tên min/max. Hợp đồng phải ghi rõ:

- minLength = 1 nghĩa là ít nhất một đơn vị.
- maxLength = 80 thường bao gồm 80.
- greaterThan = 0 không bao gồm 0.
- greaterThanOrEqual = 0 có bao gồm 0.
- Range thời gian có thể là [start, end) để tránh overlap giữa hai khoảng.
- Rate limit có thể cho phép đúng N request trong cửa sổ, request N+1 bị từ chối.

Test đúng tại boundary giúp phát hiện sai khác giữa mô tả, code và database constraint.

### 4.2 Test hai phía của mỗi boundary

Nếu giới hạn là 80 ký tự, hãy test 79, 80 và 81. Nếu giới hạn là 10 MB, test đúng số byte được cho phép và thêm một byte.

Không chỉ test min-1 và max+1. Giá trị ngay tại biên thường là nơi phát hiện lỗi off-by-one.

## 5. Độ dài: byte, code point và grapheme

Khái niệm “độ dài chuỗi” không duy nhất. Runtime có thể đếm UTF-16 code unit, Unicode code point, grapheme cluster hoặc byte khi encode.

Ví dụ một emoji có thể gồm nhiều code point; ký tự có dấu có thể được biểu diễn bằng một code point dựng sẵn hoặc một base character kết hợp dấu.

Trước khi đặt giới hạn, xác định đơn vị:

- Byte UTF-8: thường phù hợp với giới hạn database, transport hoặc storage.
- Unicode code point: phù hợp với giới hạn số code point.
- Grapheme cluster: gần với số ký tự người dùng nhìn thấy.
- UTF-16 code unit: đơn vị mà một số API/runtime dùng khi tính length.

### 5.1 Test đúng đơn vị

Giả sử database column có giới hạn 255 bytes UTF-8. Một chuỗi 255 ký tự ASCII chỉ chiếm 255 bytes, nhưng 255 ký tự tiếng Việt hoặc emoji có thể vượt giới hạn byte.

Test cần có:

- 254, 255 và 256 bytes ASCII.
- Chuỗi Unicode có byte length sát giới hạn.
- Chuỗi có dấu kết hợp.
- Emoji ngoài BMP.
- Chuỗi hỗn hợp ASCII và Unicode.
- Chuỗi sau normalization.
- Chuỗi vượt giới hạn trước nhưng vừa giới hạn sau canonicalization, nếu policy cho phép.

Không kiểm tra String.length rồi giả định nó bằng byte length. Dùng encoder thực tế, ví dụ Buffer.byteLength(value, "utf8") trong Node.js, nếu contract quy định byte.

### 5.2 Không cắt chuỗi giữa ký tự

Nếu ứng dụng cần truncate, phải cắt theo đơn vị phù hợp và bảo đảm kết quả vẫn hợp lệ. Cắt byte tùy tiện có thể làm hỏng UTF-8. Cắt UTF-16 giữa surrogate pair có thể tạo chuỗi không hợp lệ. Với nội dung người dùng, cắt theo grapheme cluster có thể cho trải nghiệm tốt hơn.

Tuy nhiên, validator bảo mật thường nên từ chối dữ liệu vượt giới hạn thay vì âm thầm cắt, trừ khi hợp đồng sản phẩm quy định rõ truncate.

## 6. Boundary cho số và kiểu dữ liệu

Numeric input có nhiều ranh giới hơn min/max nghiệp vụ:

- Miền integer của database.
- Miền biểu diễn chính xác của runtime.
- Overflow khi chuyển kiểu.
- Decimal scale và rounding.
- Dấu âm và số 0.
- Scientific notation.
- NaN và Infinity.
- Chuỗi rỗng hoặc khoảng trắng.
- Dấu phân cách hàng nghìn theo locale.

Ví dụ parse integer nghiêm ngặt:

~~~ts
function parsePageSize(value: unknown): number {
  if (
    typeof value !== "number" ||
    !Number.isSafeInteger(value) ||
    value < 1 ||
    value > 100
  ) {
    throw new ValidationError("Invalid page size");
  }

  return value;
}
~~~

Nếu API nhận số từ query string, cần parse chuỗi theo contract rồi kiểm tra toàn bộ chuỗi đã được tiêu thụ. Không dùng parseInt("12abc") rồi chấp nhận kết quả 12 nếu contract yêu cầu chuỗi số nguyên hợp lệ.

### 6.1 Test numeric boundaries

Với page size từ 1 đến 100:

- -1, 0, 1, 2.
- 99, 100, 101.
- 1.5.
- Chuỗi "1", "01", "+1", "1e2" theo policy.
- Chuỗi rỗng, khoảng trắng, dấu phân cách locale.
- Giá trị integer rất lớn.
- NaN, Infinity khi input có thể đến từ code nội bộ.
- Giá trị vượt Number.MAX_SAFE_INTEGER nếu dùng JavaScript Number.

### 6.2 Decimal và tiền tệ

Với số tiền, test cả range và scale:

- Số âm nếu không được phép.
- 0 và giá trị nhỏ nhất.
- Giá trị lớn nhất.
- Thêm một đơn vị nhỏ nhất vượt max.
- Số chữ số thập phân đúng scale.
- Nhiều hơn scale một chữ số.
- Rounding half-up/half-even theo policy.
- Scientific notation nếu API không cho phép.
- Currency code ngoài allowlist.

Không dùng floating-point để so sánh tiền tệ nếu cần độ chính xác thập phân. Kiểm thử representation cuối cùng gửi database và event.

## 7. Boundary cho ngày giờ và thời gian

Date/time validation cần xác định format, timezone và miền nghiệp vụ.

Các trường hợp cần test:

- Ngày sớm nhất và muộn nhất được phép.
- Một ngày trước/sau boundary.
- Tháng có 28, 29, 30 và 31 ngày.
- Ngày nhuận và năm nhuận.
- Timestamp có timezone UTC và offset khác.
- Timestamp không có timezone.
- Thời điểm chuyển DST nếu hệ thống dùng timezone có DST.
- Timestamp có fractional seconds.
- Epoch âm hoặc quá lớn.
- Khoảng thời gian start/end bằng nhau hoặc bị đảo ngược.

Nếu contract yêu cầu ISO 8601 có timezone, từ chối chuỗi thiếu timezone thay vì dùng timezone mặc định của server. Không để locale hoặc cấu hình máy quyết định cách parse.

### 7.1 Range thời gian half-open

Một số hệ thống dùng khoảng [start, end), bao gồm start và không bao gồm end. Cách này giúp hai khoảng liên tiếp không overlap.

Ví dụ:

~~~text
Khoảng A: [09:00, 10:00)
Khoảng B: [10:00, 11:00)
~~~

Test phải xác nhận 10:00 không thuộc khoảng A nhưng thuộc khoảng B. Ghi rõ quy tắc này trong API contract.

## 8. Boundary cho array, object và pagination

Input dạng collection cần kiểm tra số lượng, độ sâu và kích thước tổng thể.

Ví dụ API cho phép tối đa 100 item:

- Array rỗng nếu được phép.
- 1 item.
- 99 item.
- 100 item.
- 101 item.
- Phần tử null hoặc sai kiểu.
- Một phần tử có object lồng quá sâu.
- Duplicate ID.
- Key lạ trong nested object.
- Array có kiểu trộn lẫn.
- Tổng payload vượt giới hạn dù số item nằm trong giới hạn.

Pagination cần test page size min/max, page number âm, offset lớn, cursor sai format và cursor hết hạn. Không chỉ validate query parameter; query database cũng cần giới hạn để tránh offset hoặc result set quá lớn.

### 8.1 Duplicate key và parser behavior

Một số định dạng hoặc parser có thể xử lý duplicate object key khác nhau. Nếu gateway, validator và application parser chọn giá trị đầu/cuối khác nhau, có thể xảy ra parser differential.

Với JSON input, cân nhắc từ chối duplicate key nếu stack hỗ trợ và field ảnh hưởng quyền hoặc nghiệp vụ nhạy cảm. Test cùng payload qua gateway và application parser để bảo đảm cách diễn giải nhất quán.

## 9. Canonicalization trước validation

Một giá trị có thể có nhiều biểu diễn. URL percent encoding, Unicode normalization, case folding, separator conversion và whitespace trimming có thể thay đổi ý nghĩa.

Quy trình cần được xác định rõ:

1. Nhận bytes theo protocol.
2. Decode đúng một lần tại boundary quy định.
3. Từ chối encoding lỗi hoặc mơ hồ.
4. Canonicalize theo policy của field.
5. Validate dạng canonical theo allowlist và boundary.
6. Sử dụng chính giá trị đã validate.
7. Không decode hoặc normalize lại ở tầng sau theo quy tắc khác.

Không validate một biểu diễn rồi sử dụng một biểu diễn khác.

### 9.1 Test trước và sau canonicalization

Với URL hoặc path, test:

- Ký tự percent-encoded.
- Encoded separator.
- Double-encoded sequence.
- Dot segment.
- Unicode NFC/NFD.
- Case variation.
- Khoảng trắng đầu/cuối.
- Control character.
- Invalid encoding.

Mục tiêu là mọi tầng có cùng cách hiểu. Nếu API contract yêu cầu từ chối encoded slash, hãy từ chối ở boundary thích hợp; không để reverse proxy decode sau khi validator đã chạy.

### 9.2 Không normalize quá mức

Normalization có thể làm thay đổi dữ liệu hợp lệ hoặc tạo collision. Ví dụ NFKC có thể biến một số ký tự compatibility thành dạng khác. Không áp dụng một dạng normalization chung cho mọi field.

- Identifier kỹ thuật: policy có thể yêu cầu ASCII hoặc NFC và case normalization.
- Display name: thường cần giữ Unicode theo policy ngôn ngữ.
- Password: không tự trim hoặc normalize trừ khi hợp đồng xác thực định nghĩa rõ.
- URL/path: parse và canonicalize theo chuẩn tương ứng.
- Token: giữ representation chính xác, không tự lowercase hoặc trim.

Test phải phản ánh semantics của từng field.

## 10. Boundary cho URL, hostname và identifier

Một URL hợp lệ về cú pháp chưa chắc được phép sử dụng. Allowlist cần xét scheme, host, port và đôi khi path.

Test:

- Scheme được phép và không được phép.
- HTTP so với HTTPS.
- Host đúng, host gần giống và suffix giả.
- Port mặc định và port khác.
- Userinfo trong URL.
- Fragment/query.
- IDN/punycode.
- Trailing dot trong hostname.
- IPv4/IPv6 literal nếu không được hỗ trợ.
- URL quá dài.
- Redirect tới origin khác.
- Encoded host hoặc separator.

Với identifier, test min/max length, ký tự đầu/cuối, case, Unicode, separator và reserved word. Không dùng regex lỏng thay parser URL hoặc hostname library.

## 11. Boundary cho file upload

File upload có nhiều lớp giới hạn:

- Kích thước request body.
- Kích thước file.
- Số file.
- Tên file.
- Độ dài tên theo byte.
- MIME type và extension.
- Magic bytes và cấu trúc định dạng.
- Số pixel hoặc dimension ảnh.
- Số entry và kích thước giải nén archive.
- Compression ratio.
- Độ sâu archive hoặc nested document.

Ví dụ giới hạn file 10 MiB:

- 10 MiB - 1 byte.
- Đúng 10 MiB.
- 10 MiB + 1 byte.
- Request có multipart overhead vượt giới hạn dù file nhỏ.
- Nhiều file mà tổng dung lượng vượt max.
- File khai báo MIME hợp lệ nhưng nội dung khác.
- File rỗng nếu không được phép.
- Tên file Unicode dài.
- Archive giải nén lớn hơn giới hạn.

Đặt giới hạn ở cả reverse proxy, web server, application và storage. Nếu mỗi tầng dùng đơn vị hoặc ngưỡng khác nhau, test để phát hiện chênh lệch.

## 12. Boundary cho header và message field

Dữ liệu có thể đi vào HTTP header, log field hoặc message metadata. Kiểm tra:

- CR/LF và control character.
- Giá trị rỗng.
- Độ dài tối đa.
- Header lặp.
- Case-insensitive header name.
- Whitespace quanh giá trị.
- Unicode không được phép trong field.
- Duplicate message metadata key.
- Ký tự separator và delimiter.
- Giá trị enum không được hỗ trợ.

Không cho input tùy ý trở thành header name hoặc tên metadata. Dùng allowlist tên header/field, giới hạn value và API builder chuẩn. Test cả response header và request parsing ở gateway.

## 13. Thiết kế bộ test từ contract

Một bộ test nên bắt đầu bằng bảng đặc tả:

| Thuộc tính | Ví dụ | Quy tắc |
|---|---|---|
| Kiểu | integer | Không coercion từ string |
| Miền | 1 đến 100 | Inclusive |
| Độ dài | 1 đến 80 | Unicode code point |
| Format | enum | Một trong các giá trị cố định |
| Nullability | optional, nullable | Missing khác null |
| Canonicalization | NFC | Trước allowlist check |
| Unknown field | forbidden | Reject |
| Tổng kích thước | tối đa 8 KiB | Byte UTF-8 |

Từ bảng này, tạo:

- Positive tests: đại diện các giá trị hợp lệ.
- Negative tests: từng lớp invalid.
- Boundary tests: min-1, min, min+1, max-1, max, max+1.
- Cross-field tests: hai field hợp lệ riêng nhưng kết hợp không hợp lệ.
- State tests: input hợp lệ ở trạng thái này nhưng không ở trạng thái khác.
- Regression tests: bug đã sửa không tái xuất hiện.

### 13.1 Cross-field validation

Một payload có thể có từng field hợp lệ nhưng tổng thể sai:

- startDate sau endDate.
- currency không phù hợp với account.
- quantity nhân unitPrice vượt giới hạn.
- country không hỗ trợ postal code format đã gửi.
- file extension không khớp detected media type.
- pagination cursor không thuộc filter hiện tại.

Test phải bao phủ quy tắc liên field và trạng thái, không chỉ validate từng field độc lập.

## 14. Ví dụ test boundary tự động

Ví dụ validator giới hạn page size:

~~~ts
function validatePageSize(value: unknown): number {
  if (
    typeof value !== "number" ||
    !Number.isSafeInteger(value) ||
    value < 1 ||
    value > 100
  ) {
    throw new ValidationError("Invalid page size");
  }

  return value;
}

describe("validatePageSize", () => {
  test.each([1, 2, 50, 99, 100])(
    "accepts %s",
    (value) => {
      expect(validatePageSize(value)).toBe(value);
    }
  );

  test.each([0, -1, 101, 1.5, NaN, Infinity])(
    "rejects %s",
    (value) => {
      expect(() => validatePageSize(value)).toThrow();
    }
  );

  test.each(["10", "", null, true, {}, []])(
    "rejects wrong type %s",
    (value) => {
      expect(() => validatePageSize(value)).toThrow();
    }
  );
});
~~~

Bộ test tách nhóm valid, out-of-range, non-integer và wrong type. Nếu API nhận query string, cần thêm test cho parser chuỗi và đảm bảo không chấp nhận prefix số một cách vô tình.

### 14.1 Test không chỉ assert exception

Ở integration test, kiểm tra:

- HTTP status và error code đúng.
- Không có dữ liệu nhạy cảm trong response.
- Không có database write hoặc message publish.
- Không tạo file hoặc side effect.
- Không tiêu thụ quá nhiều CPU/memory.
- Request ID có thể nối tới log nội bộ.
- Log không chứa raw secret hoặc control character.

Validation thất bại phải dừng trước side effect hoặc rollback đầy đủ theo transaction design.

## 15. Property-based testing và fuzzing

Unit test thủ công bao phủ các trường hợp đã nghĩ tới. Property-based testing tạo nhiều giá trị theo generator và kiểm tra invariant. Fuzzing khám phá các chuỗi, cấu trúc hoặc byte sequence bất thường mà test writer có thể bỏ sót.

Một số invariant hữu ích:

- Giá trị được chấp nhận luôn thỏa schema.
- Giá trị bị từ chối không tạo side effect.
- Canonicalization lặp lại không làm thay đổi kết quả sau lần đầu nếu policy yêu cầu idempotent.
- Parser và validator không diễn giải cùng payload khác nhau.
- Response không chứa field ngoài allowlist.
- Độ dài bytes không vượt giới hạn.
- Serializer output parse lại được theo cùng contract.

### 15.1 Generator cần có chiến lược

Tạo generator cho:

- Số sát min/max và số cực lớn.
- Chuỗi Unicode và control characters.
- Array có kích thước sát giới hạn.
- Object có key lạ, duplicate key nếu parser hỗ trợ test bytes.
- URL có encoding và hostname biến thể.
- Path segment có separator và dot segment.
- File có header/magic bytes không khớp extension.
- JSON/XML có cấu trúc lồng sâu.

Giới hạn thời gian và kích thước fuzz test. Giữ seed hoặc input tái hiện bug để biến phát hiện thành regression test.

### 15.2 Fuzzing không thay test boundary

Fuzzing không bảo đảm mọi boundary đã được thử. Một generator ngẫu nhiên có thể không bao giờ tạo đúng maxLength hoặc max+1. Duy trì bộ boundary test deterministic bên cạnh fuzzing.

## 16. Kiểm thử tại nhiều tầng

Validation có thể tồn tại ở gateway, controller, service, database và storage. Mỗi tầng có mục đích khác nhau.

| Tầng | Điều cần kiểm tra |
|---|---|
| Reverse proxy/API gateway | Body size, header size, URL parsing, rate limit |
| Framework parser | JSON depth, duplicate key, content type |
| DTO/schema validator | Kiểu, field allowlist, range, nullability |
| Service/domain | Business rule, cross-field rule, authorization |
| Database | Constraint, precision, transaction |
| File/object storage | Size, key, media type, ownership |
| Message publisher | Event schema, payload size, allowed fields |

Không chỉ kiểm thử controller unit test. Integration test cần đi qua parser thật và driver thật để phát hiện khác biệt giữa tầng.

### 16.1 Parser differential

Nếu gateway, WAF và ứng dụng diễn giải input khác nhau, attacker có thể khai thác chênh lệch. Ví dụ một tầng decode percent-encoding, tầng khác không decode; một parser chọn query key đầu, parser khác chọn key cuối.

Test cùng một corpus qua toàn bộ chain và xác nhận:

- Các tầng đồng ý về path, query và body structure.
- Duplicate key được xử lý thống nhất.
- Content-Type và charset không bị diễn giải khác.
- Ký tự encoded không trở thành separator sau validation.
- Error handling nhất quán.

## 17. Các lỗi triển khai thường gặp

- **Chỉ test một giá trị hợp lệ:** bỏ sót ranh giới và lớp invalid.
- **Chỉ dùng denylist:** bỏ sót biến thể encoding hoặc cú pháp mới.
- **Không xác định inclusive/exclusive:** gây lỗi off-by-one.
- **Đếm ký tự bằng String.length:** sai khi contract giới hạn byte hoặc grapheme.
- **Coercion quá rộng:** chuỗi rỗng, prefix number hoặc kiểu lạ có thể được chấp nhận.
- **Validate trước canonicalization:** tầng sau thay đổi giá trị và bypass kiểm tra.
- **Decode nhiều lần:** tạo separator hoặc dot segment sau validation.
- **Dùng một regex cho mọi field:** phá dữ liệu hợp lệ và không phản ánh context.
- **Không test unknown field:** mass assignment có thể lọt qua.
- **Không test nested array/object:** payload sâu hoặc lớn có thể gây cạn tài nguyên.
- **Chỉ test unit:** bỏ sót parser, proxy và database behavior.
- **Fuzzing thay boundary tests:** generator có thể không chạm đúng điểm giới hạn.
- **Chỉ assert lỗi:** không phát hiện side effect đã xảy ra trước validation.
- **Không giữ regression corpus:** lỗi đã sửa có thể quay lại.

## 18. Checklist trước khi phát hành

- [ ] Mỗi field có contract về kiểu, format, range và nullability.
- [ ] Allowlist được dùng cho enum, identifier và object keys phù hợp.
- [ ] Unknown field được reject hoặc xử lý theo policy rõ.
- [ ] Không dựa vào denylist làm kiểm soát duy nhất.
- [ ] Có equivalence partition cho valid, invalid và special values.
- [ ] Có test min-1, min, min+1, max-1, max, max+1.
- [ ] Inclusive/exclusive boundary được ghi rõ.
- [ ] Length limit ghi rõ byte, code point hay grapheme.
- [ ] Có test Unicode, normalization và control characters.
- [ ] Numeric overflow, precision, decimal scale và special number được test.
- [ ] Date/time có format, timezone và range rõ ràng.
- [ ] Array, object depth, collection count và total payload có giới hạn.
- [ ] URL/path/header/file input có policy theo context.
- [ ] Decode và canonicalization diễn ra đúng thứ tự, không lặp ngoài ý muốn.
- [ ] Gateway và application diễn giải input nhất quán.
- [ ] Có cross-field và state-dependent validation tests.
- [ ] Invalid input không tạo database write, file write hoặc message publish.
- [ ] Có unit và integration tests qua parser/driver thực tế.
- [ ] Có property-based/fuzz tests với giới hạn tài nguyên.
- [ ] Bug đã sửa được lưu thành regression case.
- [ ] Error response và log không làm lộ raw input hoặc dữ liệu nhạy cảm.

## Kết luận

Test allowlist và boundary value bắt đầu từ một hợp đồng input rõ ràng: field nào được phép, kiểu gì, range nào, độ dài tính theo đơn vị nào và canonicalization diễn ra ở đâu. Chia miền thành lớp tương đương để chọn test đại diện, sau đó kiểm tra min-1, min, min+1, max-1, max và max+1. Bổ sung trường hợp Unicode, overflow, null, unknown field, nested collection, URL/path và parser differential. Kết hợp unit, integration, property-based test và fuzzing; đồng thời xác nhận input bị từ chối không tạo side effect. Một validator đáng tin cậy phải được kiểm thử trên chính representation và đường xử lý mà hệ thống sử dụng.
