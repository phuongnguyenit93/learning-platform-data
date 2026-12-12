# Phân biệt string, number, boolean, date và enum

## Mục tiêu và phạm vi

Mỗi trường đầu vào cần một kiểu dữ liệu và hợp đồng giá trị rõ ràng. Nếu ứng dụng xem mọi dữ liệu là chuỗi, hoặc tự động ép kiểu theo cách của runtime, những giá trị như `"false"`, `"0"`, `"2026-02-31"` hay `"12abc"` có thể được diễn giải khác với ý định của API. Sai khác đó dẫn tới lỗi nghiệp vụ, kiểm soát quyền sai, dữ liệu không nhất quán và đôi khi tạo ra lỗ hổng bảo mật.

Bài học này thuộc chương **Kiểu và ràng buộc dữ liệu** của miền **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY**. Miền học tập trung thiết kế kiểm soát dữ liệu không tin cậy khi vào và ra khỏi ứng dụng; phân biệt input validation, canonicalization, sanitization và output encoding theo từng ngữ cảnh HTML, JavaScript, URL hoặc JSON. Việc xác định đúng kiểu dữ liệu là lớp nền để phòng chống injection, XSS, xử lý tệp nguy hiểm và rò rỉ dữ liệu qua log, API hoặc shell.

Trọng tâm của bài là phân biệt năm nhóm thường gặp:

- **string**: văn bản, mã định danh hoặc dữ liệu ký tự có quy tắc.
- **number**: số nguyên hoặc số thập phân có miền giá trị và độ chính xác được xác định.
- **boolean**: giá trị logic chỉ có `true` hoặc `false`.
- **date/time**: ngày lịch, thời điểm hoặc thời lượng; mỗi loại có ý nghĩa và cách biểu diễn khác nhau.
- **enum**: một giá trị được chọn từ tập mã đã định nghĩa.

Kiểu dữ liệu trả lời câu hỏi “giá trị thuộc loại nào?”. Ràng buộc (constraint) trả lời “giá trị nào trong loại đó được chấp nhận?”. Một trường `number` vẫn cần giới hạn min/max, độ chính xác và đơn vị; một trường `string` vẫn cần giới hạn độ dài, Unicode và grammar; một `enum` vẫn cần kiểm tra trạng thái và quyền chuyển đổi. Validation phải diễn ra ở server trước khi dữ liệu được dùng trong thao tác nghiệp vụ.

## 1. Kiểu dữ liệu là một phần của hợp đồng API

Đừng suy ra kiểu dữ liệu chỉ từ tên trường. `accountNumber` có thể là string vì cần giữ số 0 ở đầu; `quantity` thường là integer; `isEnabled` là boolean; `birthDate` là ngày lịch; `status` là enum. Cần xác định rõ ý nghĩa nghiệp vụ và biểu diễn trên wire format.

| Kiểu | Ví dụ biểu diễn JSON | Ý nghĩa | Ràng buộc thường gặp |
| --- | --- | --- | --- |
| string | `"00127"`, `"Lan Nguyễn"` | Văn bản hoặc mã có định dạng ký tự. | Độ dài, charset/Unicode, grammar, khoảng trắng, mẫu và tính duy nhất. |
| number | `127`, `19.95` | Đại lượng số có thể tính toán. | Integer/decimal, min/max, độ chính xác, đơn vị, giới hạn an toàn. |
| boolean | `true`, `false` | Cờ logic hai trạng thái. | Chấp nhận đúng boolean; quy tắc cho giá trị vắng mặt hoặc null. |
| date/time | `"2026-12-12"`, `"2026-12-12T09:30:00+07:00"` | Ngày lịch hoặc thời điểm theo chuẩn đã chọn. | Định dạng, ngày tồn tại, offset/múi giờ, khoảng thời gian. |
| enum | `"pending"`, `"approved"` | Mã thuộc tập lựa chọn hữu hạn. | Tập mã hợp lệ, trạng thái hiện tại, chuyển trạng thái được phép. |

JSON không có kiểu ngày hoặc enum riêng. Ngày và enum thường được truyền dưới dạng string, nhưng server vẫn phải parse/validate theo ngữ nghĩa riêng. Cũng cần nhớ query parameter, path parameter và HTTP header thường được framework cung cấp dưới dạng chuỗi; không thể giả định chúng đã là number hoặc boolean chỉ vì tên tham số gợi ý như vậy.

Ví dụ, JSON sau có các kiểu khác nhau:

```json
{
  "accountCode": "00127",
  "quantity": 3,
  "isActive": false,
  "startDate": "2026-12-12",
  "status": "pending"
}
```

