# Biểu diễn số, văn bản, thời gian và giá trị thiếu

Trong **DATA_ORIENTED_PROGRAMMING**, dữ liệu được xem như một hợp đồng rõ ràng giữa các bước xử lý. Nhưng ngay cả khi một đối tượng được thiết kế tốt trong bộ nhớ, nó vẫn có thể mất ý nghĩa khi đi qua JSON, một tệp CSV, hàng đợi thông điệp, database hoặc API. Một số nguyên lớn có thể bị làm tròn; một thời điểm có thể bị nhầm với giờ địa phương; hai chuỗi nhìn giống nhau có thể chứa các dãy Unicode khác nhau; một trường **không được gửi** có thể bị hiểu nhầm thành trường được gửi với giá trị `null`.

**Tuần tự hóa (serialization)** là chuyển dữ liệu từ biểu diễn trong chương trình sang một định dạng truyền/lưu trữ có quy ước. **Giải tuần tự hóa (deserialization)** là đọc biểu diễn ấy, xác thực hợp đồng rồi khôi phục giá trị có ý nghĩa. Mục tiêu không chỉ để `JSON.stringify` và `JSON.parse` chạy được, mà là **bảo toàn những khác biệt có ý nghĩa nghiệp vụ** qua mọi ranh giới.

Bài thuộc chương **Tuần tự hóa** trong module **DATA_ORIENTED_PROGRAMMING**. Chúng ta sẽ xây một hợp đồng dữ liệu cho bản ghi đo cảm biến, trình bày những cạm bẫy về số, văn bản, thời gian, trạng thái thiếu dữ liệu, rồi viết bộ mã hóa/giải mã TypeScript có kiểm tra schema. Phần cuối kết nối những hợp đồng ấy với lưu trữ theo cột, batch processing, ECS và SIMD: tối ưu layout chỉ có ý nghĩa khi giá trị gốc đã được diễn giải đúng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **giá trị logic**, **kiểu dữ liệu trong chương trình** và **biểu diễn trên đường truyền** (*wire format*).
- Chọn cách mã hóa số nguyên lớn, số thập phân, tiền tệ và số dấu phẩy động mà không vô tình làm mất độ chính xác.
- Giải thích UTF-8, Unicode, normalization và sự khác nhau giữa **byte**, **UTF-16 code unit**, **Unicode code point** và **ký tự người dùng nhìn thấy**.
- Phân biệt **instant**, **ngày lịch**, **giờ địa phương**, **UTC offset** và **múi giờ IANA**, đồng thời nhận diện sai lệch do DST.
- Phân biệt **trường vắng mặt**, `null`, giá trị rỗng, giá trị hợp lệ bằng `0`/`false` và dữ liệu không hợp lệ.
- Thiết kế schema có phiên bản, kiểm tra dữ liệu không tin cậy, mã hóa/giải mã đối xứng và chính sách tương thích khi thay đổi schema.
- Viết ví dụ TypeScript/Node.js xử lý một bản ghi cảm biến với số nguyên 64 bit mã hóa bằng chuỗi, thời điểm UTC chuẩn và trường ghi chú tùy chọn.
- Kết nối việc tuần tự hóa với việc tạo các batch, cột primitive, kiểm soát bộ nhớ, quyền sở hữu và hiệu năng xử lý dữ liệu.

## 2. Ba lớp biểu diễn không nên đánh đồng

Ví dụ một phép đo từ thiết bị:

```text
Giá trị logic
  ID phép đo; giá trị được lượng hóa tới 1/1000 đơn vị;
  thời điểm quan sát; tên hiển thị; ghi chú có thể vắng mặt.
             │
             ▼
Biểu diễn trong TypeScript
  readingId: string
  measurementMilli: bigint
  observedAtEpochMs: number
  deviceLabel: string
  note?: string | null
             │ encode/validate
             ▼
Wire JSON phiên bản 1
  "readingId": "RD-001"
  "measurementMilli": "123456"
  "observedAt": "2025-06-15T10:20:30.123Z"
  "deviceLabel": "Cảm biến A"
  "note": null
```

Trong ví dụ này, `123456` là **số nguyên đếm phần nghìn đơn vị**, tương ứng `123.456` đơn vị theo quy tắc đã định. Nó **không** phải một số float cần được gửi dưới dạng `123.456`. `observedAtEpochMs` là số mili giây tính từ Unix epoch, còn `observedAt` trên wire là chuỗi UTC có định dạng chính xác.

| Tầng | Câu hỏi | Trách nhiệm |
| --- | --- | --- |
| **Giá trị logic** | Đây là giá, thời lượng, ID, thời điểm hay văn bản gì? | Đơn vị đo, miền hợp lệ, phép toán đúng, ý nghĩa `null` |
| **Biểu diễn trong chương trình** | Dùng `bigint`, `number`, `Date`, object hay mảng số? | Tính toán, quyền sở hữu, mutability, hiệu năng |
| **Wire/storage schema** | Gửi byte/chuỗi/trường nào để bên khác hiểu đúng? | Định dạng, thứ tự/khóa, phiên bản, xác thực, tương thích |

**Không phải ba tầng phải có hình dạng giống nhau.** Một hệ thống có thể nhận JSON dễ đọc, chuyển `measurementMilli` thành số nguyên 64 bit để xử lý theo lô và xuất summary dạng một JSON nhỏ. Phép chuyển đổi phải **tường minh và có thể kiểm thử**, không dựa vào việc runtime ngầm ép kiểu.

## 3. JSON hỗ trợ những gì và không hỗ trợ những gì?

JSON có các kiểu giá trị cơ bản: **object, array, string, number, boolean, null**. Nó không có kiểu riêng cho `BigInt`, `Date`, `undefined`, `NaN`, `Infinity`, `Map` hay byte buffer. Những đối tượng đặc biệt trong chương trình chỉ được biểu diễn trên wire sau khi chọn quy ước phù hợp.

| Giá trị trong JavaScript | `JSON.stringify` thường cho ra | Hệ quả cần chú ý |
| --- | --- | --- |
| `123` | `123` | Number JSON không tự ghi “đây là int64” |
| `9007199254740993n` | Ném `TypeError` nếu không có quy tắc chuyển riêng | Cần đổi sang chuỗi hoặc codec số nguyên |
| `NaN`, `Infinity` trong object | `null` | **Mất phân biệt** giữa dữ liệu không hữu hạn và null |
| `undefined` trong thuộc tính object | Bỏ thuộc tính | Không giống gửi `null` |
| `undefined` trong array | `null` ở vị trí đó | Có thể làm thay đổi ý nghĩa phần tử |
| `new Date(...)` | Chuỗi ISO qua `toJSON` khi Date hợp lệ | Mất ý nghĩa “loại thời gian” nếu không có schema |
| `Uint8Array` | Object chứa các chỉ số theo hành vi JSON mặc định | Không phải chuẩn truyền byte phổ quát |
| `-0` | `0` | Thông tin dấu âm của số 0 không được giữ |

Ví dụ:

```ts
console.log(JSON.stringify({ value: Number.NaN }));
// {"value":null}

console.log(JSON.stringify({ note: undefined }));
// {}

console.log(JSON.stringify({ note: null }));
// {"note":null}

console.log(JSON.stringify([undefined]));
// [null]

console.log(JSON.stringify({ value: -0 }));
// {"value":0}
```

Đừng suy ra rằng hai dữ liệu sau khi tuần tự hóa giống nhau thì chúng có cùng ý nghĩa trước đó. Ví dụ `NaN` bị đổi thành `null` có thể biến một phép đo **không hợp lệ** thành phép đo **không có dữ liệu**. Với dữ liệu khoa học, cần chọn một schema phân biệt trạng thái đo lỗi với giá trị đo thực sự.