`accountCode` là string để giữ số 0 ở đầu; `quantity` là number nguyên; `isActive` là boolean; `startDate` là string trên JSON nhưng cần được parse thành ngày lịch; `status` là string trên JSON nhưng phải khớp enum server định nghĩa.

### 1.1. Không ép kiểu ngầm

Ép kiểu ngầm (implicit coercion) khiến cùng một đầu vào có thể cho kết quả khác nhau giữa ngôn ngữ, framework hoặc phiên bản thư viện. Ví dụ trong JavaScript:

```js
Boolean("false")  // true: chuỗi không rỗng là truthy
Number("12abc")   // NaN
Number("")        // 0
String(false)     // "false"
```

Những phép chuyển đổi này có thể hữu ích trong tính toán nội bộ nhưng không phải chính sách parse đầu vào. Đặc biệt, không dùng `Boolean(value)` để đọc cờ từ query string hoặc form. Hãy chấp nhận đúng các biểu diễn được hợp đồng công bố, chuyển đổi tường minh và từ chối trường hợp còn mơ hồ.

Ví dụ query `?enabled=false` thường được framework trả thành chuỗi `"false"`. Nếu code dùng `if (Boolean(query.enabled))`, kết quả lại là `true`. Hãy so sánh chính xác `"true"` hoặc `"false"`, hoặc dùng parser có schema rõ ràng.

### 1.2. Phân biệt trường vắng mặt, null và giá trị mặc định

Trong JSON, ba trường hợp sau không tương đương:

```json
{ }
{ "nickname": null }
{ "nickname": "" }
```

- **Vắng mặt**: client không gửi trường. Với PATCH, điều này thường có nghĩa là không thay đổi trường đó.
- **null**: client gửi giá trị null rõ ràng. API cần quy định null có nghĩa xóa, bỏ trống hay không hợp lệ.
- **Chuỗi rỗng**: client gửi một string có độ dài bằng không; có thể khác với null hoặc vắng mặt.

Đừng tự động thay mọi giá trị sai hoặc vắng mặt bằng `false`, `0`, ngày hiện tại hay trạng thái mặc định. Fallback như vậy có thể làm thay đổi nghiệp vụ hoặc tạo ra hành vi cấp quyền ngoài dự kiến. Hãy định nghĩa riêng trường bắt buộc, tùy chọn, nullable và default; default nên do server áp dụng theo hợp đồng.

## 2. String: văn bản và mã ký tự

String phù hợp với văn bản tự do, tên, email, mã định danh dạng ký tự, slug và những giá trị mà số 0 ở đầu hoặc cách biểu diễn là một phần của ý nghĩa. Không chuyển mã có hình thức toàn chữ số thành number nếu phép tính số học không phải mục đích của trường.

### 2.1. Xác định ràng buộc chuỗi

Với mỗi trường string, hãy quy định:

- Độ dài tối thiểu và tối đa; xác định độ dài tính theo byte, code point hay grapheme cluster nếu điều đó quan trọng.
- Có cho phép chuỗi rỗng hoặc chỉ chứa khoảng trắng hay không.
- Có trim khoảng trắng đầu/cuối không; nếu có, áp dụng nhất quán trước khi kiểm tra và lưu.
- Bộ ký tự hoặc grammar được phép; ưu tiên Unicode cho nội dung tự nhiên và allowlist hẹp cho mã kỹ thuật.
- Cách chuẩn hóa Unicode, ví dụ NFC khi cần so sánh các biểu diễn tương đương.
- Có cho phép ký tự điều khiển, newline hoặc tab không; nếu không, từ chối chúng theo chính sách.
- Có cần duy nhất, không phân biệt hoa thường hoặc không phân biệt dấu hay không.

Trong JavaScript, `string.length` đếm UTF-16 code unit, không phải số ký tự người dùng nhìn thấy. Một emoji có thể chiếm nhiều code unit; một ký tự có dấu có thể được tạo từ một code point hoặc một chuỗi code point kết hợp. Nếu giới hạn nhằm bảo vệ dung lượng, giới hạn byte UTF-8 có thể phù hợp; nếu giới hạn nhằm trải nghiệm người dùng, cần chọn phép đo code point hoặc grapheme cluster và diễn đạt rõ.

Không áp dụng một allowlist ASCII chung cho mọi string. Tên người và nội dung đa ngôn ngữ cần Unicode; mã slug hoặc mã giao dịch có thể chỉ cho phép chữ thường ASCII, chữ số và dấu phân cách cụ thể. Quy tắc phải xuất phát từ mục đích của trường.

### 2.2. String vẫn là dữ liệu không tin cậy

Một string đã validate vẫn có thể chứa dấu nháy, dấu ngoặc hoặc ký tự có ý nghĩa trong HTML, JavaScript, URL, SQL hay shell. Validation chuỗi không thay thế output encoding và API an toàn:

- Khi hiển thị HTML, dùng template auto-escaping hoặc DOM API như `textContent`; tránh đưa string vào `innerHTML`.
- Khi tạo URL, parse URL và encode từng path/query component; allowlist scheme và host nếu điều hướng.
- Khi truy vấn SQL, dùng prepared statement/parameterized query.
- Khi chạy process, tránh shell; dùng API truyền đối số riêng.
- Khi ghi log, dùng logger có cấu trúc, escape ký tự điều khiển và che dữ liệu nhạy cảm.

Không lưu một string đã HTML-escape như thể nó an toàn ở mọi nơi. Cùng dữ liệu có thể được xuất ra HTML, JSON, email, URL hoặc log; encoding phải được chọn tại sink theo ngữ cảnh đích.

## 3. Number: số nguyên, số thập phân và độ chính xác

Number dùng cho đại lượng có ý nghĩa số học. Trước khi chọn kiểu, hãy xác định đơn vị, phạm vi, độ chính xác và phép tính cần thực hiện. Không phải chuỗi gồm chữ số nào cũng là number: số tài khoản, mã bưu chính, số điện thoại và mã sản phẩm thường phải là string.

### 3.1. Integer và decimal

**Integer** phù hợp với số lượng đếm, số lần thử hoặc số phần tử. Kiểm tra rằng giá trị thực sự là số nguyên và nằm trong miền nghiệp vụ. **Decimal** phù hợp với tỷ lệ, trọng lượng hoặc tiền khi cần phần thập phân; phải quy định số chữ số thập phân và cách làm tròn.

JavaScript dùng kiểu `number` theo IEEE 754 double precision. Các số nguyên chỉ được biểu diễn chính xác trong phạm vi an toàn từ `-(2^53 - 1)` đến `2^53 - 1`. Giá trị lớn hơn có thể bị làm tròn khi parse JSON. Với ID số lớn hoặc bộ đếm lớn, cân nhắc truyền dưới dạng string theo grammar rõ ràng hoặc dùng kiểu số nguyên lớn ở tầng ứng dụng và cơ sở dữ liệu.

Với tiền, tránh dùng floating-point nhị phân cho phép tính kế toán. Có thể lưu đơn vị nhỏ nhất bằng integer (ví dụ xu) nếu quy tắc tiền tệ phù hợp, hoặc dùng decimal có độ chính xác cố định. Phải xác định currency và scale; `100` không có ý nghĩa đầy đủ nếu không biết đó là 100 đồng, 100 xu hay 100 đơn vị tiền khác.

### 3.2. Parse và kiểm tra number nghiêm ngặt

Không chỉ gọi `Number()` hoặc `parseInt()` rồi tin kết quả. `parseInt("12abc", 10)` có thể trả về `12`, trong khi toàn bộ input không đúng định dạng số nguyên. Kiểm tra theo thứ tự:

1. Xác nhận kiểu wire format được phép: JSON number hay chuỗi số theo grammar của query/form.
2. Parse toàn bộ giá trị bằng parser nghiêm ngặt; từ chối phần dư, dấu phân cách locale không được hỗ trợ và giá trị không hữu hạn.
3. Kiểm tra integer/decimal, giới hạn min/max và độ chính xác.
4. Kiểm tra quan hệ nghiệp vụ, đơn vị và quyền sử dụng giá trị.

Ví dụ JavaScript:

```ts
function requireSafeQuantity(value: unknown): number {
  if (typeof value !== "number" || !Number.isSafeInteger(value)) {
    throw validationError("quantity_must_be_safe_integer");
  }
  if (value < 1 || value > 1000) {
    throw validationError("quantity_out_of_range");
  }
  return value;
}

function parseQueryInteger(raw: string): number {
  // Hợp đồng query: chỉ chữ số ASCII, không dấu, không khoảng trắng.
  if (!/^[0-9]+$/.test(raw)) {
    throw validationError("invalid_integer_format");
  }
  const value = Number(raw);
  if (!Number.isSafeInteger(value) || value > 1000) {
    throw validationError("integer_out_of_range");
  }
  return value;
}
```

Hàm query chỉ nhận chữ số ASCII, parse thành number rồi kiểm tra safe integer và giới hạn. Điều quan trọng là không để phần dư hoặc định dạng ngoài hợp đồng được chấp nhận. Với decimal, dùng parser/decimal library phù hợp thay vì thay dấu phẩy bằng dấu chấm một cách tùy tiện.