## 4. Số nguyên và giới hạn độ chính xác

Trong JavaScript, `number` dùng dấu phẩy động nhị phân 64 bit (IEEE 754 binary64). Nó có thể biểu diễn chính xác tất cả số nguyên trong miền **`[-(2^53 - 1), 2^53 - 1]`**, nhưng không thể giữ chính xác mọi số nguyên lớn hơn miền đó.

```ts
console.log(Number.MAX_SAFE_INTEGER);
// 9007199254740991

console.log(
  JSON.parse('{"id":9007199254740993}').id
);
// 9007199254740992 trên JavaScript thông dụng: đã mất chính xác.
```

Nếu `id` là số định danh, làm tròn có thể gây **trùng ID ngoài ý muốn**. Nếu là số tiền nguyên theo đơn vị nhỏ nhất hoặc bộ đếm lớn, làm tròn có thể tạo sai số nghiệp vụ.

### Những chiến lược biểu diễn

| Trường hợp | Wire format nên cân nhắc | Lý do |
| --- | --- | --- |
| Số đếm nhỏ trong miền integer an toàn | JSON number | Gọn, dễ dùng, kiểm tra `Number.isSafeInteger` |
| Số nguyên 64 bit có thể vượt 2^53 | Chuỗi thập phân theo grammar chặt | Không mất chữ số khi qua JavaScript |
| Số nguyên không dấu 64 bit | Chuỗi thập phân với giới hạn `0..2^64-1` | Phân biệt miền unsigned và signed |
| Số thập phân chính xác (giá, tỷ lệ kế toán) | Số nguyên có đơn vị scale hoặc chuỗi decimal | Tránh lỗi biểu diễn nhị phân nếu cần chính xác |
| Phép đo khoa học chấp nhận sai số | JSON number + hợp đồng miền/sai số | Gọn; phải từ chối `NaN`/`Infinity` nếu không hỗ trợ |
| ID có số 0 đầu, ví dụ `"000123"` | JSON string | Bảo toàn mọi ký tự định danh |

Ví dụ với số nguyên 64 bit signed, có thể quy định dạng chuỗi:

```json
{"measurementMilli":"-9223372036854775808"}
```

Miền hợp lệ: **`[-9223372036854775808, 9223372036854775807]`**. Một parser phải kiểm tra **ký tự, dấu, số 0 đầu, miền giá trị** rồi mới biến đổi sang kiểu số tương ứng. Nếu hệ thống hỗ trợ `BigInt`, có thể dùng `BigInt(text)` **sau khi validate**. Tránh gửi một JSON number lớn rồi hy vọng parser phía nhận sẽ đoán được giá trị nguyên ban đầu.

## 5. Số thập phân, scale và quy tắc làm tròn

Vấn đề số học không chỉ xảy ra với số nguyên lớn. Nhiều phân số thập phân không có biểu diễn hữu hạn trong dạng nhị phân:

```ts
console.log(0.1 + 0.2);
// 0.30000000000000004
```

Đây là đặc điểm của số dấu phẩy động, không phải lỗi của `JSON.stringify`. Nếu nghiệp vụ yêu cầu chính xác theo **cent** hoặc **milli-unit**, hãy chọn:

- **Scaled integer:** `amountMinor = 12345` với `scale = 2` nghĩa là `123.45` đơn vị. Scale có thể nằm trong schema, không nhất thiết lặp lại ở mọi bản ghi.
- **Decimal string:** `"123.45"` với grammar, số chữ số sau dấu chấm và quy tắc làm tròn xác định.
- **Decimal/big decimal** của ngôn ngữ phía nhận để tính toán chính xác theo hệ thập phân khi cần.

Trong ví dụ cảm biến của bài, `measurementMilli: "123456"` nghĩa là `123.456` đơn vị, với **scale cố định là 3**. Việc đổi sang số thực để hiển thị là bước của UI, không được dùng làm nguồn cho một phép cộng cần chính xác tuyệt đối.

### Chuyển scaled integer sang văn bản để hiển thị

```ts
function formatMilli(value: bigint): string {
  const negative = value < 0n;
  const absolute = negative ? -value : value;
  const whole = absolute / 1000n;
  const fraction = (absolute % 1000n)
    .toString().padStart(3, "0");
  return (negative ? "-" : "") +
    whole.toString() + "." + fraction;
}

console.log(formatMilli(123456n));  // "123.456"
console.log(formatMilli(-5n));      // "-0.005"
```

Khi cần làm tròn, hợp đồng phải nói rõ **làm tròn tại bước nào**, số chữ số, hướng làm tròn khi đúng một nửa và có tính sau từng dòng hay sau tổng. Không nên tự chọn `Math.round` trên float cho một quy tắc kế toán chính xác mà chưa chứng minh miền và sai số.

## 6. ID và mã định danh không tự nhiên là số

Một số thứ trông giống số nhưng thực chất là **chuỗi định danh**:

```json
{
  "accountCode": "000045",
  "postalCode": "00701",
  "externalId": "9223372036854775807"
}
```

Chuyển `"000045"` thành number `45` làm mất số 0 đầu. Chuyển ID 64 bit thành JavaScript `number` có thể gây làm tròn. Một chuỗi ID cũng không mặc nhiên được cộng, so sánh lớn/nhỏ về số hoặc chuẩn hóa dấu cách tùy ý.

Hợp đồng ID cần nêu **bảng ký tự cho phép**, phân biệt hoa/thường, độ dài, khả năng chứa dấu 0 đầu, tính duy nhất và quy tắc so sánh. Với mã có ký tự không phải ASCII, cần quy định có normalize Unicode trước khi so sánh hay không. Đừng tự `trim`, `lowercase` hoặc bỏ dấu ở ranh giới API nếu điều đó thay đổi danh tính.

## 7. Văn bản: UTF-8, Unicode và các cách đếm độ dài

Một chuỗi Unicode có nhiều tầng biểu diễn:

| Khái niệm | Ý nghĩa | Ví dụ kiểm tra |
| --- | --- | --- |
| **Byte** | Đơn vị lưu trữ/đường truyền | Một ký tự UTF-8 có thể chiếm 1–4 byte |
| **UTF-16 code unit** | Đơn vị mà `string.length` của JavaScript đếm | Một emoji ngoài BMP thường chiếm 2 code unit |
| **Unicode code point** | Giá trị vô hướng Unicode hợp lệ (không tính surrogate lẻ) | `Array.from(str)` duyệt theo các code point được biểu diễn |
| **Grapheme cluster** | “Ký tự” người dùng nhìn thấy | Có thể gồm nhiều code point, như chữ + dấu tổ hợp hoặc emoji ghép |

Ví dụ:

```ts
const emoji = "😀";
console.log(emoji.length);             // 2 UTF-16 code unit
console.log(Array.from(emoji).length); // 1 code point
console.log(new TextEncoder().encode(emoji).length); // 4 byte UTF-8
```

Không nên dùng `string.length` để bảo đảm “tối đa 100 ký tự người dùng nhìn thấy” khi hệ thống hỗ trợ Unicode phức tạp. Nếu nghiệp vụ cần giới hạn grapheme để hiển thị, có thể dùng bộ phân đoạn có hợp đồng Unicode, như `Intl.Segmenter` trong môi trường hỗ trợ, và cần quan tâm phiên bản bảng Unicode.

Nếu giới hạn nhằm chống payload quá lớn, phải kiểm tra **số byte sau mã hóa UTF-8** hoặc giới hạn bản ghi nhận vào, không chỉ số code point. Một chuỗi 100 code point có thể chiếm nhiều byte hơn 100 ký tự ASCII.

## 8. Unicode normalization và chuỗi nhìn giống nhau