### 3.3. Giới hạn số và chống lỗi tài nguyên

Giới hạn number không chỉ là quy tắc nghiệp vụ. Page size quá lớn, số vòng lặp quá cao, độ sâu đệ quy hoặc thời gian chờ quá dài có thể gây cạn CPU/bộ nhớ. Các phép nhân, cộng hoặc chuyển đổi đơn vị cũng có thể overflow ở kiểu số có giới hạn.

Đặt min/max cho số trang, số phần tử, timeout, số lần thử và kích thước upload; kiểm tra overflow trước phép tính nhạy cảm. Không để giá trị âm bị ép thành unsigned hoặc chuyển đổi modulo theo cách runtime/database thực hiện. Dùng constraint ở database để bảo vệ invariant quan trọng khi nhiều đường ghi cùng tồn tại.

## 4. Boolean: chỉ hai giá trị logic

Boolean biểu diễn một quyết định hai trạng thái. Trong JSON, boolean phải là literal `true` hoặc `false`, không phải string `"true"`, number `1` hoặc `0`, trừ khi một giao thức legacy công bố rõ cách chuyển đổi.

Query parameter và form thường đến dưới dạng string. Nếu endpoint nhận `?enabled=true`, hãy parse chính xác tập biểu diễn đã công bố, ví dụ chỉ `true` và `false` viết thường. Từ chối `yes`, `1`, `on`, `TRUE` hoặc chuỗi rỗng nếu hợp đồng không cho phép chúng. Không tự chọn một quy tắc khác nhau ở từng endpoint.

Ví dụ:

```ts
function parseStrictBoolean(raw: unknown): boolean {
  if (raw === true || raw === false) return raw;
  if (raw === "true") return true;
  if (raw === "false") return false;
  throw validationError("invalid_boolean");
}
```

Ở đây string chỉ được chấp nhận vì hàm minh họa có thể phục vụ cả JSON và query sau khi đã tách nguồn. Trong API JSON thuần, nên yêu cầu `typeof value === "boolean"`; trong query, nhận string rồi parse theo quy tắc riêng. Không dùng một hàm chuyển đổi lỏng cho mọi nguồn.

Đặc biệt cẩn thận với giá trị vắng mặt và null. Nếu `marketingOptIn` không được gửi, có thể giữ nguyên lựa chọn hiện tại; nếu được gửi `false`, đó là yêu cầu tắt; nếu gửi `null`, chỉ chấp nhận khi API định nghĩa ý nghĩa riêng. Một boolean sai kiểu không nên âm thầm trở thành `false`, nhất là với cờ bảo mật, quyền riêng tư hoặc trạng thái kích hoạt.

Boolean cũng không thay thế authorization. Trường `isAdmin: true` do client gửi không cấp quyền quản trị; quyền phải được xác định từ principal và policy phía server.

## 5. Date và time: phân biệt ngày lịch, thời điểm và thời lượng

Date/time thường bị xử lý sai vì cùng được biểu diễn dưới dạng string. Trước tiên phải xác định ứng dụng muốn lưu một **ngày lịch**, một **thời điểm toàn cục**, một **giờ địa phương** hay một **thời lượng**.

| Khái niệm | Ví dụ | Ý nghĩa và cách biểu diễn |
| --- | --- | --- |
| Ngày lịch (date-only) | `2026-12-12` | Một ngày trên lịch, không có giờ hay múi giờ; phù hợp ngày sinh hoặc ngày hiệu lực. |
| Thời điểm (instant) | `2026-12-12T02:30:00Z` | Một điểm duy nhất trên dòng thời gian; cần offset hoặc `Z`, thường lưu UTC. |
| Giờ địa phương theo múi giờ | `2026-12-12 09:30`, `Asia/Ho_Chi_Minh` | Giờ trên lịch địa phương; cần ngày, giờ và múi giờ để xác định thời điểm. |
| Thời lượng (duration) | `PT90M` hoặc `5400` giây theo hợp đồng | Một khoảng kéo dài; không phải ngày hoặc thời điểm. |

### 5.1. Date-only không phải timestamp

Ngày sinh `2000-05-10` không phải thời điểm nửa đêm UTC. Nếu chuyển thành timestamp rồi hiển thị ở múi giờ khác, ngày có thể bị lùi hoặc tiến một ngày. Hãy lưu kiểu date-only ở database nếu hệ quản trị hỗ trợ, hoặc giữ một chuỗi canonical `YYYY-MM-DD` được kiểm tra bằng thư viện lịch.

Regex có thể kiểm tra hình dạng `YYYY-MM-DD` nhưng không xác minh ngày tồn tại. `2026-02-31` khớp cấu trúc ký tự nhưng không hợp lệ theo lịch. Dùng parser nghiêm ngặt và kiểm tra lịch, bao gồm năm nhuận, số ngày mỗi tháng và miền năm được hỗ trợ.

### 5.2. Timestamp và offset

Với sự kiện như thời điểm thanh toán, đăng nhập hoặc tạo bản ghi, cần một instant rõ ràng. Yêu cầu ISO 8601/RFC 3339 có `Z` hoặc offset, ví dụ `2026-12-12T09:30:00+07:00`. Parse thành instant và lưu theo quy ước UTC. Nếu không có offset, chuỗi giờ địa phương mơ hồ; không tự gán múi giờ của máy chủ.

Phải quy định độ chính xác cần thiết (giây, mili giây, micro giây), miền thời gian hợp lệ và cách xử lý leap second nếu nghiệp vụ quan tâm. Tránh so sánh timestamp dưới dạng chuỗi nếu định dạng và offset không được canonicalize; so sánh instant đã parse.

### 5.3. Lịch hẹn và giờ địa phương

Một lịch hẹn lúc 09:00 ở một thành phố là giờ trên lịch địa phương. Cần lưu cả local date-time và mã múi giờ IANA nếu muốn giữ ý nghĩa “09:00 giờ địa phương” khi quy tắc múi giờ thay đổi. Việc chuyển thành instant cần xử lý thời điểm không tồn tại hoặc xuất hiện hai lần khi đổi giờ mùa hè ở những vùng có DST.

Không dùng offset cố định thay cho múi giờ địa lý nếu sự kiện cần theo giờ địa phương trong tương lai. Offset `+07:00` mô tả chênh lệch tại một thời điểm; mã `Asia/Ho_Chi_Minh` mô tả quy tắc múi giờ của địa điểm.

### 5.4. Parse date/time an toàn

- Chấp nhận một định dạng wire format rõ ràng, không parse theo locale máy người dùng.
- Dùng thư viện date/time có kiểm tra lịch và múi giờ; tránh phụ thuộc vào các dạng chuỗi mà `Date.parse` có thể diễn giải khác nhau giữa môi trường.
- Từ chối ngày không tồn tại, offset sai, múi giờ không biết và giá trị ngoài miền nghiệp vụ.
- Xác định rõ cách xử lý ngày quá khứ/tương lai, giờ đóng cửa, thời hạn và khoảng thời gian âm.
- Khi trả API, serialize theo định dạng thống nhất; không trộn local time và UTC mà không chỉ rõ.

## 6. Enum: tập giá trị hữu hạn và trạng thái nghiệp vụ

Enum biểu diễn một lựa chọn trong tập mã do hệ thống định nghĩa, ví dụ `pending`, `approved`, `rejected`. Enum thường được truyền qua JSON dưới dạng string, nhưng phải được kiểm tra bằng tập giá trị ở server. Không chấp nhận bất kỳ chuỗi nào chỉ vì nó có kiểu string.

### 6.1. Kiểm tra enum chính xác

Định nghĩa enum tập trung trong code hoặc schema dùng chung. So sánh chính xác theo quy tắc hoa/thường đã công bố. Không tự chuyển `"Approved"`, `"approve"` hoặc `"approved-extra"` thành một giá trị gần đúng. Nếu API cho phép không phân biệt hoa thường, canonicalize rõ ràng trước khi kiểm tra và áp dụng cùng quy tắc ở mọi dịch vụ.

Ví dụ:

```ts
const orderStatuses = ["pending", "approved", "rejected"] as const;
type OrderStatus = (typeof orderStatuses)[number];

function parseOrderStatus(value: unknown): OrderStatus {
  if (typeof value !== "string") {
    throw validationError("status_must_be_string");
  }
  if (!(orderStatuses as readonly string[]).includes(value)) {
    throw validationError("unsupported_status");
  }
  return value as OrderStatus;
}
```

Không dùng enum do client gửi để tự quyết định quyền. Một người dùng có thể gửi `approved` dù giá trị đó nằm trong enum; server vẫn phải kiểm tra actor có quyền duyệt và đơn hàng đang ở trạng thái cho phép chuyển hay không.

### 6.2. Enum và state machine

Enum chỉ mô tả các trạng thái có thể tồn tại. State machine mô tả chuyển đổi nào hợp lệ. Ví dụ đơn hàng có thể có `pending`, `approved`, `rejected`, nhưng từ `rejected` không được quay lại `approved` nếu nghiệp vụ không cho phép. Server cần kiểm tra đồng thời:

1. Giá trị mới thuộc enum hiện hành.
2. Trạng thái hiện tại của tài nguyên cho phép chuyển sang giá trị mới.
3. Actor đã xác thực có quyền thực hiện chuyển đổi đó.
4. Các điều kiện nghiệp vụ liên quan đã thỏa mãn, ví dụ thanh toán hoặc phê duyệt kép.

Không cho client cập nhật trực tiếp trường status bằng mass assignment. Dùng command/endpoint nghiệp vụ như `approveOrder`, kiểm tra policy rồi mới ghi trạng thái.

### 6.3. Phiên bản API và enum mở rộng

Enum có thể phát triển khi sản phẩm thêm trạng thái. Nếu server bắt đầu trả giá trị mới mà client cũ không hiểu, client có thể lỗi hoặc xử lý sai. Thiết kế hợp đồng cần quy định:

- Enum nào là closed set và client phải từ chối giá trị không biết.
- Enum nào là extensible; client phải có nhánh fallback an toàn cho giá trị chưa biết.
- Cách triển khai thêm giá trị qua phiên bản API hoặc feature flag.
- Không tái sử dụng mã cũ cho ý nghĩa mới vì log, báo cáo và dữ liệu lịch sử sẽ bị diễn giải sai.

Đối với quyết định bảo mật hoặc workflow, giá trị enum không biết thường phải bị từ chối và ghi nhận; với trường hiển thị mở rộng, client có thể hiển thị nhãn chung mà không thực hiện hành động. Hành vi fallback phải dựa trên hợp đồng, không phải đoán.

## 7. Kết hợp kiểu và ràng buộc trong schema

Schema đầu vào nên khai báo kiểu, required/optional, nullable, min/max, độ dài, pattern, enum và ràng buộc liên trường. Dùng thư viện schema validator đã được duy trì để tránh mỗi endpoint tự viết một cách parse khác nhau.

Ví dụ hợp đồng tạo chiến dịch:

```json
{
  "name": "Khuyến mãi cuối năm",
  "budgetMinor": 2500000,
  "enabled": true,
  "startDate": "2026-12-15",
  "status": "draft"
}
```

| Trường | Kiểu nghiệp vụ | Quy tắc minh họa |
| --- | --- | --- |
| `name` | string | Unicode, sau trim dài 1–120 ký tự; từ chối ký tự điều khiển. |
| `budgetMinor` | integer | Đơn vị tiền nhỏ nhất đã quy định; số nguyên an toàn, không âm, không vượt hạn mức. |
| `enabled` | boolean | JSON boolean thật; không nhận `"true"` hoặc `1`. |
| `startDate` | date-only | `YYYY-MM-DD` hợp lệ theo lịch và trong khoảng được phép. |
| `status` | enum | Chỉ nhận `draft`; trạng thái xuất bản do workflow server điều khiển. |

Schema là lớp kiểm tra hình dạng và giá trị. Sau schema, server vẫn phải kiểm tra quy tắc liên trường: ngày bắt đầu có phù hợp thời gian chiến dịch không, ngân sách có nằm trong hạn mức tenant không, actor có quyền tạo chiến dịch không. Một schema hợp lệ không tự chứng minh request hợp lệ về nghiệp vụ.

### 7.1. Ví dụ parse tường minh

Đoạn TypeScript dưới đây minh họa cách giữ riêng bước kiểm tra kiểu, miền giá trị và enum. Hàm `parseDateOnly` đại diện cho adapter tới thư viện date-only có kiểm tra lịch; không thay nó bằng regex đơn thuần.

```ts
type CampaignStatus = "draft" | "scheduled";

function parseCampaign(input: unknown) {
  if (input === null || typeof input !== "object" || Array.isArray(input)) {
    throw validationError("body_must_be_object");
  }

  const value = input as Record<string, unknown>;
  const allowed = new Set(["name", "budgetMinor", "enabled", "startDate", "status"]);
  for (const key of Object.keys(value)) {
    if (!allowed.has(key)) throw validationError("unknown_field");
  }

  if (typeof value.name !== "string") throw validationError("name_must_be_string");
  const name = value.name.trim();
  if (name.length < 1 || name.length > 120) throw validationError("invalid_name_length");

  if (typeof value.budgetMinor !== "number" || !Number.isSafeInteger(value.budgetMinor)) {
    throw validationError("budget_must_be_safe_integer");
  }
  if (value.budgetMinor < 0 || value.budgetMinor > 500000000) {
    throw validationError("budget_out_of_range");
  }

  if (typeof value.enabled !== "boolean") throw validationError("enabled_must_be_boolean");

  if (typeof value.startDate !== "string") throw validationError("start_date_must_be_string");
  const startDate = parseDateOnly(value.startDate); // Thư viện xác minh ngày lịch thực tế.

  const statuses = ["draft", "scheduled"] as const;
  if (typeof value.status !== "string" || !(statuses as readonly string[]).includes(value.status)) {
    throw validationError("unsupported_status");
  }
  const status = value.status as CampaignStatus;

  return { name, budgetMinor: value.budgetMinor, enabled: value.enabled, startDate, status };
}
```