Cùng một chữ có dấu đôi khi có thể biểu diễn bằng:

- Một code point dựng sẵn (*precomposed*).
- Một code point cơ sở kèm **combining mark**.

Hai chuỗi có thể trông giống nhau nhưng so sánh byte hoặc so sánh code unit không giống nhau:

```ts
const composed = "é";
const decomposed = "e\u0301";

console.log(composed === decomposed);             // false
console.log(composed.normalize("NFC") ===
            decomposed.normalize("NFC"));         // true
```

**NFC** là một quy tắc chuẩn hóa Unicode thường được chọn khi hệ thống cần đồng nhất các dạng tổ hợp tương đương. Nhưng không phải mọi chuỗi đều nên bị normalize:

- Với **tên hiển thị**, một chính sách NFC rõ ràng giúp tìm kiếm và so sánh thuận lợi hơn.
- Với **mã ID, khóa ký số, chuỗi băm, token hoặc tài liệu có yêu cầu bảo toàn byte**, việc tự normalize có thể thay đổi danh tính hoặc làm mất hiệu lực chữ ký. Cần theo hợp đồng gốc.
- Với dữ liệu nhập từ nhiều phía, cần quyết định normalize ở **đầu vào**, lưu cả nguyên bản, hay từ chối giá trị không ở dạng canonical.

### Chuỗi UTF-16 không well-formed

JavaScript có thể chứa một **surrogate đơn lẻ** trong một `string` dù nó không phải một Unicode scalar value hợp lệ. Một vài đường mã hóa có thể escape hoặc thay nó bằng ký tự thay thế, làm round-trip khác kỳ vọng. Với hợp đồng wire nghiêm ngặt, nên **từ chối chuỗi không well-formed** thay vì âm thầm chữa dữ liệu.

Ngoài ra, nhiều chuỗi hiển thị có ký tự điều khiển, newline, dấu cách vô hình hoặc ký tự trông giống nhau thuộc các script khác nhau. JSON escaping giúp biểu diễn một chuỗi có dấu `"`, `\` và control characters một cách hợp lệ, nhưng **không tự bảo đảm** chuỗi an toàn khi đưa vào HTML, SQL, shell hoặc log. Các bối cảnh đó có quy tắc escape/parameterization riêng.

## 9. Thời gian: instant, offset, local date và time zone

Một trường tên `time` hoặc `date` quá mơ hồ để làm hợp đồng. Ít nhất cần phân biệt:

| Loại giá trị | Ví dụ wire | Ý nghĩa |
| --- | --- | --- |
| **Instant** | `2025-06-15T10:20:30.123Z` | Một thời điểm trên trục thời gian UTC |
| **Thời điểm có offset** | `2025-06-15T17:20:30.123+07:00` | Cùng instant ở offset +07:00 |
| **Local date** | `2025-06-15` | Ngày lịch, không tự có giờ hoặc UTC offset |
| **Local time** | `08:30:00` | Giờ trong ngày, chưa xác định instant |
| **Local date-time** | `2025-06-15T08:30:00` | Ngày-giờ tường, chưa có time zone |
| **Múi giờ IANA** | `Asia/Ho_Chi_Minh`, `Europe/Paris` | Bộ quy tắc offset theo vùng và thời gian |
| **Unix epoch** | `1749982830123` mili giây | Số đếm từ epoch, bắt buộc ghi đơn vị |

Ví dụ:

```text
2025-06-15T10:20:30.123Z
2025-06-15T17:20:30.123+07:00
```

Hai chuỗi trên diễn đạt **cùng một instant**. Nhưng **offset +07:00 không đồng nghĩa tên một time zone**. Một múi giờ IANA có thể thay đổi quy tắc offset theo lịch sử và các quyết định pháp lý; không được suy ra time zone thật từ một offset.

### Thời gian Unix: mili giây khác giây

```ts
const epochMs = Date.parse("2025-06-15T10:20:30.123Z");
console.log(new Date(epochMs).toISOString());
// "2025-06-15T10:20:30.123Z"
```

Trong JavaScript, `Date` dùng số **mili giây** từ Unix epoch; nhiều API khác lại dùng **giây** hoặc **nano giây**. Nếu gửi `timestamp: 1749982830` mà không chỉ rõ đơn vị, bên nhận có thể hiểu là milliseconds rồi rơi vào một năm khác.

Nên đặt tên/định dạng như `observedAtEpochMs`, `epochSeconds` hoặc `observedAt` ISO cùng schema, thay vì chỉ `time: 123456`.

## 10. DST, giờ địa phương mơ hồ và dữ liệu thời gian không hợp lệ

Với một múi giờ áp dụng **daylight saving time (DST)**, khi chuyển đồng hồ có thể có:

- **Giờ không tồn tại:** đồng hồ nhảy qua một khoảng, ví dụ nhảy từ 01:59 tới 03:00.
- **Giờ lặp lại:** đồng hồ quay lui, một giờ địa phương xuất hiện hai lần với offset khác nhau.

Vì vậy, cặp `localDateTime + timeZone` không luôn suy ra **duy nhất một instant** nếu thiếu chính sách xử lý thời điểm trùng hoặc không tồn tại. Nền tảng đặt lịch cần nói rõ chọn offset nào, từ chối hay dịch thời gian trong trường hợp gap.

| Nhu cầu | Biểu diễn phù hợp | Lưu ý |
| --- | --- | --- |
| Log một sự kiện đã xảy ra | Instant UTC, ISO với `Z` hoặc epoch có đơn vị | Dễ so thứ tự theo trục thời gian |
| Người dùng chọn ngày sinh | Local date `YYYY-MM-DD` | Không tự đổi thành nửa đêm UTC nếu không có quy tắc |
| Cuộc hẹn 9 giờ sáng tại một thành phố | Local date-time + IANA time zone | Phải xử lý DST và quy tắc vùng |
| Lịch chạy lặp mỗi ngày 8 giờ | Giờ địa phương + time zone + chính sách lịch | Không tương đương cộng 24 giờ vào mọi instant |
| Khoảng thời gian đã trôi | Duration có đơn vị | “1 ngày lịch” không luôn bằng “24 giờ” khi qua DST |

**Chuỗi nhìn hợp lệ chưa chắc là ngày hợp lệ**: ngày 30 tháng 2, tháng 13, thời điểm `24:99`, giây không hợp lệ hoặc thiếu timezone cần bị phát hiện theo schema. Parser có thể normalize một số giá trị thay vì từ chối; nếu yêu cầu canonical, hãy **parse rồi round-trip** về chính dạng chuẩn và so sánh bằng chuỗi.

Ví dụ trong bài chọn một hợp đồng đơn giản: **instant UTC chính xác đến mili giây**, dạng `YYYY-MM-DDTHH:mm:ss.sssZ`. Dạng `+07:00` có thể là instant hợp lệ ở một schema khác, nhưng **không canonical** theo hợp đồng cụ thể này.

## 11. Thiếu dữ liệu, `null` và giá trị rỗng

Một API đọc dữ liệu cần phân biệt ít nhất bốn trạng thái:

| Trạng thái | JSON minh họa cho `note` | Ý nghĩa có thể chọn |
| --- | --- | --- |
| **Vắng mặt (missing)** | `{}` | Người gửi không cung cấp thông tin trường này |
| **`null`** | `{"note":null}` | Người gửi nêu rõ không có ghi chú hoặc yêu cầu xóa theo PATCH |
| **Giá trị có mặt** | `{"note":""}` | Có ghi chú dưới dạng chuỗi rỗng, khác null nếu schema quy định |
| **Giá trị sai kiểu** | `{"note":42}` | **Dữ liệu không hợp lệ**, phải báo lỗi |

Tương tự, những giá trị **`0`**, **`false`** và **`""`** không tự có nghĩa thiếu:

```ts
const event = { count: 0, enabled: false, label: "" };