Ví dụ đã bỏ qua một số chi tiết như schema lồng nhau, độ dài theo grapheme và kiểm tra ký tự điều khiển để tập trung vào kiểu. Code production cần kiểm tra kích thước HTTP body trước JSON parse, dùng validator thống nhất, kiểm tra quyền và quy tắc liên trường trước khi ghi dữ liệu.

## 8. Lưu trữ kiểu dữ liệu nhất quán ở database

Kiểu ở API, ngôn ngữ ứng dụng và database cần tương thích. Chọn kiểu lưu trữ theo ngữ nghĩa thay vì chỉ theo cách dữ liệu được truyền:

| Dữ liệu | Kiểu lưu trữ thường phù hợp | Lưu ý |
| --- | --- | --- |
| Văn bản | `VARCHAR`, `TEXT` hoặc kiểu Unicode tương ứng | Chọn collation, độ dài và chính sách so sánh rõ ràng. |
| Số lượng | Integer có phạm vi phù hợp | Thêm `CHECK` cho min/max nếu là invariant. |
| Tiền/tỷ lệ | `DECIMAL/NUMERIC` hoặc integer theo minor unit | Xác định currency, scale và quy tắc làm tròn. |
| Boolean | Kiểu boolean của database | Không lưu chuỗi `"true"`/`"false"` nếu có kiểu boolean thực. |
| Ngày lịch | `DATE` | Không tự đổi thành timestamp UTC. |
| Thời điểm | Kiểu timestamp có quy tắc timezone rõ | Thống nhất UTC hoặc semantics của database; giữ offset/múi giờ khi nghiệp vụ cần. |
| Enum | Enum database hoặc string/code có constraint | Cân nhắc vòng đời thay đổi, dữ liệu cũ và khả năng mở rộng. |

Thêm ràng buộc ở database cho invariant quan trọng như `quantity > 0`, khóa duy nhất hoặc quan hệ tham chiếu. Validation ở ứng dụng cải thiện thông báo lỗi và trải nghiệm; constraint ở database bảo vệ dữ liệu khi có nhiều service, batch job hoặc đường ghi khác. Không dùng constraint thay cho authorization.

Không lưu mọi thứ thành text rồi dựa vào quy ước của ứng dụng để diễn giải. Nếu database lưu `"false"` trong cột text, một truy vấn so sánh có thể không giống truy vấn boolean. Nếu lưu ngày lịch trong timestamp, timezone có thể làm thay đổi ngày khi đọc ở nơi khác.

## 9. Lỗi thường gặp và tác động bảo mật

| Lỗi | Tác động | Kiểm soát phù hợp |
| --- | --- | --- |
| Dùng `Boolean("false")` | Cờ false bị hiểu thành true, có thể bật tính năng hoặc bỏ qua kiểm tra. | Parse boolean tường minh theo nguồn và hợp đồng. |
| Dùng `parseInt("12abc")` | Chấp nhận một phần chuỗi không hợp lệ. | Parse toàn chuỗi, kiểm tra kiểu và miền. |
| Dùng floating point cho tiền | Sai số làm tròn ảnh hưởng số dư hoặc hạn mức. | Decimal hoặc integer theo đơn vị nhỏ nhất; quy định scale/currency. |
| Dùng number cho mã có số 0 đầu | Mất thông tin định danh, tạo va chạm. | Lưu mã dưới dạng string và validate grammar. |
| Parse ngày theo locale hoặc timezone máy chủ | Cùng payload cho kết quả ngày/giờ khác nhau giữa môi trường. | Wire format cố định, parser date/time rõ ràng, múi giờ tường minh. |
| Chỉ regex kiểm tra ngày | Ngày không tồn tại vẫn có thể lọt qua. | Parser lịch nghiêm ngặt và kiểm tra ngữ nghĩa. |
| Tin enum client gửi | Client có thể tự đặt trạng thái đặc quyền. | Enum allowlist, state machine và authorization phía server. |
| Ép null hoặc vắng mặt thành default | Có thể vô tình tắt/bật cờ hoặc ghi đè dữ liệu. | Định nghĩa rõ required, optional, nullable và default. |
| Serialize trực tiếp entity | Có thể lộ trường nội bộ hoặc nhận mass assignment. | DTO/schema allowlist và ánh xạ trường rõ ràng. |
| Nghĩ dữ liệu đúng kiểu là an toàn để xuất | String hoặc enum vẫn có thể gây XSS/injection tại sink. | Output encoding theo ngữ cảnh, parameterized SQL và API process an toàn. |