// SAI nếu muốn nhận biết missing:
if (!event.count) {
  // count = 0 cũng vào nhánh này.
}

// ĐÚNG khi cần kiểm tra có thuộc tính riêng:
console.log(Object.hasOwn(event, "count"));   // true
console.log(Object.hasOwn(event, "enabled")); // true
```

### Vì sao `undefined` không phải giá trị JSON?

Trong TypeScript, `note?: string | null` cho phép trường không tồn tại. Nhưng một object runtime vẫn có thể có **own property** `note` với giá trị `undefined`. `JSON.stringify` sẽ **bỏ** thuộc tính này trong object, khiến hai trạng thái runtime biến thành một trạng thái wire.

Một codec nghiêm ngặt nên hoặc **chấp nhận việc gộp theo hợp đồng đã công bố**, hoặc **từ chối `note: undefined` khi thuộc tính tồn tại** để tránh chuyển đổi âm thầm. Ví dụ đầy đủ phía dưới chọn cách **từ chối**.

## 12. PATCH khác PUT và khác một sự kiện tạo mới

Ý nghĩa missing và `null` còn phụ thuộc **loại thao tác**:

```json
{}
```

Trong **PATCH**, có thể nghĩa là “không thay đổi trường nào”.

```json
{"note":null}
```

Trong PATCH, có thể nghĩa là “xóa ghi chú hiện tại”.

```json
{"note":""}
```

Trong PATCH, có thể nghĩa là “đặt ghi chú thành chuỗi rỗng”.

Nhưng với một **event bất biến mới được tạo**, `null` có thể chỉ nghĩa “không có ghi chú” mà không phải lệnh xóa. Với **PUT**, một số API xem payload là thay thế toàn bộ resource, nên missing có thể được hiểu khác với PATCH. **Không có một ý nghĩa vạn năng cho null**; schema phải định nghĩa theo ngữ cảnh.

Một mô hình type rõ ràng cho thao tác sửa:

```ts
type NoteChange =
  | Readonly<{ kind: "unchanged" }>
  | Readonly<{ kind: "clear" }>
  | Readonly<{ kind: "set"; value: string }>;

function parseNotePatch(body: Record<string, unknown>): NoteChange {
  if (!Object.hasOwn(body, "note")) {
    return { kind: "unchanged" };
  }
  if (body.note === null) {
    return { kind: "clear" };
  }
  if (typeof body.note === "string") {
    return { kind: "set", value: body.note };
  }
  throw new TypeError("note trong PATCH phải là string hoặc null");
}
```

**Tagged union** làm cho ba trạng thái trở thành dữ liệu có thể kiểm thử, thay vì để các phép `if (note)` diễn giải ngầm. Nếu API cho phép ghi chú rỗng, `{kind:"set",value:""}` phải giữ nguyên ý nghĩa là đặt chuỗi rỗng.

## 13. Hợp đồng wire cho một bản ghi đo

Chúng ta dùng một sự kiện đo cảm biến **phiên bản 1**:

```json
{
  "schemaVersion": 1,
  "readingId": "RD-001",
  "measurementMilli": "123456",
  "observedAt": "2025-06-15T10:20:30.123Z",
  "deviceLabel": "Cảm biến A",
  "note": null
}
```

| Trường | Bắt buộc? | Wire type và giới hạn | Ý nghĩa |
| --- | --- | --- | --- |
| `schemaVersion` | Có | JSON number, **chính xác `1`** | Chọn quy tắc giải mã |
| `readingId` | Có | String 1–32 ký tự `A-Z0-9-` | Danh tính, **không normalize** |
| `measurementMilli` | Có | String số nguyên signed 64 bit, dạng thập phân canonical | Giá trị theo **1/1000 đơn vị** |
| `observedAt` | Có | UTC ISO dạng `YYYY-MM-DDTHH:mm:ss.sssZ` | Instant chính xác mili giây |
| `deviceLabel` | Có | String Unicode hợp lệ, NFC, không rỗng, tối đa 80 code point và 256 byte UTF-8 | Nhãn hiển thị |
| `note` | Không | Vắng mặt, `null` hoặc string NFC tối đa 200 code point và 800 byte | Ghi chú có thể chưa được cung cấp |

**Quy định thêm:** các chuỗi văn bản từ chối C0 control characters và DEL; ghi chú rỗng `""` vẫn là một giá trị được cung cấp. Không cho thêm trường lạ trong phiên bản minh họa. Dữ liệu đầu vào giới hạn **2.048 byte UTF-8** cho mỗi JSON event, sau khi tách được một bản ghi logic.

Đây là **hợp đồng ví dụ**, không phải chuẩn công nghiệp chung. Hệ thống thực cần quy định thêm namespace ID, đơn vị đo chính xác của cảm biến, quyền truy cập, retention, xử lý sự kiện trùng ID và versioning xuyên dịch vụ.

## 14. TypeScript/Node.js: bộ codec có kiểm tra schema

Ví dụ sau dành cho **Node.js 20+ với TypeScript**, có thể chạy trong một dự án đã cấu hình TypeScript. Mã hóa/giải mã là các hàm riêng: codec không tự đọc file, gọi database hoặc phát message. Lớp điều phối chịu trách nhiệm lấy dữ liệu, giới hạn kích thước và quyết định xử lý lỗi.

### 14.1. Kiểu trong bộ nhớ và các quy tắc nền

```ts
type Reading = Readonly<{
  readingId: string;
  measurementMilli: bigint;
  observedAtEpochMs: number;
  deviceLabel: string;
  note?: string | null;
}>;

const MIN_I64 = -(1n << 63n);
const MAX_I64 = (1n << 63n) - 1n;
const MAX_JSON_BYTES = 2048;
const READING_ID = /^[A-Z0-9-]{1,32}$/;
const CANONICAL_INT = /^(0|-?[1-9][0-9]*)$/;
const UTC_MS =
  /^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\.[0-9]{3}Z$/;

const FIELDS = new Set([
  "schemaVersion", "readingId", "measurementMilli",
  "observedAt", "deviceLabel", "note",
]);

function hasOwn(o: object, key: string): boolean {
  return Object.prototype.hasOwnProperty.call(o, key);
}

function checkId(input: unknown): string {
  if (typeof input !== "string" || !READING_ID.test(input)) {
    throw new TypeError("readingId phải là mã A-Z0-9- dài 1..32");
  }
  return input;
}

function checkMilli(value: unknown): bigint {
  if (typeof value !== "bigint" ||
      value < MIN_I64 || value > MAX_I64) {
    throw new RangeError("measurementMilli ngoài miền signed int64");
  }
  return value;
}