## 10. Kiểm thử kiểu dữ liệu và ràng buộc

Kiểm thử cần bao gồm dữ liệu hợp lệ, không hợp lệ, giá trị biên và cách parser phản ứng với dữ liệu mơ hồ. Một bộ test cho mỗi trường nên xem xét:

- **String**: rỗng, chỉ khoảng trắng, giới hạn độ dài, Unicode NFC/NFD, emoji, ký tự điều khiển, newline, dấu nháy và dữ liệu đa ngôn ngữ.
- **Number**: min/max, ngoài biên, số âm, số thập phân khi cần integer, `NaN`/Infinity ở tầng code, số nguyên vượt safe range, exponent notation và chuỗi có phần dư.
- **Boolean**: literal true/false, string `"true"`/`"false"`, `1`, `0`, `yes`, chuỗi rỗng, null và trường vắng mặt.
- **Date/time**: ngày nhuận, ngày không tồn tại, tháng/ngày đảo, timestamp thiếu offset, offset sai, múi giờ không biết, giờ DST không tồn tại/trùng lặp và thời điểm ngoài miền.
- **Enum**: mọi giá trị được phép, giá trị gần đúng, khác hoa/thường, giá trị cũ đã ngừng hỗ trợ và giá trị mới mà client cũ chưa biết.
- **Schema**: thiếu trường bắt buộc, trường dư, sai kiểu lồng nhau, null, mảng quá lớn, object quá sâu và payload quá lớn.
- **Nghiệp vụ và quyền**: số hợp lệ nhưng vượt hạn mức, ngày hợp lệ nhưng nằm ngoài thời gian cho phép, enum hợp lệ nhưng actor không có quyền chuyển trạng thái.

Kiểm thử cùng một hợp đồng ở các nguồn khác nhau: JSON body, query, form, header và message queue. Cùng một giá trị logic có thể có biểu diễn wire khác nhau; parser phải rõ ràng ở mỗi boundary và không được vô tình tái sử dụng phép ép kiểu không phù hợp.

## 11. Checklist review

- [ ] Mỗi trường đã có kiểu nghiệp vụ rõ ràng; mã định danh không bị nhầm với đại lượng số.
- [ ] Hợp đồng wire format quy định rõ kiểu JSON, định dạng string, đơn vị và charset.
- [ ] Server parse nghiêm ngặt, không phụ thuộc implicit coercion hoặc parser chấp nhận phần dư.
- [ ] String có giới hạn độ dài, chính sách Unicode/khoảng trắng và ký tự điều khiển phù hợp.
- [ ] Number có giới hạn, độ chính xác, đơn vị và kiểm tra overflow/safe integer.
- [ ] Boolean chỉ nhận biểu diễn được công bố; không dùng truthiness để parse.
- [ ] Date-only, instant, local date-time và duration được phân biệt; timezone và offset được xử lý tường minh.
- [ ] Enum được kiểm tra với tập giá trị server định nghĩa; state transition và quyền được kiểm tra riêng.
- [ ] Vắng mặt, null, chuỗi rỗng và default có ý nghĩa được định nghĩa.
- [ ] Schema không cho phép mass assignment; DTO chỉ chứa trường client được phép gửi.
- [ ] Database dùng kiểu phù hợp và constraint bảo vệ invariant quan trọng.
- [ ] Dữ liệu sau validation vẫn được encode theo ngữ cảnh hoặc dùng API an toàn tại sink.
- [ ] Có test giá trị biên, dữ liệu sai kiểu, Unicode, timezone, enum lạ, quyền và giới hạn tài nguyên.

## Kết luận

String, number, boolean, date và enum có ngữ nghĩa khác nhau, dù một số loại cùng được biểu diễn bằng string trong JSON hoặc HTTP. Hãy xác định kiểu nghiệp vụ trước, công bố wire format và ràng buộc, parse tường minh ở server rồi kiểm tra miền giá trị, quy tắc nghiệp vụ và quyền truy cập. Phân biệt ngày lịch với thời điểm, integer với decimal, boolean với chuỗi truthy và enum với trạng thái được phép chuyển giúp tránh lỗi diễn giải. Dữ liệu đúng kiểu vẫn là dữ liệu cần được bảo vệ tại nơi sử dụng bằng output encoding hoặc API an toàn.