function parseMilli(text: unknown): bigint {
  if (typeof text !== "string" ||
      text.length > 20 || !CANONICAL_INT.test(text)) {
    throw new TypeError("measurementMilli không canonical");
  }
  return checkMilli(BigInt(text));
}
```

Ở đây `0` là dạng số 0 duy nhất. `-0`, `+1`, `01`, `1.0`, chuỗi có dấu cách hoặc dấu phân cách hàng nghìn đều bị từ chối; nếu không, cùng một giá trị logic sẽ có nhiều chuỗi wire khác nhau. Tính canonical có ích cho so sánh, kiểm thử và hệ thống yêu cầu định dạng nhất quán.

### 14.2. Kiểm tra văn bản và thời gian

```ts
function normalizeText(
  input: unknown,
  field: "deviceLabel" | "note"
): string {
  if (typeof input !== "string") {
    throw new TypeError(field + " phải là chuỗi");
  }

  // for...of duyệt code point; surrogate lẻ vẫn lộ ra ở
  // dải 0xD800..0xDFFF và phải bị từ chối.
  for (const part of input) {
    const code = part.codePointAt(0);
    if (code === undefined ||
        (code >= 0xD800 && code <= 0xDFFF)) {
      throw new TypeError(field + " chứa surrogate lẻ");
    }
  }

  const text = input.normalize("NFC");
  const maxPoints = field === "deviceLabel" ? 80 : 200;
  const maxBytes = field === "deviceLabel" ? 256 : 800;

  if (Array.from(text).length > maxPoints ||
      Buffer.byteLength(text, "utf8") > maxBytes) {
    throw new RangeError(field + " vượt giới hạn");
  }
  if (field === "deviceLabel" && text.trim().length === 0) {
    throw new TypeError("deviceLabel không được rỗng");
  }

  for (const part of text) {
    const code = part.codePointAt(0)!;
    if (code < 0x20 || code === 0x7F) {
      throw new TypeError(field + " chứa ký tự điều khiển");
    }
  }
  return text;
}

function encodeInstant(epochMs: unknown): string {
  if (typeof epochMs !== "number" ||
      !Number.isSafeInteger(epochMs)) {
    throw new RangeError("observedAtEpochMs không hợp lệ");
  }
  const date = new Date(epochMs);
  if (!Number.isFinite(date.getTime())) {
    throw new RangeError("observedAtEpochMs ngoài miền Date");
  }
  const value = date.toISOString();
  if (!UTC_MS.test(value)) {
    throw new RangeError("Năm ngoài miền YYYY của schema v1");
  }
  return value;
}

function parseInstant(text: unknown): number {
  if (typeof text !== "string" || !UTC_MS.test(text)) {
    throw new TypeError("observedAt phải ở dạng UTC có 3 chữ số ms");
  }
  const epochMs = Date.parse(text);
  if (!Number.isSafeInteger(epochMs) ||
      new Date(epochMs).toISOString() !== text) {
    throw new RangeError("observedAt không phải ngày giờ UTC hợp lệ");
  }
  return epochMs;
}
```

Hàm `encodeInstant` chỉ chấp nhận thời điểm biểu diễn được bởi `Date` và chuỗi ISO có năm bốn chữ số theo hợp đồng. `parseInstant` so chuỗi chuẩn của kết quả parse với đầu vào, nhờ đó từ chối cả những trường hợp ngày sai bị runtime normalize hoặc những chuỗi hợp lệ về mặt thời điểm nhưng không phải **dạng canonical được chọn**.

Với `normalizeText`, phía **mã hóa** đưa nhãn vào NFC một cách có chủ đích; phía **giải mã** bên dưới sẽ từ chối wire text chưa canonical, vì hai phía đã thống nhất hợp đồng này. Không dùng quy tắc NFC đó cho `readingId`: ID được kiểm bằng alphabet ASCII riêng.

### 14.3. Mã hóa sang JSON

```ts
function encodeReading(input: Reading): string {
  const wire: {
    schemaVersion: 1;
    readingId: string;
    measurementMilli: string;
    observedAt: string;
    deviceLabel: string;
    note?: string | null;
  } = {
    schemaVersion: 1,
    readingId: checkId(input.readingId),
    measurementMilli: checkMilli(input.measurementMilli).toString(),
    observedAt: encodeInstant(input.observedAtEpochMs),
    deviceLabel: normalizeText(input.deviceLabel, "deviceLabel"),
  };

  if (hasOwn(input, "note")) {
    if (input.note === null) {
      wire.note = null;
    } else if (typeof input.note === "string") {
      wire.note = normalizeText(input.note, "note");
    } else {
      // Không biến note: undefined thành việc bỏ trường ngầm.
      throw new TypeError("note có mặt phải là string hoặc null");
    }
  }

  const json = JSON.stringify(wire);
  if (Buffer.byteLength(json, "utf8") > MAX_JSON_BYTES) {
    throw new RangeError("Bản ghi JSON vượt giới hạn wire");
  }
  return json;
}
```

Hàm chỉ tạo một object wire mới chứa những trường theo schema, không đưa `bigint` hay object `Date` trực tiếp vào JSON. Đặc biệt, nó **không đọc** một biến trạng thái toàn cục, không sửa dữ liệu input và không tự ghi ra ổ đĩa. Nếu caller truyền một object runtime khác với type TypeScript đã khai báo, các kiểm tra tại đây sẽ từ chối giá trị nguy hiểm thay vì tin hoàn toàn vào type annotation.

### 14.4. Giải mã từ JSON không tin cậy

```ts
function decodeReading(json: string): Reading {
  if (typeof json !== "string" ||
      Buffer.byteLength(json, "utf8") > MAX_JSON_BYTES) {
    throw new RangeError("JSON đầu vào quá lớn hoặc không phải chuỗi");
  }

  let decoded: unknown;
  try {
    decoded = JSON.parse(json) as unknown;
  } catch {
    throw new SyntaxError("Bản ghi không phải JSON hợp lệ");
  }

  if (decoded === null ||
      typeof decoded !== "object" ||
      Array.isArray(decoded)) {
    throw new TypeError("Gốc JSON phải là object");
  }
  const obj = decoded as Record<string, unknown>;

  for (const key of Object.keys(obj)) {
    if (!FIELDS.has(key)) {
      throw new TypeError("Trường không thuộc schema v1: " + key);
    }
  }
  for (const name of [
    "schemaVersion", "readingId", "measurementMilli",
    "observedAt", "deviceLabel",
  ]) {
    if (!hasOwn(obj, name)) {
      throw new TypeError("Thiếu trường bắt buộc: " + name);
    }
  }
  if (obj.schemaVersion !== 1) {
    throw new RangeError("Không hỗ trợ schemaVersion này");
  }

  const readingId = checkId(obj.readingId);
  const measurementMilli = parseMilli(obj.measurementMilli);
  const observedAtEpochMs = parseInstant(obj.observedAt);
  const deviceLabel = normalizeText(obj.deviceLabel, "deviceLabel");
  if (deviceLabel !== obj.deviceLabel) {
    throw new TypeError("deviceLabel phải ở dạng NFC");
  }

  const base = {
    readingId, measurementMilli, observedAtEpochMs, deviceLabel,
  };

  if (!hasOwn(obj, "note")) {
    return Object.freeze(base);
  }
  if (obj.note === null) {
    return Object.freeze({ ...base, note: null });
  }
  const note = normalizeText(obj.note, "note");
  if (note !== obj.note) {
    throw new TypeError("note phải ở dạng NFC");
  }
  return Object.freeze({ ...base, note });
}
```

Đây là parser cho **một object JSON** đã được giới hạn kích thước. Nó từ chối trường lạ, trường bắt buộc thiếu, kiểu sai, số vượt int64, text chưa canonical, ngày giờ sai và `null` ở vị trí không được phép. Kết quả chỉ gồm `string`, `bigint`, `number` và `null`; không có tham chiếu lồng mutable. `Object.freeze` làm object kết quả không sửa được trực tiếp ở runtime.

**Giới hạn quan trọng:** `JSON.parse` thông dụng không tự thông báo **khóa object xuất hiện lặp trong văn bản JSON**; trong nhiều runtime, giá trị của khóa sau cùng sẽ được giữ. Nếu giao thức yêu cầu cấm key trùng vì chữ ký số, audit hay tính canonical byte tuyệt đối, phải dùng parser có phát hiện duplicate keys hoặc bước kiểm tra token phù hợp **trước** khi lấy kết quả object. Codec này kiểm tra các **trường đã parse**, không tự giải quyết duplicate-key detection ở cấp byte.

### 14.5. Sử dụng và kiểm tra round-trip

```ts
function assert(condition: boolean, label: string): void {
  if (!condition) throw new Error(label);
}

const input: Reading = {
  readingId: "RD-001",
  measurementMilli: 123456n,
  observedAtEpochMs: Date.parse("2025-06-15T10:20:30.123Z"),
  deviceLabel: "Cảm biến A",
  note: null,
};

const json = encodeReading(input);
const decoded = decodeReading(json);

assert(decoded.readingId === "RD-001", "Sai ID");
assert(decoded.measurementMilli === 123456n, "Sai số nguyên");
assert(decoded.observedAtEpochMs === input.observedAtEpochMs,
       "Sai instant");
assert(decoded.deviceLabel === "Cảm biến A", "Sai văn bản");
assert(decoded.note === null, "Sai trạng thái note");
assert(encodeReading(decoded) === json, "Wire round-trip không ổn định");

const withoutNote = decodeReading(
  '{"schemaVersion":1,"readingId":"RD-002",' +
  '"measurementMilli":"-5",' +
  '"observedAt":"2025-06-15T10:20:30.123Z",' +
  '"deviceLabel":"Máy B"}'
);
assert(!hasOwn(withoutNote, "note"),
       "Thiếu trường không được tự biến thành null");

let rejected = false;
try {
  decodeReading(
    '{"schemaVersion":1,"readingId":"RD-003",' +
    '"measurementMilli":9007199254740993,' +
    '"observedAt":"2025-06-15T10:20:30.123Z",' +
    '"deviceLabel":"Máy C"}'
  );
} catch {
  rejected = true;
}
assert(rejected, "Phải từ chối số lớn gửi sai kiểu");
```

Các kiểm thử `encode(decode(wire))` và `decode(encode(value))` trả lời **hai câu hỏi khác nhau**. Round-trip từ giá trị kiểm tra bảo toàn ngữ nghĩa khi xuất rồi nhập; round-trip từ wire kiểm tra codec có tạo cùng dạng canonical với những bản tin đã được chấp nhận. Không phải mọi chuỗi JSON tương đương về ngữ nghĩa đều phải giống từng byte: ví dụ thứ tự khóa object và whitespace khác nhau, trừ khi giao thức có thêm quy tắc canonical JSON riêng.

## 15. Tách codec khỏi I/O và dữ liệu theo lô

Một bộ codec nên tập trung vào **một bản ghi**; phần điều phối quyết định luồng đầu vào và đầu ra:

```mermaid
flowchart LR
    A["Byte stream / API"] --> B["Giới hạn kích thước<br/>tách bản ghi"]
    B --> C["JSON parse + schema validation"]
    C --> D["Reading có kiểu rõ"]
    D --> E["Task projection / batch"]
    E --> F["Tính toán số nguyên<br/>hoặc phép biến đổi"]
    F --> G["Summary / codec đầu ra"]
    G --> H["Sink và commit"]
```

Điều này rất quan trọng với NDJSON. Một chunk byte từ `createReadStream` **không nhất thiết chứa nguyên một dòng JSON**, và một ký tự UTF-8 nhiều byte có thể nằm qua ranh giới chunk. Phải tách/ghép bản ghi bằng một parser streaming phù hợp, giới hạn tối đa số byte mỗi bản ghi, rồi mới đưa **một JSON hoàn chỉnh** cho `decodeReading`.

Nếu định dạng là **CSV**, không được giả định mỗi newline là một bản ghi: một trường trích dẫn có thể chứa newline. Nếu là **JSON array lớn**, gọi `JSON.parse` một lần có thể nạp toàn bộ tập dữ liệu, không phù hợp bài toán bộ nhớ hữu hạn. Định dạng và framing của luồng là một phần của hợp đồng.

### Một trạng thái tổng hợp hữu hạn

Nếu tác vụ chỉ tính tổng các phép đo, có thể cộng bằng `bigint` khi mỗi bản ghi đi qua:

```ts
type Aggregate = Readonly<{ count: bigint; totalMilli: bigint }>;

function accumulate(
  current: Aggregate,
  reading: Reading
): Aggregate {
  return {
    count: current.count + 1n,
    totalMilli: current.totalMilli + reading.measurementMilli,
  };
}
```

Hàm trên không giữ `Reading` cũ hoặc payload JSON; state chỉ gồm hai số nguyên lớn. Nếu phải trả tổng trên wire, phải chọn lại quy tắc miền: **tổng qua nhiều số int64 có thể vượt int64**, nên không thể tự dùng codec của `measurementMilli` cho tổng mà không kiểm tra hoặc mở rộng schema.

## 16. Biểu diễn theo cột và giao tiếp với ECS/SIMD

Sau khi giải mã một batch, ứng dụng có thể chuyển từ các object `Reading[]` sang những cột đồng nhất nếu nhiều phép tính cần quét số lượng lớn:

```text
readingId[]          String/ID — dữ liệu định danh
measurementMilli[]   signed int64
observedAtEpochMs[]  int64 hoặc số nguyên safe theo miền đã chọn
deviceLabel[]        String — dữ liệu lạnh với phép tổng
noteState[]          0=missing, 1=null, 2=value
noteValues[]         String chỉ khi state=value (hoặc cột nullable có chỉ mục)
```

Trong TypeScript, `BigInt64Array` lưu mỗi phần tử signed 64 bit. **Chỉ nên ghi giá trị đã validate nằm trong miền int64**; typed array có các phép chuyển số nguyên theo ngữ nghĩa JavaScript, nên không dùng việc gán để tự kiểm tra overflow. Với timestamp, `Float64Array` có thể giữ chính xác các mili giây nằm trong miền số nguyên an toàn của `number`; nếu wire dùng nano giây hoặc miền thời gian rộng hơn, cần biểu diễn khác.

Các cột phải duy trì bất biến:

```text
Mọi cột dữ liệu hàng i thuộc cùng readingId i.
Mọi cột được tạo từ cùng schemaVersion và snapshot.
noteState[i] = 0  => note vắng mặt
noteState[i] = 1  => note hiện diện và null
noteState[i] = 2  => note hiện diện với chuỗi cụ thể
```

Chỉ dùng **một giá trị sentinel** như `0` để biểu diễn thiếu measurement là sai nếu `0` là phép đo hợp lệ. Với dữ liệu theo cột, nên dùng **validity bitmap/state column** hoặc kiểu kết quả phân biệt; nếu có ba trạng thái note như trên, chỉ một bitmap null/not-null là không đủ để giữ cả missing và null.

Trong **ECS**, các system có thể xử lý một vài component dưới dạng mảng liên tiếp. Một system chỉ dùng số đo không cần tải tên thiết bị và ghi chú. Đây là lợi ích của SoA và locality. Tuy nhiên, khi một entity thay đổi archetype hoặc sparse set dùng swap-remove, **index vật lý có thể đổi**: các cột trong một bảng phải được di chuyển nhất quán, không tự ghép dữ liệu từ hai store khác thứ tự.

**SIMD** có thể hữu ích cho phép toán số đồng nhất trên các cột, nhưng không tự xử lý văn bản Unicode, parser thời gian phức tạp hay phân biệt missing/null. Trước khi dùng SIMD, phải đảm bảo kiểu số và các mask trạng thái đã được kiểm tra; một phép cộng vector nhanh nhưng mất độ chính xác int64 hoặc bỏ qua validity mask vẫn là **kết quả sai**.

## 17. Định dạng nhị phân, endianness và framing

JSON thuận tiện đọc/gỡ lỗi nhưng không phải lựa chọn duy nhất. Với dữ liệu số khối lượng lớn, định dạng nhị phân có thể giảm kích thước và chi phí parse nếu thiết kế đúng. Tuy nhiên **các byte không mang tự động ngữ nghĩa**: hai bên phải thống nhất thứ tự byte (*endianness*), kích thước trường, signed/unsigned, scale, layout, sự có mặt của trường và version.

Ví dụ ghi một số signed int64 little-endian bằng JavaScript:

```ts
const buffer = new ArrayBuffer(8);
const view = new DataView(buffer);
view.setBigInt64(0, -5n, true); // true = little-endian
const value = view.getBigInt64(0, true);
console.log(value === -5n); // true
```

Đây chỉ là cách ghi/đọc **một trường**. Một message nhị phân thực sự còn cần header, version, độ dài, encoding chuỗi, checksum nếu phù hợp và kiểm tra khi payload bị cắt. Không được lấy `BigInt64Array` trên một buffer rồi giả định wire byte order là portable, vì typed array diễn giải byte theo endianness nền tảng; nếu cần một wire format cố định, dùng thao tác explicit như `DataView` với endianness được định nghĩa.

### Framing và phòng thủ ở biên

Một stream TCP hoặc file byte không tự bảo đảm rằng mỗi lần đọc là đúng một message. Các chiến lược framing gồm **độ dài tiền tố**, **dấu phân tách** hoặc một format có header/bảng offset. Nếu dùng độ dài tiền tố, phải:

1. Đọc đủ header theo hợp đồng.
2. Kiểm tra độ dài trước khi cấp phát payload.
3. Đọc đúng số byte payload, kể cả khi chia nhiều chunk.
4. Xác thực cấu trúc/phiên bản sau khi đã có message hoàn chỉnh.
5. Từ chối trường hợp thiếu byte, tràn độ dài hoặc thông điệp vượt ngân sách.

Nén dữ liệu có thể giảm lượng byte truyền, nhưng một payload nén rất nhỏ vẫn có thể giải nén thành lượng dữ liệu khổng lồ. Giới hạn an toàn cần áp dụng cho **dữ liệu sau giải nén** và số bản ghi đang chờ, không chỉ kích thước file nén.

## 18. Thay đổi schema và tương thích phiên bản

Một API có vòng đời dài sẽ thay đổi. Ví dụ phiên bản 2 thêm `qualityCode` hoặc mở rộng độ chính xác thời gian sang micro giây. Điều quan trọng là không để consumer cũ **âm thầm hiểu sai**.

| Thay đổi | Tác động có thể có | Cách xử lý |
| --- | --- | --- |
| Thêm trường tùy chọn | Consumer cũ có thể từ chối trường lạ nếu strict | Tăng version hoặc có chính sách ignore unknown fields đã công bố |
| Đổi `measurementMilli` từ string sang number | Có thể mất chính xác int64 | Không âm thầm đổi type trong cùng version |
| Đổi đơn vị từ milli sang micro | Giá trị tăng hệ số 1000 dù cùng tên trường | Dùng trường/version mới với migration rõ ràng |
| Đổi UTC milliseconds sang nanoseconds | Không còn vừa JS Date và có thể vượt integer an toàn | Tách type, unit và parser; dùng bigint/string phù hợp |
| Đổi `note` missing thành mặc định `null` | Mất phân biệt “chưa cung cấp” và “không có” | Chỉ làm nếu hợp đồng cũ xem hai trạng thái tương đương |
| Bắt đầu chuẩn hóa ID hoặc lowercase | Có thể đổi danh tính/khóa join | Cần migration và kiểm tra trùng sau chuẩn hóa |
| Thêm giá trị enum | Consumer cũ không biết biến thể mới | Có chính sách fallback/từ chối và cơ chế nâng cấp |

Ví dụ codec của bài **từ chối `schemaVersion !== 1`** và trường lạ. Đây là lựa chọn *strict*, làm lỗi rõ thay vì hiểu nhầm. Một giao thức thiết kế để mở rộng có thể chọn **bỏ qua trường lạ** đối với consumer cũ, nhưng chỉ khi điều đó không làm mất trường quan trọng. Không có một chính sách áp dụng đúng cho mọi loại thông điệp.

Trong migration:

- Giữ **bộ giải mã riêng theo version** để không trộn quy tắc số/thời gian của v1 và v2.
- Sau khi decode, chuyển thành **mô hình miền chuẩn nội bộ** nếu cần.
- Khi encode, chủ động chọn version mà consumer hỗ trợ.
- Có golden test vectors cho từng version, gồm dữ liệu biên và trường tùy chọn.
- Ghi rõ **quy tắc nâng/giảm version**; không kỳ vọng ép kiểu ngầm xử lý mọi trường hợp.

## 19. Kiểm thử tính đúng và an toàn

| Trường hợp | Kỳ vọng theo schema ví dụ |
| --- | --- |
| `measurementMilli: "0"` | Hợp lệ, giữ số 0 |
| `measurementMilli: "-0"`, `"01"`, `"1.0"` | Từ chối dạng không canonical |
| `measurementMilli` ngoài miền signed int64 | Từ chối trước khi tính |
| `measurementMilli` là JSON number lớn | Từ chối **sai wire type** |
| `observedAt` có `Z`, đúng 3 chữ số ms và ngày hợp lệ | Chấp nhận, giữ cùng instant |
| `observedAt = "2025-02-30T10:00:00.000Z"` | Từ chối ngày không tồn tại |
| `observedAt` có offset thay vì `Z` | Từ chối theo canonical schema v1 dù có thể cùng instant |
| `readingId` có số 0 đầu trong phần mã | Giữ nguyên chuỗi ID |
| `deviceLabel` dùng tổ hợp Unicode chưa NFC | Bên decode từ chối hoặc bên encode normalize theo quy tắc |
| `deviceLabel` chứa surrogate lẻ/control char | Từ chối |
| `note` không có thuộc tính | Không tạo `note` trong object kết quả |
| `note: null` | Giữ trạng thái explicit null |
| `note: ""` | Giữ chuỗi rỗng, không nhầm với missing |
| `note: undefined` lúc encode | Từ chối, không bỏ trường âm thầm |
| `schemaVersion` mới hoặc trường lạ | Từ chối theo chính sách strict |
| JSON > 2048 byte hoặc bản ghi chưa hoàn chỉnh | Từ chối trước khi tạo dữ liệu miền |
| JSON có duplicate key | Cần một parser/token check khác nếu hợp đồng cấm tuyệt đối |
| Nhiều event đưa vào các cột | Tất cả cột giữ đúng ID và trạng thái note theo chỉ số |

Một số invariant quan trọng để kiểm thử theo tính chất:

```text
decode(encode(value)) = canonicalize(value)
encode(decode(canonicalWire)) = canonicalWire
present(note) không được tự biến thành absent(note)
measurementMilli luôn thuộc miền int64
observedAtEpochMs và observedAt UTC chỉ cùng một instant
column[i] ở mọi cột phải thuộc cùng event ID
```

`canonicalize(value)` ở đây có thể **normalize NFC** cho nhãn/ghi chú theo chính sách encode. Không dùng `===` cho hai object khác tham chiếu; hãy so các trường có ý nghĩa. Nếu có chữ ký số trên JSON, kiểm thử ở cấp byte đòi hỏi thêm một **quy tắc canonicalization đầy đủ** (thứ tự khóa, escape, số, Unicode) ngoài các kiểm tra field đang nêu.

### Kiểm tra fuzz và giới hạn tài nguyên

Đầu vào có thể là:

- JSON bị cắt giữa chuỗi hoặc giữa byte UTF-8.
- String rất dài, chuỗi nhiều combining mark, surrogate lẻ, control char.
- Số nguyên dài hàng chục nghìn chữ số, exponent khổng lồ, number mất precision.
- Timestamp thiếu offset, giờ lặp qua DST, ngày không tồn tại.
- Object có cấu trúc lồng sâu, hàng chục nghìn khóa hoặc trùng khóa.

Với dữ liệu không tin cậy, phải giới hạn tổng byte, độ sâu, số phần tử, số field và thời gian parse ở nơi thích hợp. Không log trực tiếp toàn bộ payload lỗi chứa thông tin nhạy cảm; nên ghi mã lỗi, vị trí, schema version và ID đã được kiểm tra. Trong hệ thống có batch hoặc message broker, còn cần chính sách quarantine/retry để không biến một bản tin xấu thành vòng xử lý vô hạn.

## 20. Những sai lầm thường gặp

1. **Gửi int64 dưới dạng JSON number rồi nhận bằng JavaScript `number`:** có thể làm tròn và gây sai ID/tổng.
2. **Dùng `Float32Array` để lưu số tiền hoặc giá trị cần decimal chính xác:** có thể làm mất độ chính xác chỉ để tăng khả năng SIMD.
3. **Không ghi đơn vị/scale:** `timestamp=123456` hoặc `value=42` không nói được đó là giây, mili giây hay phần nghìn đơn vị.
4. **Coi ID toàn chữ số là number:** làm mất số 0 đầu và có thể mất chữ số lớn.
5. **Dùng `JSON.stringify` cho `NaN`/`Infinity` mà không validate:** chúng có thể trở thành `null`.
6. **Dùng `if (!field)` để phát hiện thiếu:** nhầm `0`, `false` và chuỗi rỗng với missing.
7. **Coi `undefined` trong object giống `null`:** JSON bỏ thuộc tính undefined.
8. **Chuyển mọi missing thành null:** làm mất ngữ nghĩa đặc biệt của PATCH hoặc dữ liệu chưa được cung cấp.
9. **Tưởng JavaScript `string.length` là số ký tự người dùng nhìn thấy:** thực tế đếm UTF-16 code units.
10. **Tự normalize mọi chuỗi, kể cả mã ID và dữ liệu đã ký:** có thể thay đổi danh tính hoặc phá chữ ký.
11. **Không kiểm tra UTF-8, control char và giới hạn byte:** tạo lỗi hiển thị hoặc rủi ro tài nguyên khi dữ liệu không tin cậy.
12. **Gửi local time mà không có timezone cho một instant:** thời điểm không được xác định rõ.
13. **Suy time zone từ UTC offset:** offset không chứa lịch sử/quy tắc DST của vùng.
14. **Đổi epoch seconds sang milliseconds hoặc ngược lại mà không ghi đơn vị:** sai thời điểm theo hệ số 1000.
15. **Tin `Date.parse` sẽ từ chối mọi ngày không hợp lệ:** cần quy tắc canonical và kiểm tra round-trip.
16. **Coi JSON number/string được type annotation bảo vệ:** TypeScript không validate runtime sau `JSON.parse`.
17. **Bỏ qua version khi schema đổi scale/kiểu số:** consumer cũ có thể hiểu sai mà không báo lỗi.
18. **Chuyển AoS sang SoA nhưng chỉ dùng sentinel `0` cho missing:** làm mất một giá trị số hợp lệ.
19. **Cho rằng một lần đọc stream là một message:** ranh giới chunk I/O và ranh giới bản ghi khác nhau.
20. **Dùng `BigInt64Array` như một wire format byte cố định:** phải quy định endianness và framing rõ ràng.

## 21. Bài tập vận dụng

Một nền tảng giám sát thu thập **40 triệu bản ghi cảm biến mỗi ngày** từ nhiều khu vực. Mỗi bản ghi có `readingId`, `deviceId`, một số đo chính xác tới **1/1000 đơn vị**, `observedAt`, tên hiển thị có Unicode, trạng thái chất lượng và một ghi chú có thể chưa được cung cấp. Một phần dữ liệu đi qua JSON API, một phần được chuyển thành cột nguyên thủy để tính theo lô và SIMD.

Hãy thực hiện:

1. Thiết kế bảng schema wire với **kiểu, bắt buộc/tùy chọn, miền, đơn vị, dạng canonical và chính sách lỗi** cho từng trường.
2. Giải thích vì sao `readingId = "0000123"` phải giữ dạng string dù mọi ký tự đều là chữ số. Phân biệt khóa số dùng để tính với khóa định danh.
3. Chọn biểu diễn cho số đo nằm trong signed 64 bit nhưng có thể vượt integer an toàn của JavaScript. Viết hai giá trị wire ở biên miền và một giá trị không hợp lệ.
4. Mô tả cách biểu diễn `observedAt` nếu cần **instant**, cách biểu diễn một **ngày lịch**, và cách biểu diễn một lịch hẹn “8:00 sáng mỗi ngày theo múi giờ địa phương”. Giải thích vì sao không dùng một kiểu `string time` chung.
5. Tạo ví dụ về hai chuỗi Unicode có cùng hình thức hiển thị nhưng khác dãy code point. Đặt quy tắc NFC cho `deviceLabel` và chính sách riêng cho `deviceId`.
6. Thiết kế `note` với ba trạng thái: **missing**, **null**, **string có mặt**. Nếu xây API PATCH, quyết định trạng thái nào mang nghĩa giữ nguyên, xóa hoặc đặt mới.
7. Viết `decode` nhận `unknown` hoặc JSON text với giới hạn byte, từ chối sai kiểu, ngày không hợp lệ, số quá miền và trường mới không được hỗ trợ. Chạy các kiểm thử round-trip và input lỗi.
8. Đề xuất các cột `measurementMilli[]`, `observedAtEpochMs[]`, `deviceId[]`, `quality[]` và validity mask cho note. Nêu bất biến về **cùng số hàng, cùng thứ tự ID và cùng snapshot**.
9. Nếu chuyển `measurementMilli` sang `Float64Array` hoặc `Float32Array` cho một vòng SIMD, chỉ ra điều kiện nào làm phép tính **không còn tương đương** với số nguyên 64 bit ban đầu.
10. Xây pipeline `byte stream → framing → UTF-8 → schema validation → batch columns → aggregation → output codec`. Đặt ngân sách cho kích thước bản ghi, batch, số batch in-flight và số key aggregate.
11. Đề xuất schema v2 khi chuyển độ chính xác timestamp từ mili giây sang micro giây. Thiết kế migration và chính sách tương thích cho consumer v1.
12. Xây danh sách test gồm ký tự nhiều byte cắt qua chunk, timestamp DST mơ hồ, `NaN`/`Infinity`, decimal không canonical, missing/null, duplicate keys và giới hạn độ dài.

**Gợi ý tự kiểm tra:** một biến đổi dữ liệu đúng không chỉ giữ “con số nhìn giống nhau”. Nó phải bảo toàn **miền số**, **scale**, **danh tính**, **Unicode**, **loại thời gian**, **trạng thái thiếu dữ liệu**, **phiên bản schema** và **quyền sở hữu buffer**. Khi một trong những thông tin đó bị bỏ, việc parse thành công chưa đủ để gọi là giải tuần tự hóa đúng.

**Ghi nhớ:** số, văn bản, thời gian và giá trị thiếu đều có nhiều biểu diễn có thể trông tương đương nhưng **không tương đương về ngữ nghĩa**. Hãy đặt hợp đồng wire có phiên bản: số nguyên lớn truyền dưới dạng an toàn, scale và đơn vị rõ ràng, văn bản Unicode theo chính sách đã chọn, instant khác local date/time, missing khác `null` và mọi dữ liệu từ ngoài phải được validate. Sau khi dữ liệu đã đúng, mới chuyển sang batch, SoA, ECS và SIMD để tối ưu bộ nhớ và hiệu năng mà không làm mất ý nghĩa của bản ghi.
